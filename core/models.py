"""
Core models for the SakanMatch platform.

Contains:
- Report: Tracks auto-generated and manual reports about user violations.
- Notification: Simple database-backed notification system for user events.
"""

from django.db import models
from django.conf import settings


class Report(models.Model):
    """
    Stores violation reports for admin review.

    Reports can be auto-generated (e.g., when a user attempts to share
    contact information in messages) or manually created by admins.

    Attributes:
        reported_user: The user being reported.
        report_type: Category of the violation.
        reason: Human-readable description of why the report was created.
        blocked_content: The original content that was blocked (for auto-reports).
        status: Current review status (pending/reviewed/dismissed).
        admin_notes: Notes added by an admin during review.
        created_at: Timestamp of report creation.
    """

    REPORT_TYPE_CHOICES = (
        ('auto_contact_violation', 'مخالفة مشاركة بيانات تواصل'),
        ('inappropriate_content', 'محتوى غير لائق'),
        ('suspicious_listing', 'إعلان مشبوه'),
        ('harassment', 'تحرش أو إساءة'),
        ('other', 'أخرى'),
    )

    STATUS_CHOICES = (
        ('pending', 'قيد المراجعة'),
        ('reviewed', 'تمت المراجعة'),
        ('dismissed', 'مرفوض'),
    )

    reported_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reports',
        verbose_name='المستخدم المبلغ عنه',
    )
    report_type = models.CharField(
        max_length=30,
        choices=REPORT_TYPE_CHOICES,
        verbose_name='نوع البلاغ',
    )
    reason = models.TextField(
        verbose_name='سبب البلاغ',
    )
    blocked_content = models.TextField(
        blank=True,
        default='',
        verbose_name='المحتوى المحظور',
        help_text='المحتوى الأصلي الذي تم حظره (للبلاغات التلقائية)',
    )
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='حالة البلاغ',
    )
    admin_notes = models.TextField(
        blank=True,
        default='',
        verbose_name='ملاحظات المشرف',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='تاريخ الإنشاء',
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'بلاغ'
        verbose_name_plural = 'البلاغات'

    def __str__(self):
        return f"بلاغ ضد {self.reported_user.username} - {self.get_report_type_display()}"


class Notification(models.Model):
    """
    Simple database-backed notification for user events.

    Notifications are created on key events (request accepted, listing
    rejected by admin, etc.) and displayed via a bell icon in the navbar.
    Updates on page reload only (no real-time).

    Attributes:
        recipient: The user receiving the notification.
        notification_type: Category of the event.
        message: Human-readable notification text.
        is_read: Whether the user has seen the notification.
        created_at: Timestamp of notification creation.
    """

    NOTIFICATION_TYPE_CHOICES = (
        ('request_accepted', 'تم قبول طلبك'),
        ('request_rejected', 'تم رفض طلبك'),
        ('listing_rejected', 'تم رفض إعلانك'),
    )

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name='المستلم',
    )
    notification_type = models.CharField(
        max_length=20,
        choices=NOTIFICATION_TYPE_CHOICES,
        verbose_name='نوع الإشعار',
    )
    message = models.CharField(
        max_length=255,
        verbose_name='نص الإشعار',
    )
    is_read = models.BooleanField(
        default=False,
        verbose_name='مقروء',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='تاريخ الإنشاء',
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'إشعار'
        verbose_name_plural = 'الإشعارات'

    def __str__(self):
        return f"{self.get_notification_type_display()} - {self.recipient.username}"
