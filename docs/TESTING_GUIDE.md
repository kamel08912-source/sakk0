# SakanMatch — Automated Test Suite Guide

> This document describes the automated test suite (79 tests) for the SakanMatch platform. It covers every test case, explains what each test verifies, and provides instructions for running the suite.

---

## Running the Tests

### Run All Tests

```bash
python manage.py test --verbosity=2
```

### Run Tests for a Specific Application

```bash
python manage.py test accounts --verbosity=2
python manage.py test profiles --verbosity=2
python manage.py test listings --verbosity=2
python manage.py test join_requests --verbosity=2
python manage.py test messaging --verbosity=2
```

### Run a Specific Test Class

```bash
python manage.py test listings.tests.MatchEngineTests --verbosity=2
python manage.py test join_requests.tests.DailyRequestLimitTests --verbosity=2
```

### Run a Single Test Method

```bash
python manage.py test listings.tests.MatchEngineTests.test_perfect_match --verbosity=2
```

---

## Test Summary by Application

| Application | Test Count | Description |
|-------------|:---:|-------------|
| accounts | 5 | User model + registration and login views |
| core | 13 | Report model + Notification model + views |
| profiles | 5 | Gatekeeper middleware + questionnaire form |
| listings | 26 | Model + MCDM + views + payment + admin actions + delete |
| join_requests | 18 | Join requests + compatibility + daily limit + full-unit tests |
| messaging | 12 | Messaging + Contact Guard |
| **Total** | **79** | |

---

## 1. Account Tests (accounts) — 5 Tests

**File:** `accounts/tests.py`

### CustomUserModelTests — User Model Tests

| # | Test | What It Verifies |
|---|------|-----------------|
| 1 | `test_create_user` | Creates a standard user with all required fields (username, email, role, gender). Asserts that `is_questionnaire_completed=False`, `is_staff=False`, and `is_superuser=False` by default. |
| 2 | `test_create_superuser` | Creates a superuser account and asserts that both `is_staff=True` and `is_superuser=True` are set. |

### AuthenticationViewsTests — Authentication View Tests

| # | Test | What It Verifies |
|---|------|-----------------|
| 3 | `test_landing_page_status_code` | The landing page returns HTTP 200. |
| 4 | `test_login_view` | GET on the login page returns 200. A valid POST redirects the seeker to the questionnaire page (because the questionnaire has not yet been completed). |
| 5 | `test_register_view` | GET on the registration page returns 200. A POST missing the password confirmation field returns 200 (invalid form, page re-rendered). |

---

## 2. Profile Tests (profiles) — 5 Tests

**File:** `profiles/tests.py`

### GatekeeperMiddlewareTests — Gatekeeper Middleware Tests

| # | Test | What It Verifies |
|---|------|-----------------|
| 1 | `test_seeker_redirected_to_questionnaire` | A seeker who has not completed the questionnaire is redirected to the questionnaire page when attempting to browse listings. |
| 2 | `test_seeker_can_access_questionnaire_and_logout` | A seeker can access the questionnaire page (200) and log out successfully (redirect to the landing page). |
| 3 | `test_property_owner_redirected_to_my_listings` | A property owner is redirected to the "My Listings" page when attempting to browse the listing catalogue (property owners do not search for housing). |
| 4 | `test_completed_questionnaire_user_redirected_to_my_listings` | A resident host who has already completed the questionnaire is redirected to "My Listings" when attempting to browse the catalogue (resident hosts do not search for housing). |

### QuestionnaireFormTests — Questionnaire Form Tests

| # | Test | What It Verifies |
|---|------|-----------------|
| 5 | `test_form_submission_success` | Submitting the questionnaire with valid values (POST) redirects the user to the profile page. Asserts that `is_questionnaire_completed=True` and that submitted values are persisted correctly (e.g., `budget_max=1500`). |

---

## 3. Listing Tests (listings) — 26 Tests

**File:** `listings/tests.py`

### ListingModelTests — Listing Model Tests (5 Tests)

| # | Test | What It Verifies |
|---|------|-----------------|
| 1 | `test_listing_auto_gender` | A listing saved without an explicit `gender_restriction` automatically inherits the gender of the listing owner. |
| 2 | `test_listing_auto_full_when_active` | An `active` listing whose `accepted_count` equals its capacity automatically transitions to the `full` status. |
| 3 | `test_listing_not_auto_full_when_not_active` | A listing in the `pending_payment` status does not transition to `full` even if the capacity is met; the listing must be `active` first. |
| 4 | `test_is_active_property` | The `is_active` property returns `True` only when the listing status is `active`, and `False` for every other status. |
| 5 | `test_default_status_is_pending_payment` | The default status of a newly created listing is `pending_payment`. |

### MatchEngineTests — MCDM-SAW Compatibility Engine Tests (3 Tests)

| # | Test | What It Verifies |
|---|------|-----------------|
| 6 | `test_perfect_match` | Two users with identical questionnaire answers (1,1,1,1 + budget range 500-1000) produce a compatibility score of exactly 100%. |
| 7 | `test_partial_match` | Two users with maximally opposing answers (1 vs. 5 on every criterion + non-overlapping budget ranges) produce a compatibility score below 20%. |
| 8 | `test_budget_overlap` | Overlapping budget ranges (500-1000 and 900-1500) yield a 100% score on the budget criterion. |

### ListingViewsIntegrationTests — Integration Test (1 Test)

| # | Test | What It Verifies |
|---|------|-----------------|
| 9 | `test_gender_separation_and_mcdm_filter` | A female seeker is shown only one listing (the female listing) out of two (one male, one female). The male listing is hidden entirely. The displayed listing includes a 100% compatibility score. This test validates two rules simultaneously: **gender segregation** and the **MCDM 50% threshold**. |

### PaymentFlowTests — Simulated Payment Flow Tests (4 Tests)

| # | Test | What It Verifies |
|---|------|-----------------|
| 10 | `test_payment_page_get` | GET on the payment page renders the `listings/payment.html` template successfully (200). |
| 11 | `test_payment_post_changes_status` | POST on the payment page transitions the listing status from `pending_payment` to `pending_review` and redirects to "My Listings". |
| 12 | `test_payment_already_paid` | Accessing the payment page for a listing already in `pending_review` status redirects to "My Listings" (payment has already been processed). |
| 13 | `test_other_user_cannot_pay` | A user who is not the listing owner receives a 404 response when attempting to access another user's payment page. |

### MyListingsViewTests — My Listings Page Tests (2 Tests)

| # | Test | What It Verifies |
|---|------|-----------------|
| 14 | `test_host_sees_all_own_listings` | A host can see all of their own listings regardless of status (e.g., both `pending_payment` and `active`), totalling 2 listings. |
| 15 | `test_seeker_redirected_from_my_listings` | A seeker is redirected away from the "My Listings" page to the listing catalogue (seekers do not own listings). |

### AdminApprovalTests — Admin Action Tests (2 Tests)

| # | Test | What It Verifies |
|---|------|-----------------|
| 16 | `test_approve_pending_review_listings` | The admin approval action activates only listings in `pending_review` status, transitioning them to `active`. Listings already in `active` status remain unaffected. |
| 17 | `test_reject_pending_review_listings` | The admin rejection action closes only listings in `pending_review` status, transitioning them to `closed`. Listings already in `active` status remain unaffected. |

---

## 4. Join Request Tests (join_requests) — 18 Tests

**File:** `join_requests/tests.py`

### JoinRequestTests — Core Join Request Tests (8 Tests)

| # | Test | What It Verifies |
|---|------|-----------------|
| 1 | `test_apply_for_listing` | GET on the application page displays the confirmation page (200). POST creates a new JoinRequest record and redirects to the listing detail page. |
| 2 | `test_apply_own_listing_fails` | The listing owner cannot submit a join request to their own listing (no JoinRequest record is created). |
| 3 | `test_apply_full_listing_fails` | A join request cannot be submitted to a listing that has already reached full capacity (status `full`). |
| 4 | `test_owner_accepts_request` | The host accepts a request via POST. The request status transitions to `accepted` and `accepted_count` increments by 1. |
| 5 | `test_owner_rejects_request` | The host rejects a request via POST. The request status transitions to `rejected`. |
| 6 | `test_handle_request_get_not_allowed` | GET on the `handle_request` endpoint returns 405 (Method Not Allowed). The view is decorated with `@require_POST`. |
| 7 | `test_group_compatibility_rejection` | A second seeker whose lifestyle answers are maximally opposed to those of the existing accepted members cannot be accepted because the pairwise compatibility score falls below 50%. The request remains in `pending` status. |
| 8 | `test_listing_auto_closes_and_creates_thread` | When the listing reaches full capacity: (1) the listing status transitions to `full`, (2) `accepted_count` increments correctly, (3) all remaining pending requests are automatically rejected, (4) a group Thread is created containing the host and all accepted seekers. |

### DailyRequestLimitTests — Daily Application Limit Tests (1 Test)

| # | Test | What It Verifies |
|---|------|-----------------|
| 9 | `test_daily_limit_enforced` | A seeker successfully submits 5 join requests (the maximum allowed per day). The 6th request is rejected and no record is created in the database. Asserts that the total request count remains at 5. |

### HostCompatibilityCheckTests — Host Compatibility Check Tests (1 Test)

| # | Test | What It Verifies |
|---|------|-----------------|
| 10 | `test_host_compatibility_rejection` | A seeker whose questionnaire answers are maximally opposed to those of the host, combined with a vastly different budget range, cannot be accepted. The acceptance attempt fails and the request remains in `pending` status (compatibility score falls below 50%). |

> **Note:** Tests 7 and 10 verify two distinct aspects of compatibility. Test 7 evaluates group compatibility (between the applicant and all currently accepted members), while Test 10 evaluates pairwise compatibility between the applicant and the host.

### FullUnitJoinRequestTests — Full-Unit Listing Join Request Tests (3 Tests)

| # | Test | What It Verifies |
|---|------|-----------------|
| 14 | `test_seeker_can_apply_to_full_unit` | Seekers can submit join requests to `full_unit` listings. GET returns the confirmation page (200). POST creates a JoinRequest record and redirects to the listing detail page. |
| 15 | `test_full_unit_accept_skips_mcdm` | Accepting a join request on a `full_unit` listing skips MCDM compatibility checks entirely. Because the property owner has no questionnaire, no compatibility score is computed. The request status transitions to `accepted`. |
| 16 | `test_full_unit_capacity_creates_thread` | When a `full_unit` listing reaches its capacity through accepted requests: (1) the listing status transitions to `full`, (2) `accepted_count` increments correctly, (3) all remaining pending requests are automatically rejected, (4) a group Thread is created containing the property owner and all accepted seekers. |

---

## 5. Messaging Tests (messaging) — 12 Tests

**File:** `messaging/tests.py`

### MessagingTests — Conversation Tests (3 Tests)

| # | Test | What It Verifies |
|---|------|-----------------|
| 1 | `test_thread_list_view` | A participant can view their conversation list (200 + correct template + listing title present in the response content). |
| 2 | `test_unauthorized_user_cannot_view_thread` | A user who is not a participant in the conversation is redirected to the conversation list (access denied). |
| 3 | `test_participant_can_view_and_send_messages` | A participant can perform GET to view the conversation (200) and POST to send a message (redirect). The message is persisted in the database. |

### ContactGuardTests — Contact Guard Tests (9 Tests)

#### Direct Unit Tests of `apply_contact_guard`:

| # | Test | What It Verifies |
|---|------|-----------------|
| 4 | `test_saudi_phone_masked` | The phone number `0551234567` is detected and replaced with `[رقم محجوب]`. |
| 5 | `test_saudi_phone_with_code_masked` | The phone number `+966551234567` (with country code) is detected and masked. |
| 6 | `test_email_masked` | The email address `user@example.com` is detected and replaced with `[بريد محجوب]`. |
| 7 | `test_url_masked` | The URL `https://example.com/page` is detected and replaced with `[رابط محجوب]`. |
| 8 | `test_www_url_masked` | The URL `www.google.com` is detected and masked. |
| 9 | `test_normal_text_unchanged` | Ordinary text without contact information is returned unchanged. |
| 10 | `test_empty_text` | An empty string is returned as-is. A `None` value is returned as `None`. |

#### Integration Tests (Contact Guard + Message Submission):

| # | Test | What It Verifies |
|---|------|-----------------|
| 11 | `test_contact_guard_blocks_message_and_creates_report` | A message submitted through the view (POST) containing the phone number `0551234567` is BLOCKED entirely (not sent). No Message is created. An auto-report is generated for admin review with the blocked content stored. |
| 12 | `test_clean_message_sent_normally` | A message without contact information is sent normally. The Message is created in the database unchanged and no Report is generated. |

> **Note:** The ContactGuardTests class contains 9 tests (7 unit tests + 2 integration tests), and MessagingTests contains 3 tests. The combined total is 12.

---

## Test Environment

### Database

All tests use an **in-memory SQLite database**. Django creates this database before each test run and destroys it afterward:

```
Creating test database for alias 'default' ('file:memorydb_default?mode=memory&cache=shared')
...
Destroying test database for alias 'default' ('file:memorydb_default?mode=memory&cache=shared')
```

### Migrations

All migrations are applied automatically to the test database, including:

- `profiles/0004_dynamic_questionnaire_criteria.py` — creates the dynamic criteria table
- `profiles/0005_populate_initial_criteria.py` — populates the initial criteria data (4 criteria x 5 options each)

### SAW Algorithm Behaviour in the Test Environment

The MCDM-SAW algorithm includes an intelligent fallback mechanism: if the dynamic criteria tables are empty (e.g., in a test environment where data migrations have not been applied), the algorithm uses hardcoded fallback weights for lifestyle criteria only:

```python
_FALLBACK_WEIGHTS = {
    'smoking_preference': 20, 'sleeping_habit': 15,
    'cleanliness_level': 15, 'social_activity': 20,
}
_FALLBACK_MAX_DIFF = 4
```

Budget compatibility is calculated separately using range-overlap logic and is not part of the SAW score or the 50% acceptance threshold.

However, because data migration `0005` is applied to the test database, the criteria values are read from the database in practice.

---

## Verifying Test Results

### All Tests Passing

```
----------------------------------------------------------------------
Ran 79 tests in XXXs

OK
```

### When a Test Fails

Django displays a detailed failure message, for example:

```
FAIL: test_perfect_match (listings.tests.MatchEngineTests)
----------------------------------------------------------------------
Traceback (most recent call last):
  ...
AssertionError: 95 != 100
```

This indicates that the SAW algorithm produced 95% instead of the expected 100%, which suggests a change in the criterion weights or in the scoring logic.

---

## Test Coverage Matrix

| Feature | Covering Tests |
|---------|---------------|
| **User Creation** | `accounts.CustomUserModelTests` |
| **Registration and Login** | `accounts.AuthenticationViewsTests` |
| **Gatekeeper Middleware** | `profiles.GatekeeperMiddlewareTests` |
| **Questionnaire** | `profiles.QuestionnaireFormTests` |
| **Listing Model** | `listings.ListingModelTests` |
| **Listing Lifecycle** | `ListingModelTests` + `PaymentFlowTests` + `AdminApprovalTests` |
| **Gender Segregation** | `listings.ListingViewsIntegrationTests` |
| **MCDM-SAW Engine** | `listings.MatchEngineTests` + `ListingViewsIntegrationTests` |
| **Join Request Submission** | `join_requests.JoinRequestTests` |
| **Daily Application Limit** | `join_requests.DailyRequestLimitTests` |
| **Host Compatibility** | `join_requests.HostCompatibilityCheckTests` |
| **Group Compatibility** | `join_requests.JoinRequestTests.test_group_compatibility_rejection` |
| **Capacity Completion + Chat** | `join_requests.JoinRequestTests.test_listing_auto_closes_and_creates_thread` |
| **Full-Unit Join Requests** | `join_requests.FullUnitJoinRequestTests` |
| **Simulated Payment** | `listings.PaymentFlowTests` |
| **Admin Approval / Rejection** | `listings.AdminApprovalTests` |
| **Conversations** | `messaging.MessagingTests` |
| **Contact Masking Filter** | `messaging.ContactMaskingFilterTests` |
