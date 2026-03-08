"""
Django admin configuration for the Listing model.

Provides:
- Listing list view with status indicators and filters.
- Bulk admin actions for approving and rejecting listings.

Listing lifecycle (review-first flow):
1. pending_review: User creates a listing; it awaits admin review.
2. pending_payment: Admin approves; user must pay the listing fee.
3. active: User pays; the listing becomes visible to seekers.
4. full: Capacity is reached; a group conversation is created.
5. closed: The owner manually closes the listing.
6. rejected: Admin rejects the listing during review.
"""

from django.contrib import admin
from django.contrib import messages
from django.db import transaction
from .models import Listing
from core.models import Notification


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    """
    Admin interface configuration for managing housing listings.

    Usage:
    - To activate a listing: select listings with "pending review" status and choose "Approve selected listings."
    - To reject a listing: select listings and choose "Reject selected listings."
    - Status can be edited directly from the list view via the editable status field.
    - Do not manually modify accepted_count; it is updated automatically upon join request approval/rejection.
    """

    list_display = (
        'title',
        'owner',
        'listing_type',
        'status',
        'city',
        'price',
        'capacity',
        'accepted_count',
        'gender_restriction',
        'created_at',
    )
    list_filter = ('status', 'listing_type', 'city', 'gender_restriction', 'created_at')
    search_fields = ('title', 'description', 'location', 'owner__username', 'owner__email')
    readonly_fields = ('accepted_count', 'created_at', 'updated_at')
    list_editable = ('status',)
    list_per_page = 25
    ordering = ('-created_at',)

    fieldsets = (
        ('معلومات الإعلان', {
            'fields': ('owner', 'title', 'description', 'listing_type', 'image'),
            'description': 'المعلومات الأساسية للإعلان.',
        }),
        ('الموقع والسعر', {
            'fields': ('city', 'location', 'price'),
        }),
        ('السعة والحالة', {
            'fields': ('capacity', 'accepted_count', 'status', 'gender_restriction'),
            'description': (
                '<strong>تعليمات:</strong><br>'
                '- <strong>الحالة:</strong> يمكنك تغييرها يدوياً (مثلاً من pending_review إلى active للموافقة).<br>'
                '- <strong>عدد المقبولين:</strong> يُحدّث تلقائياً - لا تعدله يدوياً.<br>'
                '- <strong>مخصص لـ:</strong> يتعيّن تلقائياً من جنس المُعلِن.'
            ),
        }),
        ('التواريخ', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    actions = ['approve_listings', 'reject_listings', 'close_listings']

    @admin.action(description='الموافقة على الإعلانات المحددة (إرسال للدفع)')
    def approve_listings(self, request, queryset):
        """
        Bulk admin action to approve selected listings.

        Business rules:
        - Only listings with 'pending_review' status can be approved.
        - Approved listings transition to 'pending_payment' status (awaiting user payment).
        """
        pending = queryset.filter(status='pending_review')
        count = pending.count()

        if count == 0:
            self.message_user(
                request,
                'لا توجد إعلانات بانتظار المراجعة ضمن المحدد.',
                messages.WARNING,
            )
            return

        pending.update(status='pending_payment')
        self.message_user(
            request,
            f'تمت الموافقة على {count} إعلان. بانتظار دفع الرسوم من أصحابها.',
            messages.SUCCESS,
        )

    @admin.action(description='رفض الإعلانات المحددة')
    def reject_listings(self, request, queryset):
        """
        Bulk admin action to reject selected listings.

        Rejected listings transition to 'rejected' status.
        A notification is sent to each listing owner.
        """
        pending = queryset.filter(status='pending_review')
        count = pending.count()

        if count == 0:
            self.message_user(
                request,
                'لا توجد إعلانات بانتظار المراجعة ضمن المحدد.',
                messages.WARNING,
            )
            return

        # Create notifications and update status in a single transaction
        listings_to_reject = list(pending.select_related('owner'))
        with transaction.atomic():
            pending.update(status='rejected')
            for listing in listings_to_reject:
                Notification.objects.create(
                    recipient=listing.owner,
                    notification_type='listing_rejected',
                    message=f'تم رفض إعلانك "{listing.title}" من قبل الإدارة.',
                )
        self.message_user(
            request,
            f'تم رفض {count} إعلان.',
            messages.SUCCESS,
        )

    @admin.action(description='إغلاق / تعطيل الإعلانات المحددة')
    def close_listings(self, request, queryset):
        """
        Bulk admin action to close/deactivate selected listings.

        Business rules:
        - Active or full listings can be closed by admin (FR-4.6).
        - Closed listings are no longer visible to seekers.
        """
        closeable = queryset.filter(status__in=['active', 'full'])
        count = closeable.count()

        if count == 0:
            self.message_user(
                request,
                'لا توجد إعلانات نشطة أو مكتملة ضمن المحدد لإغلاقها.',
                messages.WARNING,
            )
            return

        closeable.update(status='closed')
        self.message_user(
            request,
            f'تم إغلاق {count} إعلان بنجاح.',
            messages.SUCCESS,
        )
