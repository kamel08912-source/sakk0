"""
Compatibility Engine Services (MCDM-SAW Engine).

Implements the Simple Additive Weighting (SAW) algorithm for computing
pairwise compatibility scores between users based on their dynamic
questionnaire answers (QuestionnaireAnswer model).

Budget is calculated separately and returned as an informational score.
It does NOT affect the SAW total_match_percentage. The 50% acceptance
threshold applies only to the lifestyle compatibility score.

Dynamic weights and scale:
    Weights and max-diff values are loaded from QuestionnaireCriterion
    and CriterionChoice models in the database. If the DB is empty
    (e.g., during tests), hardcoded fallback values are used.

Fallback weights (lifestyle only):
    - Smoking preference: 20
    - Sleeping habit: 15
    - Cleanliness level: 15
    - Social activity: 20
    Total: 70 (normalized to 100% internally)

Minimum compatibility threshold: 50% (enforced at the view layer).
"""

# --- Hardcoded fallback values (used when DB criteria are empty) ---
_FALLBACK_WEIGHTS = {
    'smoking_preference': 20,
    'sleeping_habit': 15,
    'cleanliness_level': 15,
    'social_activity': 20,
}
_FALLBACK_MAX_DIFF = 4  # max_value - min_value = 5 - 1

# Legacy field -> attribute mapping for fallback mode
_LEGACY_FIELDS = ['smoking_preference', 'sleeping_habit', 'cleanliness_level', 'social_activity']

# Short-key aliases for template display (field_name -> short key)
_SHORT_KEY_MAP = {
    'smoking_preference': 'smoking',
    'sleeping_habit': 'sleeping',
    'cleanliness_level': 'cleanliness',
    'social_activity': 'social',
}


def _load_dynamic_config():
    """
    Load criteria config (weights, max_diffs, field_names) from the database.

    Returns:
        list: criteria_config -- a list of dicts:
            [{'field_name': str, 'weight': int, 'max_diff': int}, ...]

    Falls back to hardcoded values if DB has no criteria records
    (e.g., in test environments without data migration applied).
    """
    try:
        from profiles.models import QuestionnaireCriterion

        criteria = QuestionnaireCriterion.objects.prefetch_related('choices').all()
        if not criteria.exists():
            # Return fallback config
            config = []
            for fn, w in _FALLBACK_WEIGHTS.items():
                config.append({
                    'field_name': fn,
                    'weight': w,
                    'max_diff': _FALLBACK_MAX_DIFF,
                })
            return config

        config = []
        for criterion in criteria:
            # Calculate max_diff from active choices
            active_values = list(
                criterion.choices.filter(is_active=True).values_list('value', flat=True)
            )
            if len(active_values) >= 2:
                max_diff = max(active_values) - min(active_values)
            else:
                max_diff = _FALLBACK_MAX_DIFF

            config.append({
                'field_name': criterion.field_name,
                'weight': criterion.weight,
                'max_diff': max_diff,
            })

        return config

    except Exception:
        # If anything goes wrong (e.g., table doesn't exist yet), use fallbacks
        config = []
        for fn, w in _FALLBACK_WEIGHTS.items():
            config.append({
                'field_name': fn,
                'weight': w,
                'max_diff': _FALLBACK_MAX_DIFF,
            })
        return config


def _get_user_answers(user):
    """
    Load a user's questionnaire answers as a dict: {field_name: value}.

    First tries the dynamic QuestionnaireAnswer model. If no answers
    exist, falls back to reading the legacy LifestyleQuestionnaire columns.

    Args:
        user: The User instance.

    Returns:
        dict: {field_name: int_value} for all answered criteria.
    """
    try:
        from profiles.models import QuestionnaireAnswer
        answers = dict(
            QuestionnaireAnswer.objects.filter(user=user).values_list(
                'criterion__field_name', 'value'
            )
        )
        if answers:
            return answers
    except Exception:
        pass

    # Fallback: read from legacy LifestyleQuestionnaire columns
    try:
        q = user.questionnaire
        return {fn: getattr(q, fn, 3) for fn in _LEGACY_FIELDS}
    except Exception:
        return {}


def _calculate_budget_match(questionnaire_a, questionnaire_b):
    """
    Calculate budget compatibility using range-overlap logic.

    Returns an integer 0-100 representing the budget match percentage.
    This is a separate informational score and does NOT affect the
    SAW lifestyle compatibility score.

    Args:
        questionnaire_a: LifestyleQuestionnaire instance for the first user.
        questionnaire_b: LifestyleQuestionnaire instance for the second user.

    Returns:
        int: Budget match percentage (0-100).
    """
    a_min = questionnaire_a.budget_min
    a_max = questionnaire_a.budget_max
    b_min = questionnaire_b.budget_min
    b_max = questionnaire_b.budget_max

    overlap_min = max(a_min, b_min)
    overlap_max = min(a_max, b_max)

    if overlap_min <= overlap_max:
        return 100

    if a_min > b_max:
        gap = a_min - b_max
    else:
        gap = b_min - a_max

    max_budget = max(a_max, b_max)

    if max_budget == 0 or gap >= max_budget:
        return 0

    return int(max(0, 1 - (gap / max_budget)) * 100)


def calculate_compatibility(questionnaire_a, questionnaire_b):
    """
    Compute the compatibility percentage between two users using the
    Simple Additive Weighting (SAW) algorithm on lifestyle criteria only.

    Budget is calculated separately and returned as an informational field.
    It does NOT affect the total_match_percentage.

    Accepts either LifestyleQuestionnaire instances (for backward
    compatibility) or User instances. Internally loads answers from
    QuestionnaireAnswer model (with legacy fallback).

    Args:
        questionnaire_a: LifestyleQuestionnaire instance for the first user.
        questionnaire_b: LifestyleQuestionnaire instance for the second user.

    Returns:
        dict: Contains the following keys:
            - total_match_percentage (int): Lifestyle-only compatibility score (0-100).
            - budget_match_percentage (int): Budget compatibility score (0-100), informational only.
            - details (dict): Per-criterion compatibility percentages. Contains both
              full field_name keys and short alias keys for template convenience.

    Algorithm:
        For each lifestyle criterion, calculates similarity = 1 - (|diff| / max_diff).
        Weighted sum is then normalized to a 0-100 percentage.
        Budget uses range-overlap logic, returned separately.
    """
    # Extract user objects from questionnaire instances
    user_a = questionnaire_a.user
    user_b = questionnaire_b.user

    # Load dynamic answers for both users
    answers_a = _get_user_answers(user_a)
    answers_b = _get_user_answers(user_b)

    # Load dynamic criteria configuration from DB (or fallback)
    criteria_config = _load_dynamic_config()

    score = 0
    details = {}

    # Compute total weight (lifestyle criteria only, no budget)
    total_weight = sum(c['weight'] for c in criteria_config)
    if total_weight == 0:
        total_weight = 100  # safety fallback

    # --- Score each dynamic criterion ---
    for crit in criteria_config:
        fn = crit['field_name']
        val_a = answers_a.get(fn)
        val_b = answers_b.get(fn)

        if val_a is None or val_b is None:
            # If either user has no answer for this criterion, skip it
            # (do not penalize, just exclude from scoring)
            details[fn] = 0
            # Also set the short alias
            short = _SHORT_KEY_MAP.get(fn)
            if short:
                details[short] = 0
            continue

        diff = abs(val_a - val_b)
        max_d = crit['max_diff'] or _FALLBACK_MAX_DIFF
        match_ratio = max(0, 1 - (diff / max_d))
        normalized_weight = (crit['weight'] / total_weight) * 100
        score += match_ratio * normalized_weight
        criterion_pct = int(match_ratio * 100)
        details[fn] = criterion_pct
        # Also set the short alias for template convenience
        short = _SHORT_KEY_MAP.get(fn)
        if short:
            details[short] = criterion_pct

    # --- Budget (separate informational score, NOT part of SAW total) ---
    budget_pct = _calculate_budget_match(questionnaire_a, questionnaire_b)
    details['budget'] = budget_pct

    total_match = int(score)

    return {
        'total_match_percentage': total_match,
        'budget_match_percentage': budget_pct,
        'details': details,
    }
