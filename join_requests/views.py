"""
View functions for the join_requests application in SakanMatch.

Provides the following endpoints:
- apply_for_listing: Submit a join request with daily limit enforcement.
- dashboard: Display sent/received requests for seekers and hosts respectively.
- handle_request: Accept or reject a request via POST with group compatibility validation.

Simplified flow (no seeker confirmation step):
- Host accepts -> status = 'accepted', accepted_count incremented immediately.
- MCDM compatibility checked before accepting.
- When accepted_count >= capacity -> listing becomes full, remaining pending
  requests cancelled, group thread created.
- When a seeker is accepted -> all their other pending requests are auto-cancelled.

Business rules:
- Daily limit: A seeker may submit a maximum of 5 requests per day.
- Group compatibility (roommate_needed): Acceptance requires >= 50% compatibility
  with the host and all previously accepted members.
- Group compatibility (full_unit): Acceptance requires >= 50% compatibility
  with all previously accepted seekers (no host check since property_owner
  has no questionnaire).
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.views.decorators.http import require_POST

import logging

from .models import JoinRequest
from listings.models import Listing
from match_engine.services import calculate_compatibility
from messaging.models import Thread
from core.models import Notification

logger = logging.getLogger(__name__)

# Maximum number of join requests a seeker can submit per day
DAILY_REQUEST_LIMIT = 5


@login_required
def apply_for_listing(request, listing_id):
    """
    Submit a join request for a given listing.

    Validation checks performed in order:
    1. The user cannot apply to their own listing.
    2. Only users with the 'seeker' role may submit requests.
    3. The listing must have an 'active' status.
    4. No prior request from this seeker to the same listing may exist.
    5. The daily request limit (5 requests/day) must not be exceeded.

    Note: Seekers are permitted to apply to both listing types
    (roommate_needed and full_unit).
    """
    listing = get_object_or_404(Listing, pk=listing_id)

    # 1. Verify the user is not the listing owner
    if listing.owner == request.user:
        messages.error(request, 'لا يمكنك التقديم على إعلانك الشخصي.')
        return redirect('listings:detail', pk=listing.pk)

    # 2. Verify the user has the 'seeker' role
    if request.user.role != 'seeker':
        messages.error(request, 'الباحثون عن سكن فقط يمكنهم تقديم طلبات الانضمام.')
        return redirect('listings:detail', pk=listing.pk)

    # 3. Verify the listing is active (not full or closed)
    if listing.status != 'active':
        messages.error(request, 'عذراً، هذا الإعلان غير متاح للتقديم حالياً.')
        return redirect('listings:detail', pk=listing.pk)

    # 4. Verify no duplicate request exists
    if JoinRequest.objects.filter(seeker=request.user, listing=listing).exists():
        messages.info(request, 'لقد قمت بتقديم طلب لهذا الإعلان مسبقاً.')
        return redirect('listings:detail', pk=listing.pk)

    # 5. Enforce daily request limit (5 requests/day)
    today = timezone.localdate()
    today_count = JoinRequest.objects.filter(
        seeker=request.user,
        created_at__date=today,
    ).count()

    if today_count >= DAILY_REQUEST_LIMIT:
        messages.warning(
            request,
            f'لقد وصلت للحد الأقصى من الطلبات اليومية ({DAILY_REQUEST_LIMIT} طلبات). حاول مجدداً غداً.'
        )
        return redirect('listings:detail', pk=listing.pk)

    # All validations passed; show confirmation page or create the request
    if request.method == 'POST':
        JoinRequest.objects.create(seeker=request.user, listing=listing)
        messages.success(request, 'تم إرسال طلب الانضمام بنجاح! سيتم إشعارك عند الرد.')
        return redirect('listings:detail', pk=listing.pk)

    context = {
        'listing': listing,
        'remaining_requests': DAILY_REQUEST_LIMIT - today_count,
    }
    return render(request, 'join_requests/apply.html', context)


@login_required
def dashboard(request):
    """
    Dashboard view for all authenticated users.

    - Seekers: Displays their submitted join requests (read-only status view).
    - Hosts / Property owners: Displays incoming requests for their listings
      along with compatibility percentages.
    """
    if request.user.role == 'seeker':
        sent_requests = JoinRequest.objects.filter(
            seeker=request.user
        ).select_related('listing')
        return render(
            request,
            'join_requests/seeker_dashboard.html',
            {'requests': sent_requests},
        )
    else:
        # Host / Property owner
        received_requests = JoinRequest.objects.filter(
            listing__owner=request.user
        ).select_related('seeker', 'listing')

        # Calculate compatibility percentage for each request (roommate listings only)
        for req in received_requests:
            if req.listing.listing_type == 'full_unit':
                # Property owner has no questionnaire; compatibility not applicable
                req.match_percentage = None
            else:
                try:
                    seeker_q = req.seeker.questionnaire
                    host_q = request.user.questionnaire
                    match_data = calculate_compatibility(seeker_q, host_q)
                    req.match_percentage = match_data['total_match_percentage']
                except (AttributeError, KeyError, ValueError):
                    logger.exception(
                        "Compatibility calculation failed for request %s", req.pk
                    )
                    req.match_percentage = 0

        return render(
            request,
            'join_requests/host_dashboard.html',
            {'requests': received_requests},
        )


@login_required
@require_POST
def handle_request(request, request_id, action):
    """
    Process a join request (accept / reject). Accepts POST requests only.

    Simplified flow (no seeker confirmation step):
    - On accept: request -> 'accepted', accepted_count incremented immediately.
    - Auto-cancel all other pending requests from this seeker across all listings.
    - If listing reaches capacity: listing -> 'full', cancel remaining pending
      requests for the listing, create group messaging thread.

    Acceptance criteria for roommate_needed listings:
    1. Compatibility >= 50% with the host.
    2. Compatibility >= 50% with every previously accepted member.

    Acceptance criteria for full_unit listings:
    1. First seeker: no MCDM check needed.
    2. Subsequent seekers: >= 50% compatibility with ALL previously
       accepted seekers (no host check since property_owner has no questionnaire).

    Slot checking: listing.requests.filter(status='accepted').count() < capacity
    """
    join_request = get_object_or_404(JoinRequest, pk=request_id)
    listing = join_request.listing

    # Authorization check: only the listing owner may manage requests
    if listing.owner != request.user:
        messages.error(request, 'ليس لديك صلاحية لإدارة هذا الطلب.')
        return redirect('join_requests:dashboard')

    # Verify the request is still in pending status
    if join_request.status != 'pending':
        messages.warning(request, 'تم التعامل مع هذا الطلب مسبقاً.')
        return redirect('join_requests:dashboard')

    if action == 'accept':
        # Check slot availability (accepted count must be below capacity)
        occupied_slots = listing.requests.filter(status='accepted').count()
        if occupied_slots >= listing.capacity:
            messages.error(request, 'لا يمكن قبول المزيد، الإعلان مكتمل أو جميع المقاعد محجوزة.')
            return redirect('join_requests:dashboard')

        # --- Compatibility checks based on listing type ---
        if listing.listing_type == 'roommate_needed':
            # Roommate listing: check compatibility with host + all existing members
            try:
                seeker_q = join_request.seeker.questionnaire
                host_q = listing.owner.questionnaire
                host_match = calculate_compatibility(seeker_q, host_q)
                if host_match['total_match_percentage'] < 50:
                    messages.error(
                        request,
                        f'لا يمكن قبول هذا المتقدم لعدم توافقه مع المستضيف '
                        f'(نسبة التوافق: {host_match["total_match_percentage"]}%).'
                    )
                    return redirect('join_requests:dashboard')
            except (AttributeError, KeyError, ValueError) as e:
                logger.exception('Compatibility check failed between seeker %s and host %s', join_request.seeker_id, listing.owner_id)
                messages.error(request, 'حدث خطأ أثناء التحقق من التوافق مع المستضيف.')
                return redirect('join_requests:dashboard')

            # Group compatibility check against each previously accepted member
            existing_requests = listing.requests.filter(status='accepted')
            for existing_req in existing_requests:
                try:
                    existing_q = existing_req.seeker.questionnaire
                    seeker_q = join_request.seeker.questionnaire
                    match_data = calculate_compatibility(seeker_q, existing_q)
                    if match_data['total_match_percentage'] < 50:
                        messages.error(
                            request,
                            f'لا يمكن قبول هذا المتقدم لعدم توافقه مع الساكن '
                            f'({existing_req.seeker.first_name or existing_req.seeker.username}).'
                        )
                        return redirect('join_requests:dashboard')
                except (AttributeError, KeyError, ValueError) as e:
                    logger.exception('Group compatibility check failed between seeker %s and member %s', join_request.seeker_id, existing_req.seeker_id)
                    messages.error(request, 'حدث خطأ أثناء التحقق من التوافق مع أحد الأعضاء.')
                    return redirect('join_requests:dashboard')

        elif listing.listing_type == 'full_unit':
            # Full unit listing: check compatibility between seekers only (no host check)
            existing_requests = listing.requests.filter(status='accepted')
            if existing_requests.exists():
                # Only check MCDM if there are already accepted seekers
                for existing_req in existing_requests:
                    try:
                        existing_q = existing_req.seeker.questionnaire
                        seeker_q = join_request.seeker.questionnaire
                        match_data = calculate_compatibility(seeker_q, existing_q)
                        if match_data['total_match_percentage'] < 50:
                            messages.error(
                                request,
                                f'لا يمكن قبول هذا المتقدم لعدم توافقه مع الباحث '
                                f'({existing_req.seeker.first_name or existing_req.seeker.username}).'
                            )
                            return redirect('join_requests:dashboard')
                    except (AttributeError, KeyError, ValueError) as e:
                        logger.exception('Full-unit compatibility check failed between seeker %s and seeker %s', join_request.seeker_id, existing_req.seeker_id)
                        messages.error(request, 'حدث خطأ أثناء التحقق من التوافق مع أحد الباحثين.')
                        return redirect('join_requests:dashboard')

        # --- Accept the request and increment accepted_count immediately ---
        join_request.status = 'accepted'
        join_request.save()

        listing.accepted_count += 1

        # Auto-cancel ALL other pending requests from this seeker across ALL listings
        JoinRequest.objects.filter(
            seeker=join_request.seeker,
            status='pending',
        ).exclude(
            pk=join_request.pk,
        ).update(status='cancelled')

        # Check if listing has reached full capacity
        if listing.accepted_count >= listing.capacity:
            listing.status = 'full'
            listing.save()

            # Cancel all remaining pending requests for this listing
            listing.requests.filter(
                status='pending'
            ).update(status='cancelled')

            # Create a group messaging thread
            thread = Thread.objects.create(listing=listing)
            thread.participants.add(listing.owner)
            accepted_seekers = listing.requests.filter(
                status='accepted'
            ).values_list('seeker', flat=True)
            thread.participants.add(*accepted_seekers)

            messages.success(
                request,
                'تم قبول الطلب! وصل الإعلان للسعة القصوى. '
                'تم إنشاء محادثة جماعية للتواصل مع المجموعة.'
            )
        else:
            listing.save()
            messages.success(request, 'تم قبول الطلب بنجاح!')

        # Notify the seeker that their request was accepted
        Notification.objects.create(
            recipient=join_request.seeker,
            notification_type='request_accepted',
            message=f'تم قبول طلب انضمامك للإعلان "{listing.title}".',
        )

    elif action == 'reject':
        join_request.status = 'rejected'
        join_request.save()
        messages.success(request, 'تم رفض الطلب.')

        # Notify the seeker that their request was rejected
        Notification.objects.create(
            recipient=join_request.seeker,
            notification_type='request_rejected',
            message=f'تم رفض طلب انضمامك للإعلان "{listing.title}".',
        )

    return redirect('join_requests:dashboard')
