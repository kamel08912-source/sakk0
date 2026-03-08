"""
User profile and lifestyle questionnaire models for the SakanMatch platform.

This module defines the data layer for user profiles and the fully dynamic
MCDM-SAW lifestyle questionnaire used in the roommate compatibility algorithm.

Models:
    - UserProfile: General user profile (profile picture, bio, city, phone number).
    - LifestyleQuestionnaire: Budget range (min/max) plus legacy lifestyle columns.
    - QuestionnaireCriterion: Dynamic questionnaire criterion managed via the admin panel.
      Admin can add any new criterion freely without code changes.
    - CriterionChoice: Individual choice belonging to a criterion, managed via the admin panel.
    - QuestionnaireAnswer: Stores a single user's answer to a single dynamic criterion.
"""

from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _


# --- Saudi city choices (used in UserProfile and Listing models) ---
SAUDI_CITY_CHOICES = (
    ('riyadh', _('الرياض')),
    ('jeddah', _('جدة')),
    ('mecca', _('مكة المكرمة')),
    ('medina', _('المدينة المنورة')),
    ('dammam', _('الدمام')),
    ('khobar', _('الخبر')),
    ('dhahran', _('الظهران')),
    ('tabuk', _('تبوك')),
    ('abha', _('أبها')),
    ('taif', _('الطائف')),
    ('hail', _('حائل')),
    ('jazan', _('جازان')),
    ('najran', _('نجران')),
    ('yanbu', _('ينبع')),
    ('al_ahsa', _('الأحساء')),
    ('buraydah', _('بريدة')),
    ('other', _('أخرى')),
)


# ============================================================
# Dynamic Questionnaire Criteria & Choices
# ============================================================

class QuestionnaireCriterion(models.Model):
    """
    Fully dynamic criterion for the lifestyle questionnaire.

    Admins can create ANY new criterion (e.g., 'programming_skills') directly
    from the admin panel without code changes. Each criterion has its own set
    of CriterionChoice options and a SAW weight.

    Attributes:
        field_name: Unique machine-readable slug (e.g., 'smoking_preference').
            No longer constrained to hardcoded choices.
        label: Arabic display label shown in forms and admin.
        weight: SAW algorithm weight (percentage; all weights are normalized at runtime).
        order: Display order in the questionnaire form.
    """

    field_name = models.CharField(
        _('اسم الحقل'), max_length=50, unique=True,
        help_text=_('معرّف فريد بالإنجليزية (مثال: programming_skills). لا يُغيَّر بعد الإنشاء.'),
    )
    label = models.CharField(
        _('الاسم العربي'), max_length=100,
        help_text=_('النص الذي يظهر للمستخدم في نموذج الاستبيان.'),
    )
    weight = models.PositiveIntegerField(
        _('الوزن في الخوارزمية'), default=20,
        help_text=_('وزن هذا المعيار في خوارزمية SAW (يُطبَّع تلقائياً مع بقية الأوزان).'),
    )
    order = models.PositiveIntegerField(
        _('ترتيب العرض'), default=0,
        help_text=_('ترتيب ظهور المعيار في نموذج الاستبيان (الأقل أولاً).'),
    )

    class Meta:
        ordering = ['order']
        verbose_name = _('معيار الاستبيان')
        verbose_name_plural = _('معايير الاستبيان')

    def __str__(self):
        return self.label


class CriterionChoice(models.Model):
    """
    Single selectable choice belonging to a questionnaire criterion.

    Administrators can add new choices or deactivate existing ones
    (is_active=False) without deleting them from the database, thereby
    preserving historical user responses.

    Attributes:
        criterion: FK to the parent QuestionnaireCriterion.
        value: Integer value stored in the LifestyleQuestionnaire field.
        label: Arabic display text shown in the dropdown.
        is_active: Soft-delete flag; inactive choices are hidden from new forms.
        order: Display order within the criterion's dropdown.
    """

    criterion = models.ForeignKey(
        QuestionnaireCriterion, on_delete=models.CASCADE,
        related_name='choices', verbose_name=_('المعيار'),
    )
    value = models.IntegerField(
        _('القيمة الرقمية'),
        help_text=_('القيمة المخزنة في قاعدة البيانات (عدد صحيح).'),
    )
    label = models.CharField(
        _('نص الخيار'), max_length=200,
        help_text=_('النص الذي يظهر للمستخدم في القائمة المنسدلة.'),
    )
    is_active = models.BooleanField(
        _('مفعّل'), default=True,
        help_text=_('إلغاء التفعيل يخفي الخيار من النماذج الجديدة دون حذف بيانات المستخدمين السابقين.'),
    )
    order = models.PositiveIntegerField(
        _('ترتيب العرض'), default=0,
        help_text=_('ترتيب ظهور الخيار في القائمة المنسدلة (الأقل أولاً).'),
    )

    class Meta:
        ordering = ['order', 'value']
        unique_together = [('criterion', 'value')]
        verbose_name = _('خيار المعيار')
        verbose_name_plural = _('خيارات المعايير')

    def __str__(self):
        return f"{self.criterion.label}: {self.label} ({self.value})"


class UserProfile(models.Model):
    """
    General user profile linked to the Django User model via a OneToOne relationship.

    Stores supplementary personal information that is displayed on the user's
    public profile page but does not factor into the compatibility algorithm.

    Attributes:
        profile_picture: Optional profile image (ImageField).
        bio: Short biographical description.
        city: City of residence (selected from Saudi city choices).
        phone_number: Optional mobile number (not displayed publicly).
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='profile', verbose_name=_('المستخدم')
    )
    profile_picture = models.ImageField(
        _('الصورة الشخصية'),
        upload_to='profile_pics/',
        blank=True,
        null=True,
    )
    bio = models.TextField(
        _('نبذة تعريفية'),
        max_length=500,
        blank=True,
        default='',
    )
    city = models.CharField(
        _('المدينة'),
        max_length=20,
        choices=SAUDI_CITY_CHOICES,
        blank=True,
        default='',
    )
    phone_number = models.CharField(
        _('رقم الجوال'),
        max_length=15,
        blank=True,
        default='',
        help_text=_('مثال: 05XXXXXXXX'),
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('ملف شخصي')
        verbose_name_plural = _('الملفات الشخصية')

    def __str__(self):
        return f"ملف {self.user.username}"


class LifestyleQuestionnaire(models.Model):
    """
    Lifestyle questionnaire linked to the Django User model via a OneToOne relationship.

    Serves as the primary input for the SAW (Simple Additive Weighting) compatibility
    algorithm. Each lifestyle criterion is measured on a 1-5 ordinal scale.

    Attributes:
        smoking_preference: Smoking tolerance (1 = smoker, 5 = absolutely no smoking).
        sleeping_habit: Sleep schedule (1 = night owl, 5 = very early sleeper).
        cleanliness_level: Cleanliness standard (1 = relaxed, 5 = very meticulous).
        social_activity: Social preference (1 = introverted, 5 = highly social).
        budget_min / budget_max: Acceptable monthly budget range (SAR).
    """

    SMOKING_CHOICES = (
        (1, _('مدخن')),
        (2, _('أفضل السكن مع مدخنين')),
        (3, _('لا أمانع')),
        (4, _('أفضل السكن مع غير مدخنين')),
        (5, _('لا أقبل التدخين إطلاقاً')),
    )
    SLEEPING_CHOICES = (
        (1, _('كائن ليلي جداً')),
        (2, _('أسهر غالباً')),
        (3, _('مرن')),
        (4, _('أنام مبكراً غالباً')),
        (5, _('أنام مبكراً جداً')),
    )
    CLEANLINESS_CHOICES = (
        (1, _('مسترخي جداً')),
        (2, _('متساهل نوعاً ما')),
        (3, _('معتدل')),
        (4, _('مرتب وأهتم بالنظافة')),
        (5, _('دقيق جداً في النظافة')),
    )
    SOCIAL_CHOICES = (
        (1, _('انطوائي جداً')),
        (2, _('هادئ')),
        (3, _('معتدل')),
        (4, _('اجتماعي')),
        (5, _('اجتماعي جداً وأحب الضيوف')),
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='questionnaire', verbose_name=_('المستخدم')
    )

    smoking_preference = models.IntegerField(_('التدخين'), choices=SMOKING_CHOICES, default=3)
    sleeping_habit = models.IntegerField(_('عادات النوم'), choices=SLEEPING_CHOICES, default=3)
    cleanliness_level = models.IntegerField(_('مستوى النظافة'), choices=CLEANLINESS_CHOICES, default=3)
    social_activity = models.IntegerField(_('النشاط الاجتماعي'), choices=SOCIAL_CHOICES, default=3)

    budget_min = models.IntegerField(_('الميزانية كحد أدنى'), default=0)
    budget_max = models.IntegerField(_('الميزانية كحد أقصى'), default=1000)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('استبيان نمط الحياة')
        verbose_name_plural = _('استبيانات نمط الحياة')

    def __str__(self):
        return f"استبيان {self.user.username}"


class QuestionnaireAnswer(models.Model):
    """
    Stores a single user's answer to a single dynamic questionnaire criterion.

    This model replaces the hardcoded LifestyleQuestionnaire columns for
    lifestyle criteria. Each user has one QuestionnaireAnswer per criterion.
    Budget remains on LifestyleQuestionnaire (min/max range).

    Attributes:
        user: The user who submitted the answer.
        criterion: FK to the QuestionnaireCriterion being answered.
        value: The integer value selected from CriterionChoice options.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='questionnaire_answers',
        verbose_name=_('المستخدم'),
    )
    criterion = models.ForeignKey(
        QuestionnaireCriterion,
        on_delete=models.CASCADE,
        related_name='answers',
        verbose_name=_('المعيار'),
    )
    value = models.IntegerField(
        _('القيمة المختارة'),
        help_text=_('القيمة الرقمية التي اختارها المستخدم من خيارات المعيار.'),
    )

    class Meta:
        unique_together = ('user', 'criterion')
        verbose_name = _('إجابة الاستبيان')
        verbose_name_plural = _('إجابات الاستبيان')

    def __str__(self):
        return f"{self.user.username} - {self.criterion.label}: {self.value}"
