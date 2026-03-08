"""
Django admin configuration for the core application.

Provides:
- ReportAdmin: Manage user violation reports (auto-generated and manual).
- NotificationAdmin: View and manage user notifications.

Reports are created automatically when users attempt to share contact
information in messages. Admins can review, dismiss, or take action
on reports from this interface.
"""

from django.contrib import admin
from .models import Report, Notification


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    """
    Admin interface for reviewing and managing user violation reports.

    Usage notes:
    - Auto-reports are created when a user attempts to share contact info in messages.
    - The 'blocked_content' field shows the original message that was blocked.
    - Change status to 'reviewed' after taking action, or 'dismissed' if no action needed.
    - To suspend a violating user, navigate to their user record and uncheck 'is_active'.
    """

    list_display = (
        'id',
        'reported_user',
        'report_type',
        'status',
        'short_reason',
        'created_at',
    )
    list_filter = ('status', 'report_type', 'created_at')
    search_fields = (
        'reported_user__username',
        'reported_user__first_name',
        'reported_user__last_name',
        'reason',
        'blocked_content',
    )
    list_editable = ('status',)
    readonly_fields = ('created_at',)
    raw_id_fields = ('reported_user',)
    list_per_page = 25
    ordering = ('-created_at',)

    fieldsets = (
        ('بيانات البلاغ', {
            'fields': ('reported_user', 'report_type', 'reason'),
            'description': (
                '<strong>تعليمات:</strong><br>'
                '- البلاغات التلقائية تُنشأ عند محاولة مشاركة بيانات تواصل في المحادثات.<br>'
                '- لإيقاف حساب المستخدم: انتقل لسجل المستخدم وأزل علامة "نشط".'
            ),
        }),
        ('المحتوى المحظور', {
            'fields': ('blocked_content',),
            'description': 'المحتوى الأصلي الذي تم حظره (يظهر فقط في البلاغات التلقائية).',
            'classes': ('collapse',),
        }),
        ('الإجراءات الإدارية', {
            'fields': ('status', 'admin_notes'),
            'description': (
                'غيّر الحالة إلى "تمت المراجعة" بعد اتخاذ إجراء، '
                'أو "مرفوض" إذا لم يكن هناك حاجة لإجراء.'
            ),
        }),
        ('التاريخ', {
            'fields': ('created_at',),
            'classes': ('collapse',),
        }),
    )

    actions = ['mark_reviewed', 'mark_dismissed']

    @admin.action(description='تحديد البلاغات المحددة كـ "تمت المراجعة"')
    def mark_reviewed(self, request, queryset):
        """Bulk action to mark selected reports as reviewed."""
        count = queryset.filter(status='pending').update(status='reviewed')
        self.message_user(request, f'تم تحديد {count} بلاغ كـ "تمت المراجعة".')

    @admin.action(description='رفض البلاغات المحددة')
    def mark_dismissed(self, request, queryset):
        """Bulk action to dismiss selected reports."""
        count = queryset.filter(status='pending').update(status='dismissed')
        self.message_user(request, f'تم رفض {count} بلاغ.')

    @admin.display(description='السبب')
    def short_reason(self, obj):
        """Return a truncated preview of the report reason (first 60 characters)."""
        return obj.reason[:60] + '...' if len(obj.reason) > 60 else obj.reason


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """
    Admin interface for viewing user notifications.

    Notifications are auto-created by the system on key events.
    This admin view is read-only for monitoring purposes.
    """

    list_display = ('id', 'recipient', 'notification_type', 'short_message', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read', 'created_at')
    search_fields = ('recipient__username', 'message')
    readonly_fields = ('recipient', 'notification_type', 'message', 'created_at')
    list_per_page = 25
    ordering = ('-created_at',)

    @admin.display(description='الرسالة')
    def short_message(self, obj):
        """Return a truncated preview of the notification message."""
        return obj.message[:60] + '...' if len(obj.message) > 60 else obj.message
