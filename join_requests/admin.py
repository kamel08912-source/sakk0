"""
Django admin configuration for the JoinRequest model.

Provides:
- Join request list view with status indicators and filters.
- Search by seeker and listing.

Request statuses (simplified flow):
- pending: Awaiting host decision.
- accepted: Host approved (accepted_count incremented immediately).
- rejected: Host rejected the request.
- cancelled: Auto-cancelled (seeker accepted elsewhere, or listing reached capacity).
"""

from django.contrib import admin
from .models import JoinRequest


@admin.register(JoinRequest)
class JoinRequestAdmin(admin.ModelAdmin):
    """
    Admin interface configuration for managing join requests.

    Usage notes:
    - Request status can be edited directly from the list view.
    - Warning: Editing status from here does NOT automatically update
      the listing's accepted_count or create messaging threads.
      Use the frontend host dashboard for proper request management.
    - Unique constraint: A seeker cannot submit duplicate requests to the same listing.
    - Daily limit: 5 requests per seeker per day (enforced on the frontend).
    """

    list_display = (
        'id',
        'seeker',
        'listing',
        'status',
        'created_at',
        'updated_at',
    )
    list_filter = ('status', 'created_at')
    search_fields = (
        'seeker__username',
        'seeker__first_name',
        'seeker__last_name',
        'listing__title',
    )
    list_editable = ('status',)
    readonly_fields = ('created_at', 'updated_at')
    list_per_page = 25
    ordering = ('-created_at',)
    raw_id_fields = ('seeker', 'listing')

    fieldsets = (
        ('بيانات الطلب', {
            'fields': ('seeker', 'listing', 'status'),
            'description': (
                '<strong>تعليمات:</strong><br>'
                '- تغيير الحالة هنا لا يُحدّث عداد المقبولين أو ينشئ محادثة تلقائياً.<br>'
                '- لإدارة الطلبات بشكل صحيح، استخدم لوحة تحكم المستضيف في الموقع.'
            ),
        }),
        ('التواريخ', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )
