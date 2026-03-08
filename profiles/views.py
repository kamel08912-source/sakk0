"""
Profile and lifestyle questionnaire views for the SakanMatch platform.

This module provides views for displaying, editing, and managing user profiles
and the fully dynamic MCDM-SAW lifestyle questionnaire.

Views:
    - view_profile: Display the user's own profile or another user's profile.
    - edit_profile: Edit profile information and basic user details.
    - questionnaire_view: Complete or update the lifestyle questionnaire.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings

from .models import (
    LifestyleQuestionnaire, UserProfile,
    QuestionnaireCriterion, QuestionnaireAnswer,
)
from .forms import QuestionnaireForm, UserProfileForm, UserBasicInfoForm


@login_required
def view_profile(request, user_id=None):
    """
    Display a user profile page.

    If no user_id is provided, the authenticated user's own profile is shown.
    If a user_id is supplied, the corresponding user's profile is displayed
    in read-only mode. A UserProfile instance is created automatically if
    one does not already exist.
    """
    if user_id:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        profile_user = get_object_or_404(User, pk=user_id)
    else:
        profile_user = request.user

    # Create a profile if one does not exist
    profile, _ = UserProfile.objects.get_or_create(user=profile_user)

    # Retrieve the lifestyle questionnaire if it exists
    questionnaire = None
    try:
        questionnaire = profile_user.questionnaire
    except LifestyleQuestionnaire.DoesNotExist:
        pass

    # Load dynamic questionnaire answers for display
    answers = QuestionnaireAnswer.objects.filter(
        user=profile_user
    ).select_related('criterion')

    is_own_profile = (profile_user == request.user)

    context = {
        'profile_user': profile_user,
        'profile': profile,
        'questionnaire': questionnaire,
        'answers': answers,
        'is_own_profile': is_own_profile,
    }
    return render(request, 'profiles/view_profile.html', context)


@login_required
def edit_profile(request):
    """
    Edit the user profile and basic account information (first/last name).

    Utilizes two forms simultaneously:
        - UserBasicInfoForm: For updating first and last name fields.
        - UserProfileForm: For updating profile picture, bio, city, and phone number.
    """
    # Create a profile if one does not exist
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        basic_form = UserBasicInfoForm(request.POST)
        profile_form = UserProfileForm(request.POST, request.FILES, instance=profile)

        if basic_form.is_valid() and profile_form.is_valid():
            # Save first and last name
            request.user.first_name = basic_form.cleaned_data['first_name']
            request.user.last_name = basic_form.cleaned_data['last_name']
            request.user.save()

            # Save profile data
            profile_form.save()

            messages.success(request, 'تم تحديث ملفك الشخصي بنجاح.')
            return redirect('profiles:view_profile')
    else:
        basic_form = UserBasicInfoForm(initial={
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
        })
        profile_form = UserProfileForm(instance=profile)

    context = {
        'basic_form': basic_form,
        'profile_form': profile_form,
    }
    return render(request, 'profiles/edit_profile.html', context)


@login_required
def questionnaire_view(request):
    """
    Complete or update the lifestyle questionnaire.

    Saves dynamic criterion answers to QuestionnaireAnswer model and
    budget range to LifestyleQuestionnaire. Supports both first-time
    completion (gatekeeper) and subsequent updates.

    Business rules:
        - Only seekers and resident hosts are required to fill in the questionnaire.
        - First-time completion (gatekeeper): the questionnaire must be submitted
          before the user can browse the platform.
        - Subsequent visits: the user may update their responses at any time.
    """
    # Restrict access to seekers and resident hosts only
    if not request.user.is_gatekeeper_required:
        messages.info(request, 'هذا الاستبيان مخصص للباحثين والمستضيفين فقط.')
        return redirect('join_requests:dashboard')

    # Determine whether this is the first submission (gatekeeper) or an update
    is_first_time = not request.user.is_questionnaire_completed

    if request.method == 'POST':
        form = QuestionnaireForm(request.POST, user=request.user)
        if form.is_valid():
            # Save budget to LifestyleQuestionnaire (get_or_create)
            questionnaire, _ = LifestyleQuestionnaire.objects.get_or_create(
                user=request.user
            )
            questionnaire.budget_min = form.cleaned_data['budget_min']
            questionnaire.budget_max = form.cleaned_data['budget_max']

            # Also sync legacy columns for backward compatibility
            _sync_legacy_columns(questionnaire, form)
            questionnaire.save()

            # Save dynamic criterion answers to QuestionnaireAnswer
            for criterion in form.criteria:
                field_key = f'criterion_{criterion.field_name}'
                value = form.cleaned_data[field_key]
                QuestionnaireAnswer.objects.update_or_create(
                    user=request.user,
                    criterion=criterion,
                    defaults={'value': value},
                )

            # Mark the questionnaire as completed
            request.user.is_questionnaire_completed = True
            request.user.save()

            if is_first_time:
                messages.success(request, 'تم حفظ بياناتك بنجاح! يمكنك الآن تصفح المنصة والبحث عن شريك السكن المثالي.')
            else:
                messages.success(request, 'تم تحديث تفضيلاتك بنجاح.')
            return redirect('profiles:view_profile')
    else:
        form = QuestionnaireForm(user=request.user)

    context = {
        'form': form,
        'is_first_time': is_first_time,
    }
    return render(request, 'profiles/questionnaire.html', context)


# --- Legacy column mapping for backward compatibility ---
_LEGACY_FIELD_MAP = {
    'smoking_preference': 'smoking_preference',
    'sleeping_habit': 'sleeping_habit',
    'cleanliness_level': 'cleanliness_level',
    'social_activity': 'social_activity',
}


def _sync_legacy_columns(questionnaire, form):
    """
    Sync the 4 original LifestyleQuestionnaire columns from form data.

    This ensures backward compatibility with any code that reads the legacy
    columns directly. Only syncs values for criteria that map to known columns.
    """
    for criterion in form.criteria:
        field_key = f'criterion_{criterion.field_name}'
        legacy_col = _LEGACY_FIELD_MAP.get(criterion.field_name)
        if legacy_col and field_key in form.cleaned_data:
            setattr(questionnaire, legacy_col, form.cleaned_data[field_key])
