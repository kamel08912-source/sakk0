"""
View functions for the core application.

Provides:
- landing_page: Public landing page; redirects authenticated users.
- notifications_view: List all notifications for the current user and mark them as read.
"""

from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .models import Notification


def landing_page(request):
    """
    Render the public landing page that introduces the platform.
    Authenticated users are redirected to the dashboard.
    """
    if request.user.is_authenticated:
        return redirect('join_requests:dashboard')
    return render(request, 'core/landing.html')


@login_required
def notifications_view(request):
    """
    Display all notifications for the current user and mark unread ones as read.

    On page load, all unread notifications are marked as read so the bell
    icon count resets on the next page load.
    """
    notifications = Notification.objects.filter(recipient=request.user)

    # Mark all unread notifications as read
    notifications.filter(is_read=False).update(is_read=True)

    return render(request, 'core/notifications.html', {
        'notifications': notifications,
    })
