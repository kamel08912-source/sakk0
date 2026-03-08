"""
Django admin configuration for the profiles application.

Registers and configures admin interfaces for user profiles, lifestyle
questionnaires, and the fully dynamic questionnaire criteria system.

Admin classes:
    - UserProfileAdmin: Manage user profiles (picture, bio, city, phone number).
    - LifestyleQuestionnaireAdmin: Manage lifestyle questionnaires (budget + legacy fields).
    - QuestionnaireCriterionAdmin: Manage dynamic questionnaire criteria and their choices.
      Admin can add ANY new criterion freely without code changes.
    - QuestionnaireAnswerAdmin: Read-only view of user answers.

Notes:
    - User profiles are created automatically when a user visits their profile page.
    - Questionnaires are created when a user completes the lifestyle form.
    - Administrators can add, edit, or deactivate questionnaire choices
      through the Questionnaire Criteria section.
"""

from django.contrib import admin
from .models import (
    UserProfile, LifestyleQuestionnaire,
    QuestionnaireCriterion, CriterionChoice,
    QuestionnaireAnswer,
)


# ============================================================
# UserProfile Admin
# ============================================================

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    """
    Admin interface for managing user profiles.

    Displays general profile information (picture, bio, city, phone number).
    These fields are informational and do not influence the compatibility
    algorithm; the lifestyle questionnaire is managed separately.
    """

    list_display = ('user', 'city', 'phone_number', 'updated_at')
    list_filter = ('city',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'bio')
    readonly_fields = ('created_at', 'updated_at')
    raw_id_fields = ('user',)
    list_per_page = 25

    fieldsets = (
        ('المستخدم', {
            'fields': ('user',),
            'description': 'المستخدم المرتبط بهذا الملف الشخصي. كل مستخدم لديه ملف شخصي واحد فقط (OneToOne).',
        }),
        ('المعلومات الشخصية', {
            'fields': ('profile_picture', 'bio', 'city', 'phone_number'),
            'description': (
                'معلومات عامة تظهر في صفحة الملف الشخصي. '
                'رقم الجوال والبريد الإلكتروني لا يظهران للمستخدمين الآخرين — '
                'فقط صاحب الملف الشخصي يراهما.'
            ),
        }),
        ('التواريخ', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
            'description': 'تواريخ الإنشاء والتحديث (تلقائية — للقراءة فقط).',
        }),
    )


# ============================================================
# LifestyleQuestionnaire Admin (user answers - budget + legacy)
# ============================================================

@admin.register(LifestyleQuestionnaire)
class LifestyleQuestionnaireAdmin(admin.ModelAdmin):
    """
    Admin interface for managing lifestyle questionnaires.

    The lifestyle questionnaire stores the budget range and legacy lifestyle
    columns. Dynamic criterion answers are stored in QuestionnaireAnswer.
    """

    list_display = (
        'user',
        'smoking_preference',
        'sleeping_habit',
        'cleanliness_level',
        'social_activity',
        'budget_min',
        'budget_max',
        'updated_at',
    )
    list_filter = ('smoking_preference', 'sleeping_habit', 'cleanliness_level', 'social_activity')
    search_fields = ('user__username', 'user__email')
    readonly_fields = ('created_at', 'updated_at')
    raw_id_fields = ('user',)
    list_per_page = 25

    fieldsets = (
        ('المستخدم', {
            'fields': ('user',),
            'description': 'المستخدم صاحب هذا الاستبيان. كل مستخدم لديه استبيان واحد فقط (OneToOne).',
        }),
        ('معايير نمط الحياة (أعمدة قديمة)', {
            'fields': ('smoking_preference', 'sleeping_habit', 'cleanliness_level', 'social_activity'),
            'description': (
                'هذه الأعمدة تُحفظ للتوافق مع النظام القديم. '
                'الإجابات الديناميكية الجديدة مخزنة في «إجابات الاستبيان». '
                'لتعديل الخيارات المتاحة، استخدم «معايير الاستبيان».'
            ),
        }),
        ('الميزانية الشهرية (ريال سعودي)', {
            'fields': ('budget_min', 'budget_max'),
            'description': (
                'نطاق الميزانية الشهرية التي يقبلها المستخدم. '
                'تُشكّل الميزانية 30% من وزن التوافق الإجمالي — '
                'وهي أعلى معيار وزناً في الخوارزمية.'
            ),
        }),
        ('التواريخ', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
            'description': 'تواريخ الإنشاء والتحديث (تلقائية — للقراءة فقط).',
        }),
    )


# ============================================================
# Dynamic Questionnaire Criteria & Choices Admin
# ============================================================

class CriterionChoiceInline(admin.TabularInline):
    """
    Inline admin for criterion choices, embedded within the criterion detail page.

    Allows administrators to add, edit, or deactivate choices directly from
    the parent criterion page without navigating to a separate interface.
    """

    model = CriterionChoice
    extra = 1  # Number of extra blank rows displayed
    fields = ('value', 'label', 'is_active', 'order')
    ordering = ('order', 'value')


@admin.register(QuestionnaireCriterion)
class QuestionnaireCriterionAdmin(admin.ModelAdmin):
    """
    Admin interface for managing dynamic questionnaire criteria.

    Admins can freely create ANY new criterion (e.g., 'programming_skills')
    with its own set of choices. No code changes are required.

    Provides the following capabilities:
        - Create brand-new criteria with a unique field_name slug and Arabic label.
        - Edit the display text of available choices (e.g., rename a smoking option).
        - Add new choices to a criterion (e.g., add a sixth smoking level).
        - Deactivate choices (hide them from new forms without deleting historical data).
        - Adjust criterion weights used in the SAW compatibility algorithm.

    Important considerations:
        - Deactivating a choice does not remove data from users who previously selected it.
        - Adding a choice with a new numeric value extends the algorithm's scale automatically.
        - Weights are normalized at runtime so their sum always equals 100%.
    """

    list_display = ('label', 'field_name', 'weight', 'order', 'choices_count')
    list_editable = ('weight', 'order')
    ordering = ('order',)
    inlines = [CriterionChoiceInline]

    fieldsets = (
        ('بيانات المعيار', {
            'fields': ('field_name', 'label', 'weight', 'order'),
            'description': (
                'أنشئ معياراً جديداً بإدخال اسم حقل فريد بالإنجليزية (مثال: programming_skills) '
                'واسم عربي يظهر للمستخدم. '
                'الوزن (weight) يحدد أهمية هذا المعيار في خوارزمية التوافق. '
                'الأوزان تُطبَّع تلقائياً — لا يشترط أن يكون مجموعها 100.'
            ),
        }),
    )

    def choices_count(self, obj):
        """Return the count of active choices for this criterion."""
        return obj.choices.filter(is_active=True).count()
    choices_count.short_description = 'عدد الخيارات المفعّلة'


# ============================================================
# QuestionnaireAnswer Admin (user answers to dynamic criteria)
# ============================================================

@admin.register(QuestionnaireAnswer)
class QuestionnaireAnswerAdmin(admin.ModelAdmin):
    """
    Admin interface for viewing user answers to dynamic questionnaire criteria.

    Primarily read-only for auditing purposes. Answers are managed through
    the questionnaire form, not directly in the admin panel.
    """

    list_display = ('user', 'criterion', 'value')
    list_filter = ('criterion',)
    search_fields = ('user__username', 'criterion__label')
    raw_id_fields = ('user',)
    list_per_page = 50
