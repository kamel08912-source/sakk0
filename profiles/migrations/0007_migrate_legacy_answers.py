"""
Data migration: Migrate existing LifestyleQuestionnaire answers to QuestionnaireAnswer.

For each user who has a LifestyleQuestionnaire record, creates QuestionnaireAnswer
rows for the 4 legacy lifestyle criteria (smoking, sleeping, cleanliness, social).
Budget data remains on LifestyleQuestionnaire and is not migrated.
"""

from django.db import migrations

# Legacy field_name -> LifestyleQuestionnaire column mapping
LEGACY_FIELDS = [
    'smoking_preference',
    'sleeping_habit',
    'cleanliness_level',
    'social_activity',
]


def migrate_answers_forward(apps, schema_editor):
    """Forward: Copy legacy column values into QuestionnaireAnswer rows."""
    LifestyleQuestionnaire = apps.get_model('profiles', 'LifestyleQuestionnaire')
    QuestionnaireCriterion = apps.get_model('profiles', 'QuestionnaireCriterion')
    QuestionnaireAnswer = apps.get_model('profiles', 'QuestionnaireAnswer')

    # Build a mapping: field_name -> criterion instance
    criteria_map = {}
    for criterion in QuestionnaireCriterion.objects.all():
        if criterion.field_name in LEGACY_FIELDS:
            criteria_map[criterion.field_name] = criterion

    if not criteria_map:
        # No criteria in DB (test env), nothing to migrate
        return

    for questionnaire in LifestyleQuestionnaire.objects.all():
        user = questionnaire.user
        for field_name in LEGACY_FIELDS:
            criterion = criteria_map.get(field_name)
            if not criterion:
                continue
            value = getattr(questionnaire, field_name, None)
            if value is not None:
                QuestionnaireAnswer.objects.get_or_create(
                    user=user,
                    criterion=criterion,
                    defaults={'value': value},
                )


def migrate_answers_reverse(apps, schema_editor):
    """Reverse: Delete only QuestionnaireAnswer rows for legacy criteria."""
    QuestionnaireAnswer = apps.get_model('profiles', 'QuestionnaireAnswer')
    QuestionnaireAnswer.objects.filter(
        criterion__field_name__in=LEGACY_FIELDS
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('profiles', '0006_dynamic_questionnaire_answers'),
    ]

    operations = [
        migrations.RunPython(migrate_answers_forward, migrate_answers_reverse),
    ]
