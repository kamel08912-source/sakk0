"""
Unit tests for the join_requests application in SakanMatch.

Coverage includes:
- Submitting join requests (apply): GET/POST flows, ownership validation,
  full-listing rejection.
- Processing requests (handle_request): host acceptance (accepted_count
  incremented immediately), rejection, slot checking, compatibility checks,
  auto-cancellation of seeker's other pending requests, listing capacity
  fulfillment, group thread creation.
- Daily request limit: Enforcement of the 5-requests-per-day cap.
- Compatibility engine integration: host-level and group-level MCDM thresholds.
- Full-unit listings: first-seeker MCDM bypass, inter-seeker compatibility,
  capacity fulfillment via accept flow.
"""

from django.test import TestCase
from django.urls import reverse
from accounts.models import CustomUser
from listings.models import Listing
from profiles.models import LifestyleQuestionnaire
from messaging.models import Thread
from .models import JoinRequest


class JoinRequestApplyTests(TestCase):
    """Tests for the join request submission (apply) workflow."""

    def setUp(self):
        # Host with questionnaire
        self.owner = CustomUser.objects.create_user(
            username='owner', email='owner@test.com', password='password123',
            role='resident_host', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.owner, smoking_preference=4, sleeping_habit=4,
            cleanliness_level=4, social_activity=2,
            budget_min=1500, budget_max=2500,
        )

        # Seeker with questionnaire
        self.seeker1 = CustomUser.objects.create_user(
            username='seeker1', email='seeker1@test.com', password='password123',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.seeker1, smoking_preference=4, sleeping_habit=4,
            cleanliness_level=4, social_activity=2,
            budget_min=2000, budget_max=2500,
        )

        # Active listing (capacity=2)
        self.listing = Listing.objects.create(
            owner=self.owner,
            title='Test Room',
            description='A nice room.',
            listing_type='roommate_needed',
            capacity=2,
            price=2000,
            location='Riyadh',
            status='active',
        )

    def test_apply_for_listing(self):
        """Verify that GET renders the confirmation page and POST creates the request."""
        self.client.login(username='seeker1', password='password123')
        url = reverse('join_requests:apply', args=[self.listing.pk])

        # GET renders the confirmation page
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'join_requests/apply.html')

        # POST creates the join request
        response = self.client.post(url)
        self.assertRedirects(response, reverse('listings:detail', args=[self.listing.pk]))
        self.assertTrue(
            JoinRequest.objects.filter(seeker=self.seeker1, listing=self.listing).exists()
        )

    def test_apply_own_listing_fails(self):
        """Verify that a user cannot apply to their own listing."""
        self.client.login(username='owner', password='password123')
        url = reverse('join_requests:apply', args=[self.listing.pk])
        response = self.client.post(url)
        self.assertRedirects(response, reverse('listings:detail', args=[self.listing.pk]))
        self.assertFalse(
            JoinRequest.objects.filter(seeker=self.owner, listing=self.listing).exists()
        )

    def test_apply_full_listing_fails(self):
        """Verify that applying to a full-capacity listing is rejected."""
        self.listing.accepted_count = self.listing.capacity
        # Model save() transitions active -> full when accepted_count >= capacity
        self.listing.save()
        self.assertEqual(self.listing.status, 'full')

        self.client.login(username='seeker1', password='password123')
        url = reverse('join_requests:apply', args=[self.listing.pk])
        response = self.client.post(url, follow=True)

        self.assertFalse(
            JoinRequest.objects.filter(seeker=self.seeker1, listing=self.listing).exists()
        )


class HandleRequestTests(TestCase):
    """Tests for the host accept/reject workflow (handle_request view)."""

    def setUp(self):
        # Host and seeker with compatible questionnaires
        self.owner = CustomUser.objects.create_user(
            username='owner', email='owner@test.com', password='password123',
            role='resident_host', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.owner, smoking_preference=4, sleeping_habit=4,
            cleanliness_level=4, social_activity=2,
            budget_min=1500, budget_max=2500,
        )

        self.seeker1 = CustomUser.objects.create_user(
            username='seeker1', email='seeker1@test.com', password='password123',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.seeker1, smoking_preference=4, sleeping_habit=4,
            cleanliness_level=4, social_activity=2,
            budget_min=2000, budget_max=2500,
        )

        self.listing = Listing.objects.create(
            owner=self.owner,
            title='Test Room',
            description='A nice room.',
            listing_type='roommate_needed',
            capacity=2,
            price=2000,
            location='Riyadh',
            status='active',
        )

    def test_owner_accepts_request(self):
        """Verify host can accept a request; status becomes 'accepted', accepted_count increments to 1."""
        req = JoinRequest.objects.create(seeker=self.seeker1, listing=self.listing)

        self.client.login(username='owner', password='password123')
        url = reverse('join_requests:handle_request', args=[req.pk, 'accept'])
        self.client.post(url)

        req.refresh_from_db()
        self.assertEqual(req.status, 'accepted')

        # accepted_count increments immediately on accept (simplified flow)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.accepted_count, 1)

    def test_owner_rejects_request(self):
        """Verify the host can reject a request via POST."""
        req = JoinRequest.objects.create(seeker=self.seeker1, listing=self.listing)

        self.client.login(username='owner', password='password123')
        url = reverse('join_requests:handle_request', args=[req.pk, 'reject'])
        self.client.post(url)

        req.refresh_from_db()
        self.assertEqual(req.status, 'rejected')

    def test_handle_request_get_not_allowed(self):
        """Verify that GET on handle_request returns 405 (Method Not Allowed)."""
        req = JoinRequest.objects.create(seeker=self.seeker1, listing=self.listing)

        self.client.login(username='owner', password='password123')
        url = reverse('join_requests:handle_request', args=[req.pk, 'accept'])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 405)

    def test_slot_checking_counts_accepted_only(self):
        """Verify that slot checking counts accepted requests against capacity."""
        seeker2 = CustomUser.objects.create_user(
            username='seeker2', email='s2@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=seeker2, smoking_preference=4, sleeping_habit=4,
            cleanliness_level=4, social_activity=2,
            budget_min=2000, budget_max=2500,
        )
        seeker3 = CustomUser.objects.create_user(
            username='seeker3', email='s3@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=seeker3, smoking_preference=4, sleeping_habit=4,
            cleanliness_level=4, social_activity=2,
            budget_min=2000, budget_max=2500,
        )

        # Two accepted requests = 2 slots occupied (capacity=2)
        JoinRequest.objects.create(
            seeker=self.seeker1, listing=self.listing, status='accepted',
        )
        JoinRequest.objects.create(
            seeker=seeker2, listing=self.listing, status='accepted',
        )

        # seeker3 pending; host tries to accept but no slots available
        req3 = JoinRequest.objects.create(
            seeker=seeker3, listing=self.listing, status='pending',
        )

        self.client.login(username='owner', password='password123')
        url = reverse('join_requests:handle_request', args=[req3.pk, 'accept'])
        self.client.post(url)

        req3.refresh_from_db()
        # Should remain pending because all slots are occupied
        self.assertEqual(req3.status, 'pending')


class AcceptAutoCancelTests(TestCase):
    """Tests for auto-cancellation of seeker's other pending requests on accept."""

    def setUp(self):
        # Host
        self.owner = CustomUser.objects.create_user(
            username='owner', email='owner@test.com', password='pw',
            role='resident_host', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.owner, smoking_preference=4, sleeping_habit=4,
            cleanliness_level=4, social_activity=2,
            budget_min=1500, budget_max=2500,
        )

        # Seekers
        self.seeker1 = CustomUser.objects.create_user(
            username='seeker1', email='s1@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.seeker1, smoking_preference=4, sleeping_habit=4,
            cleanliness_level=4, social_activity=2,
            budget_min=2000, budget_max=2500,
        )
        self.seeker2 = CustomUser.objects.create_user(
            username='seeker2', email='s2@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.seeker2, smoking_preference=4, sleeping_habit=4,
            cleanliness_level=4, social_activity=2,
            budget_min=2000, budget_max=2500,
        )

        # Active listing with capacity=2
        self.listing = Listing.objects.create(
            owner=self.owner,
            title='Test Room',
            description='A nice room.',
            listing_type='roommate_needed',
            capacity=2,
            price=2000,
            location='Riyadh',
            status='active',
        )

    def test_accept_auto_cancels_other_pending_requests(self):
        """Verify that accepting a request auto-cancels all other pending requests from the seeker."""
        # Create a second listing on a different host
        other_host = CustomUser.objects.create_user(
            username='other_host', email='oh@test.com', password='pw',
            role='resident_host', is_questionnaire_completed=True, gender='male',
        )
        listing2 = Listing.objects.create(
            owner=other_host,
            title='Other Room',
            description='Another room.',
            listing_type='roommate_needed',
            capacity=2,
            price=1500,
            location='Jeddah',
            status='active',
        )

        # seeker1 has a pending request on listing1 and a pending request on listing2
        req1 = JoinRequest.objects.create(
            seeker=self.seeker1, listing=self.listing, status='pending',
        )
        req2 = JoinRequest.objects.create(
            seeker=self.seeker1, listing=listing2, status='pending',
        )

        # Host accepts seeker1's request on listing1
        self.client.login(username='owner', password='pw')
        url = reverse('join_requests:handle_request', args=[req1.pk, 'accept'])
        self.client.post(url)

        req1.refresh_from_db()
        req2.refresh_from_db()

        self.assertEqual(req1.status, 'accepted')
        # Other pending request from this seeker should be auto-cancelled
        self.assertEqual(req2.status, 'cancelled')

    def test_accept_triggers_full_and_thread(self):
        """Verify that when accept reaches capacity: listing -> full, remaining cancelled, thread created."""
        # seeker1 already accepted (accepted_count=1)
        self.listing.accepted_count = 1
        self.listing.save()
        JoinRequest.objects.create(
            seeker=self.seeker1, listing=self.listing, status='accepted',
        )

        # seeker2 pending
        req2 = JoinRequest.objects.create(
            seeker=self.seeker2, listing=self.listing, status='pending',
        )

        # seeker3 pending (should be auto-cancelled when listing becomes full)
        seeker3 = CustomUser.objects.create_user(
            username='seeker3', email='s3@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=seeker3, smoking_preference=4, sleeping_habit=4,
            cleanliness_level=4, social_activity=2,
            budget_min=2000, budget_max=2500,
        )
        req3 = JoinRequest.objects.create(
            seeker=seeker3, listing=self.listing, status='pending',
        )

        # Host accepts seeker2, filling the listing (accepted_count becomes 2 == capacity)
        self.client.login(username='owner', password='pw')
        url = reverse('join_requests:handle_request', args=[req2.pk, 'accept'])
        self.client.post(url)

        self.listing.refresh_from_db()
        req2.refresh_from_db()
        req3.refresh_from_db()

        self.assertEqual(req2.status, 'accepted')
        self.assertTrue(self.listing.is_full)
        self.assertEqual(self.listing.accepted_count, 2)
        # Remaining pending request should be auto-cancelled
        self.assertEqual(req3.status, 'cancelled')

        # Group messaging thread should be created with owner + accepted seekers
        thread = Thread.objects.get(listing=self.listing)
        self.assertIn(self.owner, thread.participants.all())
        self.assertIn(self.seeker1, thread.participants.all())
        self.assertIn(self.seeker2, thread.participants.all())

    def test_accepted_count_increments_on_accept(self):
        """Verify that accepted_count increments immediately when the host accepts a request."""
        req = JoinRequest.objects.create(
            seeker=self.seeker1, listing=self.listing, status='pending',
        )

        self.client.login(username='owner', password='pw')
        url = reverse('join_requests:handle_request', args=[req.pk, 'accept'])
        self.client.post(url)

        self.listing.refresh_from_db()
        self.assertEqual(self.listing.accepted_count, 1)


class DailyRequestLimitTests(TestCase):
    """Tests for the daily join request limit enforcement (5 requests/day)."""

    def setUp(self):
        self.seeker = CustomUser.objects.create_user(
            username='limitseeker', email='limit@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.seeker, smoking_preference=3, sleeping_habit=3,
            cleanliness_level=3, social_activity=3,
            budget_min=1000, budget_max=2000,
        )

        # Create 6 active listings (need > 5 to test the limit)
        self.hosts = []
        self.listings = []
        for i in range(6):
            host = CustomUser.objects.create_user(
                username=f'limithost{i}', email=f'lh{i}@test.com', password='pw',
                role='resident_host', is_questionnaire_completed=True, gender='male',
            )
            self.hosts.append(host)
            listing = Listing.objects.create(
                owner=host,
                title=f'Limit Room {i}',
                description='D', location='L',
                listing_type='roommate_needed',
                price=1000, status='active',
            )
            self.listings.append(listing)

    def test_daily_limit_enforced(self):
        """Verify that a seeker cannot submit more than 5 requests in a single day."""
        self.client.login(username='limitseeker', password='pw')

        # Submit 5 requests (the maximum allowed)
        for i in range(5):
            url = reverse('join_requests:apply', args=[self.listings[i].pk])
            response = self.client.post(url)
            self.assertRedirects(
                response,
                reverse('listings:detail', args=[self.listings[i].pk]),
            )

        self.assertEqual(JoinRequest.objects.filter(seeker=self.seeker).count(), 5)

        # The 6th request should be rejected
        url = reverse('join_requests:apply', args=[self.listings[5].pk])
        response = self.client.post(url, follow=True)

        # No 6th request should be created
        self.assertEqual(JoinRequest.objects.filter(seeker=self.seeker).count(), 5)


class HostCompatibilityCheckTests(TestCase):
    """Tests for host-level compatibility validation (>= 50% MCDM threshold)."""

    def setUp(self):
        # Host with high preference values
        self.host = CustomUser.objects.create_user(
            username='comphost', email='comp@test.com', password='pw',
            role='resident_host', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.host, smoking_preference=5, sleeping_habit=5,
            cleanliness_level=5, social_activity=5,
            budget_min=3000, budget_max=4000,
        )

        # Incompatible seeker (opposite preferences + distant budget range)
        self.bad_seeker = CustomUser.objects.create_user(
            username='badseeker', email='bad@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.bad_seeker, smoking_preference=1, sleeping_habit=1,
            cleanliness_level=1, social_activity=1,
            budget_min=100, budget_max=200,
        )

        self.listing = Listing.objects.create(
            owner=self.host,
            title='Compat Test',
            description='D', location='L',
            listing_type='roommate_needed',
            price=3500, capacity=3, status='active',
        )

    def test_host_compatibility_rejection(self):
        """Verify that a seeker incompatible with the host (< 50%) cannot be accepted."""
        req = JoinRequest.objects.create(
            seeker=self.bad_seeker, listing=self.listing,
        )

        self.client.login(username='comphost', password='pw')
        url = reverse('join_requests:handle_request', args=[req.pk, 'accept'])
        self.client.post(url)

        req.refresh_from_db()
        # Should remain pending because host compatibility < 50%
        self.assertEqual(req.status, 'pending')


class GroupCompatibilityCheckTests(TestCase):
    """Tests for group-level compatibility validation (>= 50% with every existing member).

    Scenario: new seeker passes the host check but fails the group check against
    an existing accepted member with opposing preferences.
    """

    def setUp(self):
        # Moderate host (compatible with new seeker at ~100%)
        self.host = CustomUser.objects.create_user(
            username='grphost', email='grphost@test.com', password='pw',
            role='resident_host', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.host, smoking_preference=3, sleeping_habit=3,
            cleanliness_level=3, social_activity=3,
            budget_min=1000, budget_max=2000,
        )

        # New seeker: low preferences, small budget — passes host check (~53%)
        # but fails group check with existing_member (opposite extremes)
        self.new_seeker = CustomUser.objects.create_user(
            username='newseeker', email='new@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.new_seeker, smoking_preference=1, sleeping_habit=1,
            cleanliness_level=1, social_activity=1,
            budget_min=100, budget_max=200,
        )

        # Existing member (already accepted): extreme opposite preferences
        # This member will have < 50% compatibility with new_seeker
        self.existing_member = CustomUser.objects.create_user(
            username='existing', email='exist@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.existing_member, smoking_preference=5, sleeping_habit=5,
            cleanliness_level=5, social_activity=5,
            budget_min=10000, budget_max=20000,
        )

        self.listing = Listing.objects.create(
            owner=self.host,
            title='Group Compat Test',
            description='D', location='L',
            listing_type='roommate_needed',
            price=1500, capacity=3, status='active',
        )

    def test_group_compatibility_rejection(self):
        """Verify that a seeker who passes host check but fails group check stays pending."""
        # Existing member already accepted
        JoinRequest.objects.create(
            seeker=self.existing_member, listing=self.listing, status='accepted',
        )

        # New seeker pending
        req = JoinRequest.objects.create(
            seeker=self.new_seeker, listing=self.listing, status='pending',
        )

        self.client.login(username='grphost', password='pw')
        url = reverse('join_requests:handle_request', args=[req.pk, 'accept'])
        self.client.post(url)

        req.refresh_from_db()
        # Should remain pending: passes host check (~53%) but fails
        # group check against existing_member (< 50% — extreme opposite preferences)
        self.assertEqual(req.status, 'pending')


class FullUnitJoinRequestTests(TestCase):
    """Tests for join requests on full_unit (property_owner) listings.

    Full-unit MCDM rules:
    - First seeker: no compatibility check needed.
    - Subsequent seekers: >= 50% compatibility with all previously
      accepted seekers (no host check since property_owner
      has no questionnaire).
    """

    def setUp(self):
        # Property owner (no questionnaire required)
        self.prop_owner = CustomUser.objects.create_user(
            username='propowner', email='prop@test.com', password='pw',
            role='property_owner', is_questionnaire_completed=False, gender='male',
        )

        # Compatible seekers (close preferences, same budget)
        self.seeker1 = CustomUser.objects.create_user(
            username='fu_seeker1', email='fus1@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.seeker1, smoking_preference=1, sleeping_habit=1,
            cleanliness_level=1, social_activity=1,
            budget_min=1000, budget_max=2000,
        )
        self.seeker2 = CustomUser.objects.create_user(
            username='fu_seeker2', email='fus2@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.seeker2, smoking_preference=1, sleeping_habit=1,
            cleanliness_level=1, social_activity=1,
            budget_min=1000, budget_max=2000,
        )

        # Incompatible seeker (extreme opposite preferences)
        self.bad_seeker = CustomUser.objects.create_user(
            username='fu_badseeker', email='fub@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=self.bad_seeker, smoking_preference=5, sleeping_habit=5,
            cleanliness_level=5, social_activity=5,
            budget_min=10000, budget_max=20000,
        )

        # Full-unit listing (active, capacity=2)
        self.listing = Listing.objects.create(
            owner=self.prop_owner,
            title='Full Unit Apt',
            description='Full apartment',
            listing_type='full_unit',
            capacity=2,
            price=3000,
            location='Riyadh',
            status='active',
        )

    def test_seeker_can_apply_to_full_unit(self):
        """Verify that seekers can submit join requests to full_unit listings."""
        self.client.login(username='fu_seeker1', password='pw')
        url = reverse('join_requests:apply', args=[self.listing.pk])

        # GET renders the confirmation page
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

        # POST creates the request
        response = self.client.post(url)
        self.assertRedirects(response, reverse('listings:detail', args=[self.listing.pk]))
        self.assertTrue(
            JoinRequest.objects.filter(seeker=self.seeker1, listing=self.listing).exists()
        )

    def test_full_unit_first_accept_no_mcdm(self):
        """Verify that the first seeker on full_unit is accepted without MCDM checks."""
        req = JoinRequest.objects.create(seeker=self.seeker1, listing=self.listing)

        self.client.login(username='propowner', password='pw')
        url = reverse('join_requests:handle_request', args=[req.pk, 'accept'])
        self.client.post(url)

        req.refresh_from_db()
        self.assertEqual(req.status, 'accepted')

        # accepted_count increments immediately on accept
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.accepted_count, 1)

    def test_full_unit_mcdm_between_compatible_seekers(self):
        """Verify that a compatible second seeker on full_unit passes the inter-seeker MCDM check."""
        # seeker1 already accepted
        JoinRequest.objects.create(
            seeker=self.seeker1, listing=self.listing, status='accepted',
        )

        # seeker2 (compatible with seeker1) is pending
        req2 = JoinRequest.objects.create(
            seeker=self.seeker2, listing=self.listing, status='pending',
        )

        self.client.login(username='propowner', password='pw')
        url = reverse('join_requests:handle_request', args=[req2.pk, 'accept'])
        self.client.post(url)

        req2.refresh_from_db()
        # Compatible seekers should be accepted
        self.assertEqual(req2.status, 'accepted')

    def test_full_unit_mcdm_rejection_incompatible_seekers(self):
        """Verify that an incompatible second seeker on full_unit fails the inter-seeker MCDM check."""
        # seeker1 already accepted
        JoinRequest.objects.create(
            seeker=self.seeker1, listing=self.listing, status='accepted',
        )

        # bad_seeker pending (incompatible with seeker1)
        req_bad = JoinRequest.objects.create(
            seeker=self.bad_seeker, listing=self.listing, status='pending',
        )

        self.client.login(username='propowner', password='pw')
        url = reverse('join_requests:handle_request', args=[req_bad.pk, 'accept'])
        self.client.post(url)

        req_bad.refresh_from_db()
        # Should remain pending due to low compatibility with seeker1
        self.assertEqual(req_bad.status, 'pending')

    def test_full_unit_capacity_on_accept(self):
        """Verify that when full_unit reaches capacity via accept: thread created, remaining cancelled."""
        # seeker1 already accepted (accepted_count=1)
        self.listing.accepted_count = 1
        self.listing.save()
        JoinRequest.objects.create(
            seeker=self.seeker1, listing=self.listing, status='accepted',
        )

        # seeker2 pending
        req2 = JoinRequest.objects.create(
            seeker=self.seeker2, listing=self.listing, status='pending',
        )

        # seeker3 pending (should be auto-cancelled when full)
        seeker3 = CustomUser.objects.create_user(
            username='fu_seeker3', email='fus3@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        LifestyleQuestionnaire.objects.create(
            user=seeker3, smoking_preference=1, sleeping_habit=1,
            cleanliness_level=1, social_activity=1,
            budget_min=1000, budget_max=2000,
        )
        req3 = JoinRequest.objects.create(
            seeker=seeker3, listing=self.listing, status='pending',
        )

        # Host accepts seeker2, filling the listing
        self.client.login(username='propowner', password='pw')
        url = reverse('join_requests:handle_request', args=[req2.pk, 'accept'])
        self.client.post(url)

        self.listing.refresh_from_db()
        req2.refresh_from_db()
        req3.refresh_from_db()

        self.assertEqual(req2.status, 'accepted')
        self.assertTrue(self.listing.is_full)
        self.assertEqual(self.listing.accepted_count, 2)
        self.assertEqual(req3.status, 'cancelled')

        # Thread created with owner + accepted seekers
        thread = Thread.objects.get(listing=self.listing)
        self.assertIn(self.prop_owner, thread.participants.all())
        self.assertIn(self.seeker1, thread.participants.all())
        self.assertIn(self.seeker2, thread.participants.all())
