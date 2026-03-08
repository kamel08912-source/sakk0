"""
Profile and lifestyle questionnaire forms for the SakanMatch platform.

This module provides Django forms for user profile management and the
fully dynamic MCDM-SAW lifestyle questionnaire.

Forms:
    - UserProfileForm: Edit profile fields (picture, bio, city, phone number).
    - UserBasicInfoForm: Edit basic account information (first and last name).
    - QuestionnaireForm: Fully dynamic lifestyle questionnaire.
      Fields are generated at runtime from QuestionnaireCriterion records
      in the database. Budget fields (min/max) are always included.
"""

from django import forms
from .models import (
    LifestyleQuestionnaire, UserProfile,
    QuestionnaireCriterion, QuestionnaireAnswer,
)


class UserProfileForm(forms.ModelForm):
    """ModelForm for editing the user profile (picture, bio, city, phone number)."""

    class Meta:
        model = UserProfile
        fields = ['profile_picture', 'bio', 'city', 'phone_number']
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 3, 'placeholder': 'اكتب نبذة تعريفية عنك...'}),
            'phone_number': forms.TextInput(attrs={'placeholder': '05XXXXXXXX', 'dir': 'ltr'}),
            'city': forms.Select(attrs={'class': 'form-select'}),
        }


class UserBasicInfoForm(forms.Form):
    """Standard form for editing the user's first and last name."""

    first_name = forms.CharField(
        label='الاسم الأول',
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )
    last_name = forms.CharField(
        label='اسم العائلة',
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )


class QuestionnaireForm(forms.Form):
    """
    Fully dynamic lifestyle questionnaire form.

    Generates one dropdown field per QuestionnaireCriterion record in the
    database, plus fixed budget_min / budget_max fields. No ModelForm is
    used because criteria are dynamic and stored in QuestionnaireAnswer rows.
    """

    # Budget fields are always present (not criterion-based)
    budget_min = forms.IntegerField(
        label='الميزانية كحد أدنى',
        initial=0,
        widget=forms.NumberInput(attrs={'class': 'form-control'}),
    )
    budget_max = forms.IntegerField(
        label='الميزانية كحد أقصى',
        initial=1000,
        widget=forms.NumberInput(attrs={'class': 'form-control'}),
    )

    def __init__(self, *args, user=None, **kwargs):
        """
        Build dynamic criterion fields from the database.

        Args:
            user: The user whose existing answers should be loaded as initial values.
        """
        super().__init__(*args, **kwargs)
        self.user = user
        self.criteria = list(
            QuestionnaireCriterion.objects.prefetch_related('choices').order_by('order')
        )

        # Load existing answers for this user (if any)
        existing_answers = {}
        if user:
            existing_answers = dict(
                QuestionnaireAnswer.objects.filter(user=user).values_list(
                    'criterion__field_name', 'value'
                )
            )

        # Load existing budget values from LifestyleQuestionnaire (if any)
        if user:
            try:
                questionnaire = user.questionnaire
                self.fields['budget_min'].initial = questionnaire.budget_min
                self.fields['budget_max'].initial = questionnaire.budget_max
            except LifestyleQuestionnaire.DoesNotExist:
                pass

        # Dynamically create a field for each criterion
        # Insert criterion fields BEFORE budget fields in display order
        ordered_fields = {}
        for criterion in self.criteria:
            field_key = f'criterion_{criterion.field_name}'
            active_choices = criterion.choices.filter(
                is_active=True
            ).order_by('order', 'value')

            choices_list = [('', '---------')]
            choices_list += [(c.value, c.label) for c in active_choices]

            initial_value = existing_answers.get(criterion.field_name, '')
            ordered_fields[field_key] = forms.TypedChoiceField(
                label=criterion.label,
                choices=choices_list,
                coerce=int,
                empty_value=None,
                required=True,
                initial=initial_value,
                widget=forms.Select(attrs={'class': 'form-select'}),
            )

        # Reorder fields: criterion fields first, then budget fields
        ordered_fields['budget_min'] = self.fields['budget_min']
        ordered_fields['budget_max'] = self.fields['budget_max']
        self.fields = ordered_fields
