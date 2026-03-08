# Technical Documentation — SakanMatch

> Comprehensive technical reference for the SakanMatch shared-housing platform.

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Application Modules](#2-application-modules)
3. [Data Models](#3-data-models)
4. [MCDM-SAW Compatibility Algorithm](#4-mcdm-saw-compatibility-algorithm)
5. [Dynamic Questionnaire System](#5-dynamic-questionnaire-system)
6. [Gatekeeper Middleware](#6-gatekeeper-middleware)
7. [Listing Lifecycle](#7-listing-lifecycle)
8. [Contact Guard (Message Blocking)](#8-contact-guard-message-blocking)
9. [Security and Business Rules](#9-security-and-business-rules)
10. [Admin Panel](#10-admin-panel)
11. [Project File Structure](#11-project-file-structure)

---

## 1. Architecture Overview

### Architectural Pattern

The platform is built as a **Django Monolithic MPA** (Multi-Page Application):

- **No** Django REST Framework or external APIs
- **No** React or any JavaScript framework
- **No** JSON fetching or AJAX calls
- The front end is rendered entirely through **Django Templates** combined with **Bootstrap 5 RTL**
- Typography: **Tajawal** (an Arabic-optimised web font)
- Layout direction: **RTL** (right-to-left)

### Technology Stack

| Component | Technology | Version |
|-----------|-----------|---------|
| Language | Python | 3.13 |
| Framework | Django | 5.2 |
| Database | SQLite | 3.x |
| Front End | Bootstrap 5 RTL | 5.x |
| Bootstrap Integration | django-bootstrap5 | 26.x |
| Image Processing | Pillow | 11.3.0 |

### Core Django Configuration

**File:** `sakanmatch_project/settings.py`

```python
INSTALLED_APPS = [
    ...
    'django_bootstrap5',     # Actual module name (not 'bootstrap5')
    'accounts',
    'core',
    'profiles',
    'listings',
    'join_requests',
    'match_engine',
    'messaging',
]

MIDDLEWARE = [
    ...
    'core.middleware.GatekeeperMiddleware',  # Must follow AuthenticationMiddleware
]

AUTH_USER_MODEL = 'accounts.CustomUser'
```

---

## 2. Application Modules

The platform is decomposed into seven Django applications, each encapsulating a distinct functional domain:

| Application | Responsibility |
|-------------|---------------|
| `accounts` | Custom user model (`CustomUser`), registration, login, and logout |
| `core` | Landing page, Gatekeeper middleware, Report model, Notification model, and shared static assets |
| `profiles` | User profile (`UserProfile`), lifestyle questionnaire (`LifestyleQuestionnaire`), dynamic criteria management |
| `listings` | Listing model, browsing views, mock payment flow, and admin review actions |
| `join_requests` | Join request model (`JoinRequest`), seeker/host dashboards, accept/reject processing with auto-cancel logic |
| `match_engine` | MCDM-SAW algorithm for pairwise and group compatibility computation |
| `messaging` | Group conversation threads (`Thread`), messages (`Message`), and the Contact Guard (blocks messages with contact info) |

---

## 3. Data Models

### 3.1 CustomUser

**File:** `accounts/models.py`

This model extends Django's `AbstractUser` and introduces three additional fields:

| Field | Type | Description |
|-------|------|-------------|
| `role` | CharField(20) | User role: `seeker` / `resident_host` / `property_owner` |
| `gender` | CharField(10) | Gender: `male` / `female` — used to enforce gender segregation |
| `is_questionnaire_completed` | BooleanField | Indicates whether the user has completed the lifestyle questionnaire; consumed by the Gatekeeper middleware |

**Computed Property:**

```python
@property
def is_gatekeeper_required(self):
    """Only seekers and resident hosts are subject to the Gatekeeper."""
    return self.role in ['seeker', 'resident_host']
```

**User Role Definitions:**

| Role | Description | Questionnaire Required | Browses Listings | Creates Listings |
|------|-------------|:---:|:---:|:---:|
| `seeker` | An individual searching for shared housing | Yes | Yes | No |
| `resident_host` | A current tenant seeking roommates | Yes | No | Yes (`roommate_needed`) |
| `property_owner` | A property owner offering units for rent | No | No | Yes (`full_unit`) |

### 3.2 Listing

**File:** `listings/models.py`

| Field | Type | Description |
|-------|------|-------------|
| `owner` | ForeignKey(CustomUser) | The user who created the listing |
| `listing_type` | CharField | `roommate_needed` or `full_unit` |
| `title` | CharField(200) | Listing title |
| `description` | TextField | Detailed listing description |
| `location` | CharField(255) | Neighbourhood or street address |
| `city` | CharField(20) | City (selected from `SAUDI_CITY_CHOICES`) |
| `price` | DecimalField | Monthly rent in SAR |
| `capacity` | PositiveIntegerField | Number of occupants sought |
| `accepted_count` | PositiveIntegerField | Current number of accepted applicants |
| `status` | CharField(20) | Lifecycle state (see Section 7) |
| `gender_restriction` | CharField(10) | Permitted gender (auto-assigned from owner) |
| `image` | ImageField(upload_to='listings/') | Optional photograph of the unit or room (`blank=True, null=True`) |

**Custom `save()` Method:**

```python
def save(self, *args, **kwargs):
    # 1. Auto-assign gender_restriction from the owner's gender
    if not self.gender_restriction and self.owner_id:
        self.gender_restriction = self.owner.gender

    # 2. Transition to 'full' when capacity is reached (only if currently active)
    if self.status == 'active' and self.accepted_count >= self.capacity:
        self.status = 'full'

    super().save(*args, **kwargs)
```

> **Technical Note:** The model exposes `@property` methods such as `is_active` and `is_full` that evaluate the current state dynamically based on the `status` field, simplifying conditional checks in views and templates.

### 3.3 LifestyleQuestionnaire

**File:** `profiles/models.py`

| Field | Type | Scale | Description |
|-------|------|-------|-------------|
| `user` | OneToOneField | — | The user who completed this questionnaire |
| `smoking_preference` | IntegerField | 1–5 | 1 = active smoker; 5 = strongly opposed to smoking |
| `sleeping_habit` | IntegerField | 1–5 | 1 = night owl; 5 = very early sleeper |
| `cleanliness_level` | IntegerField | 1–5 | 1 = relaxed; 5 = very meticulous |
| `social_activity` | IntegerField | 1–5 | 1 = introverted; 5 = highly social |
| `budget_min` | IntegerField | SAR | Minimum acceptable monthly budget |
| `budget_max` | IntegerField | SAR | Maximum acceptable monthly budget |

### 3.4 QuestionnaireCriterion

**File:** `profiles/models.py`

Represents a single criterion in the lifestyle questionnaire. Admins can create **any** new criterion (e.g., `programming_skills`) directly from the Django Admin panel without code changes. The `field_name` is a free-text slug — it is no longer constrained to hardcoded choices.

| Field | Type | Description |
|-------|------|-------------|
| `field_name` | CharField(50, unique) | Unique machine-readable slug (e.g., `smoking_preference`, `programming_skills`). Free-text — admin enters any English identifier |
| `label` | CharField(100) | Arabic display label shown to the user in the questionnaire form |
| `weight` | PositiveIntegerField | Weight assigned to this criterion in the SAW algorithm (normalised at computation time) |
| `order` | PositiveIntegerField | Display order in the questionnaire form |

### 3.5 CriterionChoice

**File:** `profiles/models.py`

| Field | Type | Description |
|-------|------|-------------|
| `criterion` | ForeignKey(QuestionnaireCriterion) | The parent criterion |
| `value` | IntegerField | Numeric value stored in the database (1, 2, 3, ...) |
| `label` | CharField(200) | Display text shown in the dropdown menu |
| `is_active` | BooleanField | Deactivating a choice hides it from the form without deleting historical data |
| `order` | PositiveIntegerField | Display order |

**Constraint:** `unique_together = [('criterion', 'value')]` — duplicate numeric values within the same criterion are not permitted.

### 3.6 JoinRequest

**File:** `join_requests/models.py`

| Field | Type | Description |
|-------|------|-------------|
| `seeker` | ForeignKey(CustomUser) | The seeker who submitted the application |
| `listing` | ForeignKey(Listing) | The target listing |
| `status` | CharField | `pending` / `accepted` / `rejected` / `cancelled` |
| `created_at` | DateTimeField | Timestamp of creation (used for daily rate limiting) |

Seekers may submit join requests to both `roommate_needed` and `full_unit` listing types. The `apply_for_listing` view accepts applications for either type, broadening the pool of available housing options.

**Simplified Join Request Flow (4 statuses only):**

The join request lifecycle uses only four statuses: `pending`, `accepted`, `rejected`, and `cancelled`:

1. **Seeker applies** → request created with status `pending`.
2. **Host accepts** → status becomes `accepted`, `accepted_count` increments immediately.
   - MCDM compatibility is checked before acceptance (for `roommate_needed` listings only).
   - If the seeker fails compatibility, the request stays `pending` and the host sees an error.
3. **Host rejects** → status becomes `rejected`.
4. **Auto-cancel on accept** → when a seeker is accepted anywhere, all their other `pending` requests across ALL listings are automatically `cancelled`.
5. **Capacity reached** → when `accepted_count >= capacity`, the listing transitions to `full`, all remaining `pending` requests are `cancelled`, and a group conversation `Thread` is created.

The seeker dashboard is **read-only** — seekers can only view the status of their requests, with no action buttons. There is no seeker confirmation step.

### 3.7 Thread and Message

**File:** `messaging/models.py`

**Thread (Conversation):**

| Field | Type | Description |
|-------|------|-------------|
| `listing` | ForeignKey(Listing) | The associated listing |
| `participants` | ManyToManyField(CustomUser) | Users participating in the conversation |

**Message:**

| Field | Type | Description |
|-------|------|-------------|
| `thread` | ForeignKey(Thread) | The parent conversation thread |
| `sender` | ForeignKey(CustomUser) | The user who sent the message |
| `content` | TextField | Message body (clean messages only; messages with contact info are blocked before creation) |

### 3.8 UserProfile

**File:** `profiles/models.py`

| Field | Type | Description |
|-------|------|-------------|
| `user` | OneToOneField(CustomUser) | The associated user |
| `profile_picture` | ImageField | Optional profile photograph |
| `bio` | TextField(500) | Short biographical description |
| `city` | CharField(20) | City (from `SAUDI_CITY_CHOICES`) |
| `phone_number` | CharField(15) | Mobile number (optional) |

### 3.9 Report

**File:** `core/models.py`

Stores violation reports for admin review. Reports can be auto-generated (e.g., when a user attempts to share contact information) or manually created by admins.

| Field | Type | Description |
|-------|------|-------------|
| `reported_user` | ForeignKey(CustomUser) | The user being reported |
| `report_type` | CharField(30) | Category: `auto_contact_violation` / `inappropriate_content` / `suspicious_listing` / `harassment` / `other` |
| `reason` | TextField | Human-readable description of the violation |
| `blocked_content` | TextField | The original content that was blocked (for auto-reports; defaults to empty) |
| `status` | CharField(10) | Review status: `pending` / `reviewed` / `dismissed` |
| `admin_notes` | TextField | Notes added by an admin during review (optional) |
| `created_at` | DateTimeField | Timestamp of report creation (auto-set) |

**Admin actions:** `mark_reviewed` and `mark_dismissed` for bulk status transitions.

### 3.10 Notification

**File:** `core/models.py`

Simple database-backed notification for user events. Notifications are created automatically on key events and displayed via a bell icon in the navbar. The system updates on page reload only (no real-time WebSocket or polling).

| Field | Type | Description |
|-------|------|-------------|
| `recipient` | ForeignKey(CustomUser) | The user receiving the notification |
| `notification_type` | CharField(20) | Event type: `request_accepted` / `request_rejected` / `listing_rejected` |
| `message` | CharField(255) | Human-readable notification text |
| `is_read` | BooleanField | Whether the user has seen the notification (defaults to `False`) |
| `created_at` | DateTimeField | Timestamp of notification creation (auto-set) |

**Notification types:**

| Type | Trigger | Created In |
|------|---------|------------|
| `request_accepted` | Host accepts a seeker's join request | `join_requests/views.py` — `handle_request()` |
| `request_rejected` | Host rejects a seeker's join request | `join_requests/views.py` — `handle_request()` |
| `listing_rejected` | Admin rejects a listing during review | `listings/admin.py` — `reject_listings()` |

**Context processor:** `core.context_processors.notifications` provides `unread_notifications_count` to all templates, enabling the navbar bell badge to display the unread count without each view passing it explicitly.

### 3.11 QuestionnaireAnswer

**File:** `profiles/models.py`

Stores a single user's answer to a single dynamic questionnaire criterion. This model replaces the hardcoded `LifestyleQuestionnaire` columns for lifestyle criteria. Budget remains on `LifestyleQuestionnaire` (min/max range).

| Field | Type | Description |
|-------|------|-------------|
| `user` | ForeignKey(CustomUser) | The user who submitted the answer |
| `criterion` | ForeignKey(QuestionnaireCriterion) | The criterion being answered |
| `value` | IntegerField | The integer value selected from `CriterionChoice` options |

**Constraint:** `unique_together = ('user', 'criterion')` — each user can have only one answer per criterion.

---

## 4. MCDM-SAW Compatibility Algorithm

### Primary Source Files

`match_engine/services.py` — contains the complete algorithm implementation.

`match_engine/utils.py` — re-exports functions from `services.py` for convenient access by other modules.

### Overview of the SAW Method

**SAW** stands for **Simple Additive Weighting**, a well-established technique within the **MCDM** (Multi-Criteria Decision-Making) family.

The fundamental idea is to compute a compatibility percentage between two users based on multiple lifestyle criteria, where each criterion is assigned a weight reflecting its relative importance. The algorithm normalises individual criterion scores and aggregates them into a single composite score.

### Algorithm Steps

#### Step 1: Load Dynamic Configuration

```python
criteria_config = _load_dynamic_config()
```

The criteria configuration (weights, max_diffs, field_names) is loaded from the database. If the database tables are empty, hardcoded fallback values are used instead. Budget is **not** part of the SAW algorithm — it is calculated separately as an informational score.

#### Step 2: Weight Normalisation

```python
total_weight = sum(c['weight'] for c in criteria_config)  # e.g., 20+15+15+20 = 70
normalized_weight = (weight / total_weight) * 100
```

This step guarantees that the sum of all lifestyle criterion weights equals 100%, regardless of the raw values configured by the administrator. Budget is excluded from this normalisation.

#### Step 3: Per-Criterion Similarity Calculation

For each of the four lifestyle criteria (smoking, sleep, cleanliness, social activity):

```
similarity = 1 - (|difference| / max_diff)
```

**Example:** If User A answered `3` and User B answered `5`, with `max_diff = 4`:

```
similarity = 1 - (|3 - 5| / 4) = 1 - (2 / 4) = 1 - 0.5 = 0.5  (50%)
```

#### Step 4: Budget Compatibility (Informational — Separate from SAW)

Budget compatibility is calculated separately and returned as an informational score. It does **not** affect the `total_match_percentage` or the 50% acceptance threshold. It uses **range overlap** logic:

```python
overlap_min = max(a_min, b_min)
overlap_max = min(a_max, b_max)

if overlap_min <= overlap_max:
    budget_match = 1.0  # Ranges overlap — full compatibility
else:
    gap = ...           # Distance between the two ranges
    budget_match = max(0, 1 - (gap / max_budget))
```

**Example:** User A's budget is (500–1000 SAR) and User B's budget is (900–1500 SAR):

```
overlap_min = max(500, 900) = 900
overlap_max = min(1000, 1500) = 1000
900 <= 1000 → overlap exists → budget_match = 100%
```

The budget score is returned as `budget_match_percentage` in the result dict and displayed in the UI as an informational indicator.

#### Step 5: Weighted Summation (Lifestyle Only)

```
total_score = Sigma (similarity_i * normalized_weight_i)
```

**Example with default weights (lifestyle criteria only):**

| Criterion | Raw Weight | Normalised Weight | Similarity | Contribution |
|-----------|:----------:|:-----------------:|:----------:|:------------:|
| Smoking | 20 | 28.6% | 75% | 21.4 |
| Sleep Schedule | 15 | 21.4% | 100% | 21.4 |
| Cleanliness | 15 | 21.4% | 50% | 10.7 |
| Social Activity | 20 | 28.6% | 75% | 21.4 |
| **Total** | **70** | **100%** | — | **75.0%** |

> Budget compatibility is displayed separately as an informational score (e.g., `budget_match_percentage: 100%`).

### 50% Acceptance Threshold

Any lifestyle compatibility score below 50% is deemed insufficient:

- **Listing visibility:** Listings whose lifestyle compatibility with the seeker falls below 50% are excluded from the seeker's browsing results.
- **Request acceptance:** A join request cannot be accepted if the seeker's lifestyle compatibility with the host — or with any previously accepted member — is below 50%.
- **Budget:** Budget compatibility does not affect the 50% threshold. It is displayed as an informational score only.

### Fallback Values

**File:** `match_engine/services.py`

```python
_FALLBACK_WEIGHTS = {
    'smoking_preference': 20, 'sleeping_habit': 15,
    'cleanliness_level': 15, 'social_activity': 20,
}
_FALLBACK_MAX_DIFF = 4  # (5 - 1) = 4
```

These values are used when the `QuestionnaireCriterion` database tables contain no records. Budget is not included in the fallback weights — it is always calculated separately using range-overlap logic.

### The `_load_dynamic_config()` Function

**File:** `match_engine/services.py`

This function loads criteria configuration (weights, max_diffs, field_names) from the database:

1. Retrieves all `QuestionnaireCriterion` records with `prefetch_related('choices')`.
2. For each criterion, computes `max_diff` from active choices: `max(values) - min(values)`.
3. Returns a list of dicts `[{'field_name': str, 'weight': int, 'max_diff': int}, ...]` (lifestyle criteria only; budget is not included).
4. If no criteria exist in the database (e.g., in test environments), returns hardcoded fallback values.
5. If any exception occurs (e.g., table doesn't exist during initial migration), returns fallbacks.

---

## 5. Dynamic Questionnaire System

### Dynamic Choice Architecture

The questionnaire system is **fully dynamic**, administered entirely through the Django Admin panel. Admins can add entirely new criteria (e.g., `programming_skills`) without any code changes:

```
QuestionnaireCriterion (Criterion — free-text field_name)
    +-- CriterionChoice (Choice) x N
    +-- QuestionnaireAnswer (User answer — one per user per criterion)
```

Answers are stored in the `QuestionnaireAnswer` model (one row per user per criterion). Budget (min/max range) remains on `LifestyleQuestionnaire`. The four original `LifestyleQuestionnaire` columns (`smoking_preference`, `sleeping_habit`, `cleanliness_level`, `social_activity`) are kept in sync via `_sync_legacy_columns()` for backward compatibility.

### Data Flow

```
1. Administrator creates/modifies criteria and choices in the Admin panel
         |
2. QuestionnaireForm.__init__() dynamically creates one field per criterion from the DB
         |
3. User completes the questionnaire (with dynamically loaded options)
         |
4. Criterion responses saved to QuestionnaireAnswer (one row per criterion)
   Budget saved to LifestyleQuestionnaire. Legacy columns synced.
         |
5. calculate_compatibility() reads from QuestionnaireAnswer via _get_user_answers()
   (with legacy LifestyleQuestionnaire fallback for old data)
         |
6. Result: a compatibility percentage based on dynamically configured settings
```

### QuestionnaireForm — Fully Dynamic (Plain forms.Form)

**File:** `profiles/forms.py`

The form is a **plain `forms.Form`** (not a ModelForm) because the criteria are fully dynamic:

```python
class QuestionnaireForm(forms.Form):
    # Budget fields are always present (not criterion-based)
    budget_min = forms.IntegerField(label='...', initial=0)
    budget_max = forms.IntegerField(label='...', initial=1000)

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.criteria = list(
            QuestionnaireCriterion.objects.prefetch_related('choices').order_by('order')
        )
        # Load existing answers for pre-populating the form
        existing_answers = {}
        if user:
            existing_answers = dict(
                QuestionnaireAnswer.objects.filter(user=user).values_list(
                    'criterion__field_name', 'value'
                )
            )
        # Dynamically create a TypedChoiceField for each criterion
        ordered_fields = {}
        for criterion in self.criteria:
            field_key = f'criterion_{criterion.field_name}'
            active_choices = criterion.choices.filter(is_active=True).order_by('order', 'value')
            choices_list = [('', '---------')]
            choices_list += [(c.value, c.label) for c in active_choices]
            ordered_fields[field_key] = forms.TypedChoiceField(
                label=criterion.label,
                choices=choices_list,
                coerce=int,
                required=True,
                initial=existing_answers.get(criterion.field_name, ''),
            )
        # Reorder fields: criterion fields first, then budget
        ordered_fields['budget_min'] = self.fields['budget_min']
        ordered_fields['budget_max'] = self.fields['budget_max']
        self.fields = ordered_fields
```

### Saving Answers in the View

**File:** `profiles/views.py` — `questionnaire_view()`

On form submission, answers are saved in three steps:

1. **Budget** → saved to `LifestyleQuestionnaire` (get_or_create).
2. **Criterion answers** → saved to `QuestionnaireAnswer` (update_or_create per criterion).
3. **Legacy sync** → `_sync_legacy_columns()` copies values from the form to the four original `LifestyleQuestionnaire` columns if the criterion's `field_name` matches a known legacy column.

```python
# Save dynamic criterion answers
for criterion in form.criteria:
    field_key = f'criterion_{criterion.field_name}'
    value = form.cleaned_data[field_key]
    QuestionnaireAnswer.objects.update_or_create(
        user=request.user,
        criterion=criterion,
        defaults={'value': value},
    )
```

### SAW Engine Reads from QuestionnaireAnswer

**File:** `match_engine/services.py` — `_get_user_answers(user)`

The compatibility engine reads answers from the `QuestionnaireAnswer` model first. If no answers exist (e.g., for users who completed the questionnaire before the migration), it falls back to reading the four legacy `LifestyleQuestionnaire` columns:

```python
def _get_user_answers(user):
    # Primary: read from QuestionnaireAnswer
    answers = dict(
        QuestionnaireAnswer.objects.filter(user=user).values_list(
            'criterion__field_name', 'value'
        )
    )
    if answers:
        return answers
    # Fallback: read legacy LifestyleQuestionnaire columns
    q = user.questionnaire
    return {fn: getattr(q, fn, 3) for fn in _LEGACY_FIELDS}
```

### Admin Panel Configuration

**File:** `profiles/admin.py`

```python
@admin.register(QuestionnaireCriterion)
class QuestionnaireCriterionAdmin(admin.ModelAdmin):
    list_display = ('label', 'field_name', 'weight', 'order', 'choices_count')
    list_editable = ('weight', 'order')
    ordering = ('order',)
    inlines = [CriterionChoiceInline]
```

Through the Admin panel, the administrator can:

- Create entirely new criteria with any `field_name` slug (e.g., `programming_skills`)
- Edit criterion weights directly from the list view
- Add, modify, or deactivate individual choices (via inline editing)
- Reorder the display sequence of criteria
- View user answers via the `QuestionnaireAnswerAdmin` (read-only)

---

## 6. Gatekeeper Middleware

### File

`core/middleware.py`

### Purpose

The Gatekeeper middleware prevents seekers (`seeker`) and resident hosts (`resident_host`) from accessing any part of the platform until they have completed the lifestyle questionnaire. This ensures that the compatibility engine has the necessary data to produce meaningful match scores.

### Decision Logic

```
User requests a page
    |
Is the user authenticated?
    +-- No  --> Request passes through (no intervention)
    +-- Yes -->
         Is is_gatekeeper_required == True? (seeker or resident_host)
              +-- No  --> Request passes through (property_owner is exempt)
              +-- Yes -->
                   Is is_questionnaire_completed == True?
                        +-- Yes --> Request passes through
                        +-- No  -->
                             Is the requested path on the allowlist?
                                  +-- Yes --> Request passes through
                                  +-- No  --> Redirect to /profiles/questionnaire/
```

### Allowed Paths (Exemptions)

| Path | Reason |
|------|--------|
| `/profiles/questionnaire/` | The questionnaire page itself |
| `/accounts/logout/` | Logout functionality |
| `/profiles/*` | Profile-related pages |
| `/static/*` | Static assets |
| `/media/*` | User-uploaded files |
| `/admin/*` | Django Admin panel |

---

## 7. Listing Lifecycle

### State Diagram

```
Listing Created
    |
[pending_review]        <-- Default initial state (awaiting admin approval)
    | (Admin approves)                | (Admin rejects)
[pending_payment]                     [rejected]
    | (mock payment submitted via POST)
[active]                <-- The only state visible to seekers
    | (accepted_count >= capacity)
[full]                  <-- Capacity reached; group thread created
    |
[closed]                <-- Closed by admin or listing owner
```

### State Descriptions

| State | Visible to Seekers | Accepts Requests | Notes |
|-------|:---:|:---:|---------|
| `pending_review` | No | No | Default initial state — awaiting administrator approval |
| `pending_payment` | No | No | Admin approved; awaiting payment from the listing owner |
| `active` | Yes | Yes | The only state in which the listing appears in search results |
| `full` | No | No | Capacity reached; a group conversation is automatically created |
| `closed` | No | No | Closed by the administrator or the listing owner |
| `rejected` | No | No | Rejected by the administrator during review |

### Mock Payment Flow

**File:** `listings/views.py` — `payment_view`

- **GET**: Renders a payment confirmation page.
- **POST**: Transitions the listing status from `pending_payment` to `active`.
- **Access Control**: Only the listing owner may trigger the payment; `get_object_or_404` enforces this constraint.

### Administrative Actions

**File:** `listings/admin.py`

```python
@admin.action(description='Approve selected listings')
def approve_listings(self, request, queryset):
    updated = queryset.filter(status='pending_review').update(status='pending_payment')

@admin.action(description='Reject selected listings')
def reject_listings(self, request, queryset):
    # Creates a Notification for each rejected listing's owner
    updated = queryset.filter(status='pending_review').update(status='rejected')

@admin.action(description='Close selected listings')
def close_listings(self, request, queryset):
    updated = queryset.filter(status__in=['active', 'full']).update(status='closed')
```

> **Important:** Approve and reject actions operate exclusively on listings with status `pending_review`. The reject action also creates a `listing_rejected` notification for the listing owner. The close action operates only on `active` or `full` listings.

### Capacity Fulfilment

**File:** `join_requests/views.py` — `handle_request`

When the final required applicant is accepted (`accepted_count >= capacity`):

1. The listing status transitions to `full`.
2. All remaining `pending` requests for the listing are automatically cancelled.
3. A group conversation (`Thread`) is created automatically.
4. Participants include the listing owner and all accepted seekers.

Additionally, when any seeker is accepted on any listing:
- All their other `pending` requests across ALL listings are automatically cancelled.
- The `accepted_count` is incremented immediately upon acceptance (not on a separate confirmation step).

### Delete Listing

**File:** `listings/views.py` — `delete_listing_view`

Listing owners can delete their own listings, subject to a strict safety rule:

- **POST-only**: The view is decorated with `@require_POST`; GET requests return 405.
- **Owner-only**: Uses `get_object_or_404(Listing, pk=pk, owner=request.user)`.
- **No requests allowed**: Deletion is **blocked** if the listing has any join requests (regardless of status). This prevents data loss for seekers who have pending, accepted, or rejected requests.

```python
@login_required
@require_POST
def delete_listing_view(request, pk):
    listing = get_object_or_404(Listing, pk=pk, owner=request.user)
    if listing.requests.exists():
        messages.error(request, '...')  # Blocked — has join requests
        return redirect('listings:my_listings')
    listing.delete()
    messages.success(request, '...')
    return redirect('listings:my_listings')
```

The delete button is conditionally displayed in the listing card template (`_listing_card.html`) only when `listing.has_requests` is `False`. The `has_requests` annotation is added in `my_listings_view` via `Exists()` subquery.

---

## 8. Contact Guard (Message Blocking)

### File

`messaging/utils.py` — detection utility
`messaging/views.py` — enforcement logic

### Purpose

The Contact Guard prevents users from exchanging personal contact information (phone numbers, email addresses, URLs) through the in-platform messaging system. Unlike a simple masking approach, the Contact Guard **blocks the entire message** — it is never sent or stored. The user receives a warning, and an auto-report is created for admin review.

### Detected Patterns (Regular Expressions)

| Pattern | Detects | Replacement Text |
|---------|---------|-----------------|
| `PHONE_PATTERN` | Saudi mobile numbers (05xxxxxxxx, +966xxxxxxxx) and general phone numbers (7–15 digits) | `[blocked number]` |
| `EMAIL_PATTERN` | Email addresses | `[blocked email]` |
| `URL_PATTERN` | URLs beginning with http, https, or www | `[blocked link]` |

### Detection Logic

```python
def apply_contact_guard(text):
    # 1. Emails first (to prevent partial matches by the phone pattern)
    text = EMAIL_PATTERN.sub(EMAIL_REPLACEMENT, text)
    # 2. URLs
    text = URL_PATTERN.sub(URL_REPLACEMENT, text)
    # 3. Phone numbers last
    text = PHONE_PATTERN.sub(PHONE_REPLACEMENT, text)
    return text
```

> **Technical Note:** Emails are filtered before phone numbers because email addresses contain numeric characters that would otherwise be captured by the phone number pattern.

### Enforcement in the Messaging View

**File:** `messaging/views.py`

The Contact Guard is enforced **at write time**. If contact info is detected, the message is **blocked entirely** (not sent):

```python
if request.method == 'POST':
    content = request.POST.get('content', '').strip()
    if content:
        filtered_content = apply_contact_guard(content)
        
        # If filtered differs from original, contact info was detected
        if filtered_content != content:
            # 1. BLOCK the message — do NOT create it
            # 2. Show a warning to the user
            messages.warning(request, 'تم حظر رسالتك لاحتوائها على معلومات تواصل شخصية ...')
            # 3. Auto-create a Report for admin review
            Report.objects.create(
                reported_user=request.user,
                report_type='auto_contact_violation',
                reason='محاولة مشاركة بيانات تواصل شخصية في المحادثة.',
                blocked_content=content,
            )
            return redirect(...)
        
        # No contact info detected — send normally
        Message.objects.create(thread=thread, sender=request.user, content=content)
```

---

## 9. Security and Business Rules

### 9.1 Gender Segregation

**Rule:** A user is never shown listings associated with the opposite gender.

**Implementation in `listing_list_view`:**

```python
listings = Listing.objects.filter(
    status='active',
    gender_restriction=request.user.gender,
)
```

This filter is applied to every QuerySet that returns listings visible to seekers.

### 9.2 Daily Request Limit

**Rule:** A seeker may submit no more than 5 join requests per calendar day.

**Implementation:**

```python
today = timezone.localdate()  # Uses localdate() rather than now().date() to avoid timezone issues
today_count = JoinRequest.objects.filter(
    seeker=request.user,
    created_at__date=today,
).count()

if today_count >= DAILY_REQUEST_LIMIT:
    # Request is denied
```

> **Technical Note:** `timezone.localdate()` is used instead of `timezone.now().date()` to ensure that the date reflects the local timezone configured in `settings.TIME_ZONE`.

### 9.3 Group Compatibility Verification

**Rule:** When accepting a seeker into a listing, MCDM compatibility checks are performed as follows:

**For `roommate_needed` listings:**
1. The seeker's compatibility with the host (listing owner) must be at least 50%.
2. The seeker's compatibility with every previously accepted member must be at least 50%.

**For `full_unit` listings:**
1. The first accepted seeker bypasses MCDM checks entirely (no host questionnaire exists).
2. Subsequent seekers must have at least 50% compatibility with every previously accepted seeker (inter-seeker MCDM checks).

**Implementation:** `join_requests/views.py` — `handle_request()` (action='accept')

```python
# 1. Compatibility with the host
host_match = calculate_compatibility(seeker_q, host_q)
if host_match['total_match_percentage'] < 50:
    return  # Rejection

# 2. Pairwise compatibility with every accepted member
accepted_requests = listing.requests.filter(status='accepted')
for existing_req in accepted_requests:
    match_data = calculate_compatibility(seeker_q, existing_q)
    if match_data['total_match_percentage'] < 50:
        return  # Rejection
```

### 9.4 POST-Only Request Handling

**Rule:** The `handle_request` function is decorated with `@require_POST`, ensuring that join requests can only be accepted or rejected through HTTP POST requests. GET requests to this endpoint are rejected.

```python
@login_required
@require_POST
def handle_request(request, request_id, action):
    ...
```

### 9.5 Single Active Listing per Resident Host

**Rule:** A `resident_host` can only have ONE non-terminal listing at a time. Terminal statuses are `closed` and `rejected`. If a resident_host attempts to create a second listing while they have an existing non-terminal listing, they are redirected to the "My Listings" page with a warning.

**Rationale:** A resident_host logically has one room to share. This constraint does NOT apply to `property_owner` users, who can have multiple listings.

**Implementation in `listings/views.py` — `create_listing_view`:**

```python
if request.user.role == 'resident_host':
    terminal_statuses = ('closed', 'rejected')
    has_active_listing = Listing.objects.filter(
        owner=request.user
    ).exclude(
        status__in=terminal_statuses
    ).exists()
    if has_active_listing:
        messages.warning(request, '...')
        return redirect('listings:my_listings')
```

### 9.6 Auto-Cancel on Accept

**Rule:** When a seeker is accepted on any listing, ALL their other `pending` requests across ALL listings are automatically cancelled. This prevents a seeker from being accepted into multiple listings simultaneously.

**Implementation in `join_requests/views.py` — `handle_request()` (action='accept'):**

```python
# Auto-cancel all other pending requests from this seeker
JoinRequest.objects.filter(
    seeker=join_request.seeker,
    status='pending',
).exclude(pk=join_request.pk).update(status='cancelled')
```

### 9.7 Notification Events

**Rule:** Users are notified of key events via a simple database-backed notification system. Notifications are displayed via a bell icon in the navbar; the count updates on page reload (no real-time push).

**Notification triggers:**

| Event | Notification Type | Recipient | Created In |
|-------|------------------|-----------|------------|
| Host accepts a join request | `request_accepted` | The seeker | `join_requests/views.py` |
| Host rejects a join request | `request_rejected` | The seeker | `join_requests/views.py` |
| Admin rejects a listing | `listing_rejected` | The listing owner | `listings/admin.py` |

**Implementation:**

- **Context processor** (`core/context_processors.py`): Provides `unread_notifications_count` to all templates via a DB query on every request (for authenticated users).
- **Notifications view** (`core/views.py` — `notifications_view`): Lists all notifications for the current user and marks all unread ones as read on page load.
- **Navbar bell icon** (`templates/base.html`): Displays the unread count as a Bootstrap badge. Links to the notifications page.

---

## 10. Admin Panel

The Django Admin panel is configured for comprehensive platform management:

### Accounts Admin (`accounts/admin.py`)

- **CustomUserAdmin**: Extends `UserAdmin` with role, gender, and questionnaire fields.
- **Bulk actions**: `suspend_users` (sets `is_active=False`) and `activate_users` (sets `is_active=True`) for account management.

### Core Admin (`core/admin.py`)

- **ReportAdmin**: Manages user violation reports.
  - `list_display`: reported user, report type, status, creation date.
  - `list_filter`: report type, status.
  - **Bulk actions**: `mark_reviewed` and `mark_dismissed` for status transitions.
- **NotificationAdmin**: Read-only monitoring of user notifications.
  - `list_display`: recipient, notification type, message preview, is_read, creation date.
  - `list_filter`: notification type, is_read, creation date.
  - All fields are read-only (notifications are system-generated).

### Listings Admin (`listings/admin.py`)

- **ListingAdmin**: Manages housing listings.
  - **Bulk actions**: `approve_listings` (pending_review → pending_payment), `reject_listings` (pending_review → rejected, creates a `listing_rejected` notification for the owner), `close_listings` (active/full → closed).

### Join Requests Admin (`join_requests/admin.py`)

- **JoinRequestAdmin**: Read-only view of join requests with status, seeker, listing, and date filters.

### Profiles Admin (`profiles/admin.py`)

- **QuestionnaireCriterionAdmin**: Manages dynamic questionnaire criteria with inline `CriterionChoice` editing.
  - `list_editable`: weight and order can be edited directly from the list view.
  - Admins can create entirely new criteria with any `field_name` slug.
- **QuestionnaireAnswerAdmin**: Read-only view of user answers to dynamic criteria.
  - `list_display`: user, criterion, value.
  - `list_filter`: criterion.
- **LifestyleQuestionnaireAdmin**: Manages budget range and legacy lifestyle columns.
- **UserProfileAdmin**: Manages user profile data (picture, bio, city, phone number).

---

## 11. Project File Structure

```
sakan/
+-- sakanmatch_project/         # Core Django project configuration
|   +-- settings.py
|   +-- urls.py
|   +-- wsgi.py
|
+-- accounts/                   # User authentication app
|   +-- models.py              # CustomUser (role, gender, is_questionnaire_completed)
|   +-- views.py               # register, login, logout
|   +-- forms.py               # CustomUserCreationForm
|   +-- admin.py               # CustomUserAdmin (suspend/activate actions)
|   +-- tests.py               # 5 tests
|
+-- core/                       # Core application
|   +-- models.py              # Report model (violation tracking), Notification model
|   +-- views.py               # landing_page_view, notifications_view
|   +-- middleware.py           # GatekeeperMiddleware
|   +-- context_processors.py  # notifications() — unread count for navbar badge
|   +-- admin.py               # ReportAdmin, NotificationAdmin
|   +-- management/commands/
|   |   +-- seed_data.py       # Database seeding command
|   +-- templates/core/
|   |   +-- landing.html       # Landing page template
|   |   +-- notifications.html # Notifications list template
|   +-- static/core/css/
|   |   +-- style.css          # Custom stylesheets
|   +-- migrations/
|   |   +-- 0002_notification_model.py  # Notification schema migration
|   +-- tests.py               # 13 tests (7 Report + 6 Notification)
|
+-- profiles/                   # User profiles and questionnaire
|   +-- models.py              # UserProfile, LifestyleQuestionnaire,
|   |                          # QuestionnaireCriterion, CriterionChoice, QuestionnaireAnswer
|   +-- views.py               # view_profile, edit_profile, questionnaire_view
|   +-- forms.py               # QuestionnaireForm (plain forms.Form, dynamic fields from DB)
|   +-- admin.py               # QuestionnaireCriterionAdmin, QuestionnaireAnswerAdmin,
|   |                          # LifestyleQuestionnaireAdmin, UserProfileAdmin
|   +-- migrations/
|   |   +-- 0004_dynamic_questionnaire_criteria.py  # Schema migration
|   |   +-- 0005_populate_initial_criteria.py       # Data migration
|   |   +-- 0006_dynamic_questionnaire_answers.py   # QuestionnaireAnswer schema migration
|   |   +-- 0007_migrate_legacy_answers.py          # Data migration (legacy → QuestionnaireAnswer)
|   +-- tests.py               # 5 tests
|
+-- listings/                   # Listing management app
|   +-- models.py              # Listing (status lifecycle, auto-gender, auto-full, image field)
|   +-- views.py               # listing_list_view, listing_detail, payment_view,
|   |                          # my_listings, create (single-listing enforcement), delete_listing_view
|   +-- forms.py               # ListingForm, ListingFilterForm
|   +-- admin.py               # ListingAdmin (approve/reject/close actions, notification on reject)
|   +-- templates/listings/
|   |   +-- my_listings.html   # Bootstrap nav tabs grouped by status
|   |   +-- _listing_card.html # Reusable listing card partial (with conditional delete button)
|   +-- tests.py               # 26 tests (22 original + 4 DeleteListingTests)
|
+-- join_requests/              # Join request handling app
|   +-- models.py              # JoinRequest (4 statuses: pending/accepted/rejected/cancelled)
|   +-- views.py               # apply_for_listing, seeker/host dashboard,
|   |                          # handle_request (simplified flow, notifications on accept/reject)
|   +-- templates/join_requests/
|   |   +-- seeker_dashboard.html  # Read-only status view
|   |   +-- host_dashboard.html    # Accept/reject with status badges
|   +-- tests.py               # 18 tests
|
+-- match_engine/               # Compatibility engine app
|   +-- services.py            # calculate_compatibility(), _load_dynamic_config(),
|   |                          # _get_user_answers() (reads QuestionnaireAnswer with legacy fallback)
|   +-- utils.py               # Re-exports from services.py
|
+-- messaging/                  # Group messaging app
|   +-- models.py              # Thread, Message
|   +-- views.py               # thread_list, thread_detail (Contact Guard enforcement)
|   +-- utils.py               # apply_contact_guard() — detection utility
|   +-- tests.py               # 12 tests
|
+-- templates/
|   +-- base.html              # Base template (role-aware navigation, active tab highlighting,
|   |                          # notification bell icon with unread badge)
|
+-- docs/
|   +-- USER_GUIDE.md          # End-user guide and manual testing instructions
|   +-- TESTING_GUIDE.md       # Automated test suite documentation
|   +-- TECHNICAL_DOCS.md      # Technical documentation (this file)
|
+-- README.md                   # Project overview
+-- manage.py
+-- db.sqlite3                  # SQLite database file
```

**Test Distribution Summary:** The project contains **79 automated tests** distributed across all application modules (accounts: 5, core: 13, join_requests: 18, listings: 26, messaging: 12, profiles: 5, match_engine: covered within listings tests).

---

## Technical References

| Concept | Description |
|---------|-------------|
| MCDM (Multi-Criteria Decision Making) | A family of methods for evaluating alternatives against multiple, potentially conflicting criteria |
| SAW (Simple Additive Weighting) | An MCDM technique that computes a weighted sum of normalised criterion scores |
| Django Middleware | A framework hook that processes requests and responses globally before they reach views |
| Django Admin Actions | Custom bulk operations available in the Django administration interface |
| Regex (Regular Expressions) | Pattern-matching syntax used in the Contact Masking Filter for detecting contact information |
| RTL (Right-to-Left) | Text directionality standard for Arabic script |
| MPA (Multi-Page Application) | A web application architecture where each user interaction loads a new page from the server |
