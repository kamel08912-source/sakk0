"""
Django admin configuration for the CustomUser model.

Extends the default UserAdmin with SakanMatch-specific fields
(role, gender, questionnaire completion status).
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """
    Admin interface configuration for managing SakanMatch users.

    Usage notes:
    - Role: Determines user permissions within the platform.
      * seeker: Browses listings and submits join requests.
      * resident_host: Creates listings and manages incoming requests.
      * property_owner: Creates full-unit listings.
    - Gender: Used for enforcing gender segregation in listing visibility.
    - Questionnaire completed: Must be True for seekers and hosts to access the platform.
    """

    model = CustomUser
    list_display = (
        'username',
        'email',
        'first_name',
        'last_name',
        'role',
        'gender',
        'is_questionnaire_completed',
        'is_staff',
        'date_joined',
    )
    list_filter = ('role', 'gender', 'is_questionnaire_completed', 'is_staff', 'is_active')
    search_fields = ('username', 'email', 'first_name', 'last_name')
    list_per_page = 25
    ordering = ('-date_joined',)

    fieldsets = UserAdmin.fieldsets + (
        ('بيانات SakanMatch', {
            'fields': ('role', 'gender', 'is_questionnaire_completed'),
            'description': (
                '<strong>تعليمات:</strong><br>'
                '- <strong>الدور:</strong> يحدد صلاحيات المستخدم (باحث / مستضيف / مالك عقار).<br>'
                '- <strong>الجنس:</strong> يُستخدم لضمان فصل الجنسين في عرض الإعلانات.<br>'
                '- <strong>إكمال الاستبيان:</strong> يجب أن يكون مفعّلاً للباحثين والمستضيفين حتى يتمكنوا من استخدام المنصة.'
            ),
        }),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('بيانات SakanMatch', {
            'fields': ('role', 'gender', 'is_questionnaire_completed'),
            'description': 'حدد دور المستخدم وجنسه عند الإنشاء.',
        }),
    )

    actions = ['suspend_users', 'activate_users']

    @admin.action(description='إيقاف الحسابات المحددة (تعليق)')
    def suspend_users(self, request, queryset):
        """
        Bulk action to suspend selected user accounts (FR-4.5).
        Sets is_active to False, preventing login.
        """
        # Prevent suspending superusers
        count = queryset.filter(is_active=True, is_superuser=False).update(is_active=False)
        self.message_user(request, f'تم إيقاف {count} حساب.')

    @admin.action(description='تفعيل الحسابات المحددة')
    def activate_users(self, request, queryset):
        """Bulk action to reactivate suspended user accounts."""
        count = queryset.filter(is_active=False).update(is_active=True)
        self.message_user(request, f'تم تفعيل {count} حساب.')
