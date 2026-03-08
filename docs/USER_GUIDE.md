# SakanMatch User Guide

> A comprehensive walkthrough of all platform features from the end-user perspective, including step-by-step usage instructions for each role and manual testing procedures.

University Graduation Project --- Django 5.2, Bootstrap 5 RTL, SQLite, Python 3.13

---

## Table of Contents

1. [Initial Setup](#1-initial-setup)
2. [Seeker Role](#2-seeker-role)
3. [Resident Host Role](#3-resident-host-role)
4. [Property Owner Role](#4-property-owner-role)
5. [Django Admin Panel](#5-django-admin-panel)
6. [Compatibility Engine (MCDM-SAW)](#6-compatibility-engine-mcdm-saw)
7. [Messaging System](#7-messaging-system)
8. [Contact Masking Filter](#8-contact-masking-filter)
9. [Dynamic Questionnaire](#9-dynamic-questionnaire)
10. [Edge Cases and Access Control](#10-edge-cases-and-access-control)

---

## 1. Initial Setup

### 1.1 Starting the Development Server

```bash
# Activate the virtual environment
venv\Scripts\activate      # Windows
# source venv/bin/activate  # Linux/Mac

# Apply database migrations
python manage.py migrate

# Create a superuser (administrator) account
python manage.py createsuperuser
# Enter: admin / admin@test.com / a strong password

# Start the development server
python manage.py runserver
```

### 1.2 Creating Test Accounts

To exercise all system features, several accounts with different roles are required. Each account can be registered from the registration page at `http://127.0.0.1:8000/accounts/register/`.

| Username | Role | Gender | Purpose |
|----------|------|--------|---------|
| `seeker_m1` | Seeker | Male | Primary seeker for general testing |
| `seeker_m2` | Seeker | Male | Secondary seeker for group compatibility tests |
| `seeker_f1` | Seeker | Female | Used to verify gender segregation enforcement |
| `host_m1` | Resident Host | Male | Primary host for listing and request management |
| `owner_m1` | Property Owner | Male | Property owner for full-unit listing tests |

---

## 2. Seeker Role

The seeker is an individual searching for shared housing. After registration, the seeker must complete a lifestyle questionnaire before gaining access to listings. The platform then uses these responses to compute compatibility scores with available listings.

### 2.1 Registration and Questionnaire

1. Navigate to `http://127.0.0.1:8000/accounts/register/`.
2. Select the role **"Seeker"** and specify gender.
3. Upon successful registration, the system automatically redirects the user to the **Lifestyle Questionnaire** page.
4. **Gatekeeper enforcement**: Attempting to access `http://127.0.0.1:8000/listings/` directly before completing the questionnaire results in an automatic redirect back to the questionnaire. This middleware-level guard ensures that no seeker can browse listings without first providing their lifestyle preferences.
5. Complete the questionnaire by selecting responses for all five criteria (smoking, sleep schedule, cleanliness, social activity, and budget range).
6. After saving, the system redirects to the **Profile** page.

**Verification checklist:**

- [ ] Registration completes successfully
- [ ] Automatic redirect to the questionnaire occurs after registration
- [ ] The gatekeeper blocks access to listings before questionnaire completion
- [ ] Questionnaire data is saved and the user is redirected to their profile

### 2.2 Browsing Listings

1. From the navigation bar, select **"Browse Listings"**.
2. The results page displays only listings that satisfy all of the following conditions:
   - The listing status is `active`.
   - The listing belongs to the **same gender** as the logged-in seeker.
   - For `roommate_needed` listings: the compatibility score between the seeker and the host is **at least 50%**.
   - For `full_unit` listings: the listing appears without a compatibility score, since MCDM does not apply to full-unit listings (see Section 6 for details).
3. Each `roommate_needed` listing displays a **compatibility badge** with colour coding: green for scores >= 75%, yellow for scores >= 60%, and red for scores below 60%.

**Gender segregation test:**

- Log in with the female account (`seeker_f1`).
- Browse listings. No male-gender listings should appear in the results.

**City filter test:**

- Use the city filter to narrow results by location. Only listings matching the selected city should remain visible.

**Verification checklist:**

- [ ] All displayed listings are `active` and match the seeker's gender
- [ ] Compatibility percentages are displayed correctly on `roommate_needed` listings
- [ ] No `roommate_needed` listing with a compatibility score below 50% is shown
- [ ] `full_unit` listings appear without compatibility scores
- [ ] The city filter works correctly

### 2.3 Listing Details and Application Submission

1. Click on a listing to open the **Details** page.
2. On the details page:
   - For `roommate_needed` listings, a **compatibility analysis** section displays progress bars for each criterion, showing the per-criterion match between the seeker and the host.
   - For `full_unit` listings, no compatibility breakdown is shown.
   - A listing image is displayed if the host or owner uploaded one during listing creation.
   - An **"Apply to Join"** button is available.
3. Click the button to proceed to a confirmation page, then press **"Submit Request"**.
4. After submission, a success message appears and the button changes to **"Applied -- Awaiting Response"**.

**Boundary tests:**

- Attempt to apply to the **same listing twice**. The system should display a notice indicating that an application has already been submitted.
- Attempt to apply to a **full listing** (status `full`). The request should be rejected.
- Submit **5 applications** on the same calendar day, then attempt a 6th. The 6th request should be rejected with a daily limit message.

**Verification checklist:**

- [ ] Compatibility analysis displays correctly for `roommate_needed` listings
- [ ] No compatibility analysis appears for `full_unit` listings
- [ ] The listing image is visible when one has been uploaded
- [ ] The join request is recorded in the database
- [ ] Duplicate applications are prevented
- [ ] The daily limit of 5 requests per day is enforced

### 2.4 Seeker Dashboard

1. From the navigation bar, select **"My Requests"**.
2. All submitted requests are listed with their current status: `pending`, `accepted`, or `rejected`.

---

## 3. Resident Host Role

The resident host is a current tenant who has a spare room or bed space and is seeking a compatible roommate. This role creates `roommate_needed` listings and evaluates incoming applications using compatibility scores generated by the MCDM-SAW engine.

### 3.1 Creating a Listing

1. Log in with the host account (`host_m1`).
2. From the navigation bar, select **"Create Listing"**.
3. Complete the form:
   - Title, description
   - Listing type: **"Roommate Needed"** (`roommate_needed`)
   - Capacity (e.g., 2)
   - Monthly rent, location, and city
   - **Listing image** (optional): Upload a photograph of the room or property. The image field accepts standard image formats and is stored via Django's `ImageField`.
4. After submission, the system redirects to the **Payment** page.

**Verification checklist:**

- [ ] The creation form functions correctly
- [ ] The initial listing status is `pending_payment`
- [ ] The user is redirected to the payment page
- [ ] An uploaded image is saved and associated with the listing

### 3.2 Payment Process (Mock)

1. On the payment page, click **"Confirm Payment"**.
2. The listing status transitions from `pending_payment` to `pending_review`.
3. A confirmation message appears: the listing is now awaiting administrative review.

**Boundary tests:**

- Attempt to access the payment page for **another user's listing**. The system should return a 403 Forbidden response or redirect.
- Attempt to confirm payment **twice** on the same listing. A warning should appear.

**Verification checklist:**

- [ ] Payment correctly transitions the listing status
- [ ] A different user cannot pay for another user's listing
- [ ] Double payment is prevented

### 3.3 Managing Join Requests

1. After an administrator approves the listing (from the admin panel), the status becomes `active`.
2. When a seeker applies, the request appears in the **Host Dashboard**.
3. For each incoming request, the dashboard displays:
   - The applicant's name (linked to their profile)
   - The **compatibility percentage** between the applicant and the host
   - **Accept** and **Reject** buttons (with Bootstrap confirmation modals)

**Acceptance test:**

1. Accept a seeker's request. The request status changes to `accepted`.
2. When the listing reaches full capacity:
   - The listing status automatically transitions to `full`.
   - All remaining `pending` requests are automatically rejected.
   - A **group conversation** is created containing the host and all accepted members.

**Rejection test:**

- Reject a request. The status changes to `rejected`.

**Group compatibility test:**

- Create a listing with capacity 3.
- Accept a first seeker who is compatible with the host (>= 50%).
- Attempt to accept a second seeker who is **incompatible with the first accepted member** (< 50% pairwise compatibility). The system should reject this acceptance with a warning message explaining the group compatibility failure.

**Verification checklist:**

- [ ] Incoming requests are displayed correctly
- [ ] Compatibility percentages are accurate
- [ ] Accept and reject operations function correctly
- [ ] Reaching full capacity automatically closes the listing
- [ ] A group conversation is created upon reaching capacity
- [ ] Group compatibility verification is enforced (pairwise check against all existing members)

### 3.4 My Listings Page

1. From the navigation bar, select **"My Listings"**.
2. All listings created by the host are shown, regardless of status.
3. Each listing displays its current status with distinct colour coding.

**Routing test:**

- As a host, attempt to access `http://127.0.0.1:8000/listings/` (the seeker browse page). The system should redirect to **"My Listings"** instead.

---

## 4. Property Owner Role

The property owner is an individual who owns residential units and wishes to list entire properties for shared occupancy. This role differs from the resident host in several important ways.

### 4.1 Differences from the Resident Host

1. Log in with the owner account (`owner_m1`).
2. The property owner is **not required** to complete the lifestyle questionnaire, since they do not reside in the listed property and therefore do not participate in compatibility computations.
3. The property owner creates listings of type **"Full Unit"** (`full_unit`).
4. **MCDM does not apply** to `full_unit` listings. Since there is no resident host to compare against, the system does not compute compatibility scores for these listings.
5. On the host dashboard, any requests received for `full_unit` listings display **"N/A"** in the match percentage column, indicating that compatibility scoring is not applicable.

**Verification checklist:**

- [ ] The owner is not redirected to the questionnaire page
- [ ] The owner is redirected to "My Listings" when attempting to browse listings
- [ ] The owner can create listings of type `full_unit`
- [ ] No compatibility percentages appear on `full_unit` listings or their associated requests
- [ ] The host dashboard shows "N/A" for match percentages on `full_unit` requests

---

## 5. Django Admin Panel

Access the admin panel at: `http://127.0.0.1:8000/admin/`

The admin panel provides the system administrator with tools for managing all aspects of the platform.

### 5.1 User Management

- **Path**: Users
- Available operations:
  - View all registered users with their roles and genders
  - Modify user role (`role`) and gender (`gender`)
  - Toggle the questionnaire completion flag (`is_questionnaire_completed`)
  - Create new user accounts

### 5.2 Listing Review (Primary Administrative Task)

- **Path**: Listings
- **Filtering**: Use the **"Status"** filter to display listings with the status `pending_review`.
- **Bulk approval**:
  1. Select the desired listings using the checkboxes.
  2. From the **"Action"** dropdown, select **"Approve selected listings"**.
  3. Click **"Go"**. The selected listings transition to the `active` status.
- **Bulk rejection**: Follow the same steps but select **"Reject selected listings"** from the dropdown.

**Verification checklist:**

- [ ] The status filter displays only listings of the selected status
- [ ] Bulk approval changes the status to `active`
- [ ] Bulk rejection changes the status to `closed`
- [ ] Listings that are not in `pending_review` status remain unaffected

### 5.3 Questionnaire Criteria Management (Dynamic Configuration)

- **Path**: Questionnaire Criteria
- **List view**: Each criterion is displayed with its field name, weight, and display order.
- **Editing**: Click on a criterion to open its edit page.
  - At the bottom of the page: an **inline table of choices**.
  - Available operations: add new choices, edit existing choice labels, deactivate choices by setting `is_active = False`.
  - **Weight modification**: Change the weight value of a criterion. This directly affects all future compatibility computations.

**Example -- Adding a new smoking choice:**

1. Open the "Smoking" criterion.
2. In the choices table, add a new row: value = `6`, label = `Electronic cigarette only`, active = Yes.
3. Save. The new choice now appears in the questionnaire form for all new users.

**Example -- Deactivating a choice:**

1. In the choices table, uncheck the `is_active` field for the target choice.
2. Save. The choice no longer appears in the questionnaire form, but existing user responses that reference this choice remain intact in the database.

**Verification checklist:**

- [ ] Adding a new choice causes it to appear in the questionnaire form
- [ ] Deactivating a choice hides it from the form
- [ ] Modifying a criterion's weight affects computed compatibility percentages
- [ ] Previously recorded user responses are not altered

### 5.4 Join Request Management

- **Path**: Join Requests
- All join requests are listed with their current status.
- **Important note**: Manually modifying a request's status from this panel does not trigger the group compatibility logic. Status changes should be performed through the host dashboard to ensure business rules are enforced.

### 5.5 Conversation Management

- **Path**: Threads and Messages
- All group conversations, participants, and messages are accessible.
- **Note**: Group conversations are created automatically only when a listing reaches full capacity.

### 5.6 Profile Management

- **Path**: User Profiles
- Profile data includes the profile picture, bio, city, and phone number.
- **Note**: Profile information does not factor into compatibility computations. Only the lifestyle questionnaire responses are used.

### 5.7 Questionnaire Response Management

- **Path**: Lifestyle Questionnaires
- Individual user questionnaire responses can be viewed and edited.
- **Important note**: Modifying a user's responses directly affects their computed compatibility percentages with all other users.

---

## 6. Compatibility Engine (MCDM-SAW)

The platform uses the Simple Additive Weighting (SAW) algorithm to compute pairwise compatibility between users. This section describes how to verify the algorithm's correctness through manual testing.

**Applicability**: The MCDM-SAW engine applies **only** to `roommate_needed` listings, where a resident host is present. For `full_unit` listings, no host questionnaire data exists to compare against, so no compatibility score is computed. The system displays "N/A" for these listings on the host dashboard.

### 6.1 Perfect Match Test (100% Compatibility)

1. Create two accounts with identical questionnaire responses:
   - Smoking: 3, Sleep schedule: 3, Cleanliness: 3, Social activity: 3
   - Budget: 500--1500
2. Using the first account, create a listing and approve it from the admin panel.
3. Log in with the second account and browse listings. The compatibility score should display as **100%**.

### 6.2 Low Compatibility Test (Below Threshold)

1. Create two accounts with maximally divergent responses:
   - Account A: Smoking = 1, Sleep = 1, Cleanliness = 1, Social = 1, Budget: 100--200
   - Account B: Smoking = 5, Sleep = 5, Cleanliness = 5, Social = 5, Budget: 3000--5000
2. Browse listings from Account B. The listing created by Account A should **not appear** in the results, because the computed compatibility falls below the 50% threshold.

### 6.3 Budget Overlap Test

The budget criterion is evaluated based on the degree of overlap between two users' budget ranges:

- **Full overlap**: User A (500--1500) and User B (800--2000) have overlapping ranges, yielding 100% on the budget criterion.
- **No overlap**: User A (100--200) and User B (3000--5000) have disjoint ranges, resulting in a very low budget criterion score.

### 6.4 Criteria Weights

The default weight distribution is as follows:

| Criterion | Weight |
|-----------|--------|
| Smoking preference | 20% |
| Sleep schedule | 15% |
| Cleanliness standards | 15% |
| Social activity level | 20% |
| Budget range | 30% |

These weights are configurable by the administrator through the Django admin panel. Modified weights take effect immediately and apply to all subsequent compatibility computations. The weights are automatically normalised by the system.

---

## 7. Messaging System

The messaging system provides group conversations for confirmed housing groups. Conversations are created automatically, not manually.

### 7.1 Automatic Conversation Creation

1. Create a listing with a capacity of **2**.
2. Accept one join request. **No conversation is created** at this point because the listing has not yet reached capacity.
3. Accept a second request to fill the listing. A **group conversation** is now created automatically, containing the host and all accepted seekers.
4. Log in with any participant's account. The conversation should appear under **"My Conversations"**.

### 7.2 Sending Messages

1. Open a conversation.
2. Type a message and press Enter (or click the send button).
3. Messages are displayed in a bubble layout: the current user's messages appear on one side (styled in green), and other participants' messages appear on the opposite side (styled in white).

### 7.3 Participant List

1. On the conversation page, click the listing title or the member count.
2. A participant panel appears showing all members with links to their profiles.
3. The host is identified with a distinguishing marker (star icon).

---

## 8. Contact Masking Filter

The Contact Masking Filter is a regex-based middleware component within the messaging module. Its purpose is to detect and redact personal contact information from chat messages, ensuring that all communication during the matching phase remains within the platform.

To test the filter, send the following messages within any group conversation:

| Message Sent | Expected Result |
|-------------|-----------------|
| `My number is 0551234567` | `My number is [number hidden]` |
| `Contact me +966551234567` | `Contact me [number hidden]` |
| `Email me at user@example.com` | `Email me at [email hidden]` |
| `Visit https://example.com` | `Visit [link hidden]` |
| `Check www.google.com` | `Check [link hidden]` |
| `Hello, how are you?` | `Hello, how are you?` (unchanged) |

**Verification checklist:**

- [ ] Saudi mobile numbers (05x and +966 formats) are redacted
- [ ] Email addresses are redacted
- [ ] URLs (both https:// and www. prefixes) are redacted
- [ ] Plain text without contact information passes through unmodified

---

## 9. Dynamic Questionnaire

The questionnaire system is designed to be configurable without code changes. Administrators can add, modify, or deactivate questionnaire choices directly from the Django admin panel.

### 9.1 Adding a New Choice

1. Navigate to Admin > Questionnaire Criteria > open **"Smoking"**.
2. In the choices inline table, add a new row: value = `6`, label = `Rare social smoker`, active = Yes.
3. Save.
4. Register a new seeker account and open the questionnaire form.
5. **Verify**: The new choice appears in the smoking question's options.

### 9.2 Deactivating a Choice

1. Navigate to Admin > Questionnaire Criteria > open **"Sleep Schedule"**.
2. Uncheck the `is_active` flag on the choice labelled "Extreme night owl" (or equivalent).
3. Save.
4. Open the questionnaire form. The deactivated choice should no longer appear.
5. **Existing users**: Responses already recorded against the deactivated choice remain stored in the database and continue to be used in compatibility computations.

### 9.3 Modifying Criterion Weights

1. Navigate to Admin > Questionnaire Criteria.
2. Change the weight of "Smoking" from 20 to 40.
3. Save.
4. Browse listings as a seeker. The compatibility percentages should change to reflect the new weight distribution. Weights are normalised automatically by the system.

---

## 10. Edge Cases and Access Control

### 10.1 Permission and Routing Tests

The following table describes the expected behaviour for various access attempts:

| Test Case | Expected Behaviour |
|-----------|--------------------|
| Visit `/listings/` without authentication | Redirect to the login page |
| Seeker who has not completed the questionnaire visits `/listings/` | Redirect to the questionnaire page |
| Resident host visits `/listings/` | Redirect to "My Listings" |
| Property owner visits `/listings/` | Redirect to "My Listings" |
| Seeker visits `/listings/my/` | Redirect to "Browse Listings" |
| Non-participant attempts to open a conversation | Redirect to the conversations list |
| GET request to `/join-requests/handle/` | 405 Method Not Allowed |

### 10.2 Complete Listing Lifecycle

The following sequence describes the full listing lifecycle:

```
1. Listing created             -->  Status: pending_payment
2. Payment confirmed           -->  Status: pending_review
3. Administrator approval      -->  Status: active   (visible to seekers)
4. All member slots filled     -->  Status: full     (removed from browse results)
```

### 10.3 Daily Request Limit

1. Log in with a seeker account.
2. Submit applications to 5 different listings within the same calendar day.
3. Attempt to submit a 6th application. The system should reject the request with the message: **"You have reached the maximum number of daily requests (5)."**

---

## Quality Assurance Checklist

The following table provides a consolidated checklist covering all major system features. This checklist can be used during manual testing to ensure comprehensive coverage.

| # | Feature | Status |
|---|---------|--------|
| 1 | Registration for all roles (seeker, resident host, property owner) | -- |
| 2 | Gatekeeper redirect enforcement | -- |
| 3 | Questionnaire completion and editing | -- |
| 4 | Listing browsing with gender segregation | -- |
| 5 | Compatibility threshold filter (>= 50%) on `roommate_needed` listings | -- |
| 6 | City filter | -- |
| 7 | Join request submission (both `roommate_needed` and `full_unit` listings) | -- |
| 8 | Daily request limit (5 per day) | -- |
| 9 | Listing creation with optional image upload | -- |
| 10 | Mock payment process | -- |
| 11 | Administrative listing approval | -- |
| 12 | Accept/reject join requests | -- |
| 13 | Group compatibility verification | -- |
| 14 | Automatic capacity completion (auto-full) | -- |
| 15 | Automatic group conversation creation | -- |
| 16 | Message sending and receiving | -- |
| 17 | Contact Masking Filter | -- |
| 18 | Dynamic questionnaire (add/deactivate choices) | -- |
| 19 | Profile viewing and editing | -- |
| 20 | Admin panel operations | -- |
| 21 | MCDM "N/A" display for `full_unit` listings | -- |
| 22 | Listing image display on detail page | -- |
