"""
Custom User Model for the SakanMatch platform.

Extends Django's AbstractUser with the following additional fields:
- role: one of seeker, resident_host, or property_owner.
- gender: male or female, used to enforce gender-segregated listing visibility.
- is_questionnaire_completed: tracks whether the lifestyle questionnaire has been
  completed; required by the Gatekeeper middleware before granting browsing access.
"""

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class CustomUser(AbstractUser):
    """
    Custom user model for the SakanMatch platform.

    Roles:
        seeker: a housing seeker who must complete the lifestyle questionnaire.
        resident_host: a resident host who must complete the lifestyle questionnaire.
        property_owner: a property owner who bypasses the questionnaire requirement.

    Business Rules:
        - Gender segregation: users only see listings that match their gender.
        - Gatekeeper: seekers and resident hosts cannot browse the platform
          until they have completed the lifestyle questionnaire.
    """

    ROLE_CHOICES = (
        ('seeker', _('باحث عن سكن')),
        ('resident_host', _('مستضيف مقيم')),
        ('property_owner', _('مالك عقار')),
    )
    GENDER_CHOICES = (
        ('male', _('ذكر')),
        ('female', _('أنثى')),
    )

    role = models.CharField(_('الدور'), max_length=20, choices=ROLE_CHOICES, default='seeker')
    gender = models.CharField(_('الجنس'), max_length=10, choices=GENDER_CHOICES)
    is_questionnaire_completed = models.BooleanField(_('تم إكمال الاستبيان'), default=False)

    @property
    def is_gatekeeper_required(self):
        """Return True if the user must complete the questionnaire before browsing (seekers and resident hosts only)."""
        return self.role in ['seeker', 'resident_host']

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"
