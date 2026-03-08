"""
Django admin configuration for the messaging models (Thread, Message).

Provides:
- ThreadAdmin: Manage group conversations with inline message display.
- MessageAdmin: Manage individual messages.

Business rules:
- Threads are created automatically when a listing reaches full capacity (status='full').
- The contact masking filter blocks phone numbers, emails, and external links in messages.
"""

from django.contrib import admin
from .models import Thread, Message


class MessageInline(admin.TabularInline):
    """Inline display of messages within a thread."""
    model = Message
    extra = 0
    readonly_fields = ('sender', 'content', 'timestamp')
    fields = ('sender', 'content', 'timestamp')


@admin.register(Thread)
class ThreadAdmin(admin.ModelAdmin):
    """
    Admin interface configuration for managing group messaging threads.

    Usage notes:
    - Threads are created automatically when a listing reaches full capacity.
    - Do not create threads manually except in exceptional cases.
    - Participants can be added/removed via the "participants" field.
    - Messages are displayed at the bottom of the page in the inline section.
    """

    list_display = (
        'id',
        'listing',
        'get_participants_count',
        'created_at',
        'updated_at',
    )
    list_filter = ('created_at',)
    search_fields = (
        'listing__title',
        'participants__username',
    )
    readonly_fields = ('created_at', 'updated_at')
    filter_horizontal = ('participants',)
    inlines = [MessageInline]
    list_per_page = 25
    ordering = ('-updated_at',)

    fieldsets = (
        ('بيانات المحادثة', {
            'fields': ('listing', 'participants'),
            'description': (
                '<strong>تعليمات:</strong><br>'
                '- المحادثة مرتبطة بإعلان واحد (علاقة OneToOne).<br>'
                '- المشاركون يشملون المستضيف + جميع الباحثين المقبولين.<br>'
                '- الرسائل تظهر في القسم المضمّن أدناه.'
            ),
        }),
        ('التواريخ', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    @admin.display(description='عدد المشاركين')
    def get_participants_count(self, obj):
        """Return the number of participants in a thread."""
        return obj.participants.count()


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    """
    Admin interface configuration for managing messages.

    Usage notes:
    - The contact masking filter is applied automatically when messages
      are sent from the frontend.
    - Messages created from the admin panel bypass the contact masking filter.
    - Message content can be edited if necessary (e.g., to remove policy-violating content).
    """

    list_display = (
        'id',
        'thread',
        'sender',
        'short_content',
        'timestamp',
    )
    list_filter = ('timestamp',)
    search_fields = (
        'content',
        'sender__username',
        'thread__listing__title',
    )
    readonly_fields = ('timestamp',)
    raw_id_fields = ('thread', 'sender')
    list_per_page = 25
    ordering = ('-timestamp',)

    fieldsets = (
        ('بيانات الرسالة', {
            'fields': ('thread', 'sender', 'content'),
            'description': (
                '<strong>تعليمات:</strong><br>'
                '- يمكنك تعديل محتوى الرسالة مباشرة إذا احتوت على محتوى مخالف.<br>'
                '- حارس الاتصالات لا يُطبّق على الرسائل المُعدّلة من هنا.'
            ),
        }),
        ('التوقيت', {
            'fields': ('timestamp',),
            'classes': ('collapse',),
        }),
    )

    @admin.display(description='المحتوى')
    def short_content(self, obj):
        """Return a truncated preview of the message content (first 50 characters)."""
        return obj.content[:50] + '...' if len(obj.content) > 50 else obj.content
