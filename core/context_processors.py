"""
Context processors for the core application.

Provides notification data to all templates via the template context.
"""

from .models import Notification


def notifications(request):
    """
    Add unread notification count to the template context for all authenticated users.

    This allows the navbar bell icon to display the unread count on every page
    without requiring each view to pass it explicitly.
    """
    if request.user.is_authenticated:
        unread_count = Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).count()
        return {'unread_notifications_count': unread_count}
    return {'unread_notifications_count': 0}
