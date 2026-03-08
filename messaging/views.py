"""
Messaging Application Views.

Provides the following view functions:
- thread_list: Displays all conversation threads the current user
  participates in.
- thread_detail: Displays messages within a specific thread and handles
  new message submission with the Contact Guard applied.

Access control:
- Only thread participants may access a given conversation.
- The Contact Guard blocks messages containing phone numbers, email
  addresses, or external URLs. The original message is NOT sent; instead,
  the user receives a warning and an auto-report is created.
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Thread, Message
from .utils import apply_contact_guard
from core.models import Report


@login_required
def thread_list_view(request):
    """
    Display all active conversation threads in which the current user
    is a participant, ordered by most recent activity (descending).
    """
    threads = request.user.threads.all().order_by('-updated_at')
    return render(request, 'messaging/thread_list.html', {'threads': threads})


@login_required
def thread_detail_view(request, pk):
    """
    Display the messages of a specific conversation thread and handle
    new message submissions.

    Access control:
    - Only thread participants are permitted to view or post messages.

    Contact Guard behavior:
    - If the message contains contact information (phone, email, URL),
      the message is BLOCKED entirely (not sent).
    - The user receives a warning message.
    - An auto-report is created for admin review.
    """
    thread = get_object_or_404(Thread, pk=pk)

    # Verify that the current user is a participant in this thread
    if request.user not in thread.participants.all():
        messages.error(request, 'لا تملك صلاحية الدخول لهذه المحادثة.')
        return redirect('messaging:thread_list')

    if request.method == 'POST':
        content = request.POST.get('content')
        if content and content.strip():
            original_content = content.strip()

            # Apply the Contact Guard filter to detect contact information
            filtered_content = apply_contact_guard(original_content)

            # If filtered content differs from original, contact info was detected
            if filtered_content != original_content:
                # BLOCK the message entirely — do NOT send it
                messages.warning(
                    request,
                    'تم حظر رسالتك لاحتوائها على معلومات تواصل شخصية '
                    '(رقم هاتف أو بريد إلكتروني أو رابط). '
                    'مشاركة بيانات التواصل مخالفة لسياسة المنصة.'
                )

                # Auto-create a report for admin review
                Report.objects.create(
                    reported_user=request.user,
                    report_type='auto_contact_violation',
                    reason=(
                        'محاولة مشاركة بيانات تواصل شخصية في المحادثة. '
                        f'المحادثة: {thread.listing.title}'
                    ),
                    blocked_content=original_content,
                )

                return redirect('messaging:thread_detail', pk=pk)

            # No contact info detected — send the message normally
            Message.objects.create(
                thread=thread,
                sender=request.user,
                content=original_content,
            )
            # Update the thread's timestamp to reflect new activity
            thread.save()
            return redirect('messaging:thread_detail', pk=pk)

    messages_list = thread.messages.all().select_related('sender')
    return render(request, 'messaging/thread_detail.html', {
        'thread': thread,
        'chat_messages': messages_list,
    })
