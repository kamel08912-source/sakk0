"""
Unit and integration tests for the Listings application.

Coverage includes:
- Model tests: automatic gender assignment, capacity fulfillment, lifecycle transitions.
- Match engine tests (MCDM-SAW): perfect match, partial match, budget overlap scoring.
- View tests: gender segregation, MCDM filtering, payment flow (review-first), my listings.
- Admin tests: bulk approval (to pending_payment) and rejection (to rejected) actions.
"""

from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.admin.sites import AdminSite
from listings.models import Listing
from listings.admin import ListingAdmin
from profiles.models import LifestyleQuestionnaire
from match_engine.utils import calculate_compatibility

User = get_user_model()


class ListingModelTests(TestCase):
    """Test suite for the Listing model."""

    def setUp(self):
        self.host = User.objects.create_user(
            username='host1',
            password='password123',
            role='resident_host',
            gender='male',
            is_questionnaire_completed=True,
        )

    def test_listing_auto_gender(self):
        """Verify that gender_restriction is automatically set from the owner's gender."""
        listing = Listing.objects.create(
            owner=self.host,
            listing_type='roommate_needed',
            title='Room Available',
            description='Test description',
            location='Test Location',
            price=1000,
            capacity=2,
        )
        self.assertEqual(listing.gender_restriction, 'male')

    def test_listing_auto_full_when_active(self):
        """Verify that an active listing transitions to 'full' when capacity is reached."""
        listing = Listing.objects.create(
            owner=self.host,
            listing_type='roommate_needed',
            title='Room Available',
            description='Test description',
            location='Test Location',
            price=1000,
            capacity=2,
            status='active',
            accepted_count=2,
        )
        # save() transitions status to 'full' when accepted_count >= capacity
        self.assertTrue(listing.is_full)
        self.assertEqual(listing.status, 'full')

    def test_listing_not_auto_full_when_not_active(self):
        """Verify that a non-active listing does not transition to 'full' even when capacity is met."""
        listing = Listing.objects.create(
            owner=self.host,
            listing_type='roommate_needed',
            title='Room Available',
            description='Test description',
            location='Test Location',
            price=1000,
            capacity=2,
            accepted_count=2,
            # status defaults to 'pending_review'
        )
        self.assertFalse(listing.is_full)
        self.assertEqual(listing.status, 'pending_review')

    def test_is_active_property(self):
        """Verify that the is_active property returns the expected boolean value."""
        listing = Listing.objects.create(
            owner=self.host,
            listing_type='roommate_needed',
            title='Test',
            description='Desc',
            location='Loc',
            price=500,
            status='active',
        )
        self.assertTrue(listing.is_active)
        listing.status = 'closed'
        self.assertFalse(listing.is_active)

    def test_default_status_is_pending_review(self):
        """Verify that the default status for a new listing is 'pending_review'."""
        listing = Listing.objects.create(
            owner=self.host,
            listing_type='roommate_needed',
            title='Test',
            description='Desc',
            location='Loc',
            price=500,
        )
        self.assertEqual(listing.status, 'pending_review')

    def test_rejected_status_exists(self):
        """Verify that the 'rejected' status can be assigned to a listing."""
        listing = Listing.objects.create(
            owner=self.host,
            listing_type='roommate_needed',
            title='Test Rejected',
            description='Desc',
            location='Loc',
            price=500,
            status='rejected',
        )
        self.assertEqual(listing.status, 'rejected')


class MatchEngineTests(TestCase):
    """Test suite for the MCDM-SAW compatibility engine."""

    def setUp(self):
        self.seeker = User.objects.create_user(
            username='seeker1', password='pw', role='seeker',
            gender='male', is_questionnaire_completed=True,
        )
        self.host = User.objects.create_user(
            username='hostx', password='pw', role='resident_host',
            gender='male', is_questionnaire_completed=True,
        )

        self.seeker_q = LifestyleQuestionnaire.objects.create(
            user=self.seeker, smoking_preference=1, sleeping_habit=1,
            cleanliness_level=1, social_activity=1,
            budget_min=500, budget_max=1000,
        )
        self.host_q = LifestyleQuestionnaire.objects.create(
            user=self.host, smoking_preference=1, sleeping_habit=1,
            cleanliness_level=1, social_activity=1,
            budget_min=500, budget_max=1000,
        )

    def test_perfect_match(self):
        """Verify that identical questionnaire answers yield 100% compatibility."""
        result = calculate_compatibility(self.seeker_q, self.host_q)
        self.assertEqual(result['total_match_percentage'], 100)

    def test_partial_match(self):
        """Verify that completely opposing answers yield a very low compatibility score."""
        self.host_q.smoking_preference = 5
        self.host_q.sleeping_habit = 5
        self.host_q.cleanliness_level = 5
        self.host_q.social_activity = 5
        self.host_q.budget_min = 2000
        self.host_q.budget_max = 2500

        result = calculate_compatibility(self.seeker_q, self.host_q)
        self.assertLess(result['total_match_percentage'], 20)

    def test_budget_overlap(self):
        """Verify that overlapping budget ranges produce a 100% budget compatibility score."""
        self.host_q.budget_min = 900
        self.host_q.budget_max = 1500
        result = calculate_compatibility(self.seeker_q, self.host_q)
        self.assertEqual(result['details']['budget'], 100)


class ListingViewsIntegrationTests(TestCase):
    """Integration tests for listing views -- gender segregation and MCDM filtering."""

    def setUp(self):
        self.client = Client()
        self.seeker = User.objects.create_user(
            username='seeker_list', password='pw', role='seeker',
            gender='female', is_questionnaire_completed=True,
        )
        LifestyleQuestionnaire.objects.create(
            user=self.seeker, smoking_preference=3, sleeping_habit=3,
            cleanliness_level=3, social_activity=3,
            budget_min=1000, budget_max=2000,
        )

        # Male host -> the female seeker should not see this due to gender segregation
        self.male_host = User.objects.create_user(
            username='male_host', password='pw', role='resident_host', gender='male',
        )
        Listing.objects.create(
            owner=self.male_host, title='Male Room', price=1000,
            description='Desc', location='Loc',
            gender_restriction='male', status='active',
        )

        # Female host -> the female seeker should see this (if compatibility >= 50%)
        self.female_host = User.objects.create_user(
            username='female_host', password='pw', role='resident_host',
            gender='female', is_questionnaire_completed=True,
        )
        LifestyleQuestionnaire.objects.create(
            user=self.female_host, smoking_preference=3, sleeping_habit=3,
            cleanliness_level=3, social_activity=3,
            budget_min=1000, budget_max=2000,
        )
        self.female_listing = Listing.objects.create(
            owner=self.female_host, listing_type='roommate_needed',
            title='Female Room', price=1000, description='Desc', location='Loc',
            gender_restriction='female', status='active',
        )

    def test_gender_separation_and_mcdm_filter(self):
        """Verify that a female seeker sees only same-gender listings with compatibility >= 50%."""
        self.client.login(username='seeker_list', password='pw')
        response = self.client.get(reverse('listings:list'))

        self.assertEqual(response.status_code, 200)
        listings_in_context = response.context['listings']

        # Should see only one listing (female); the male listing is hidden
        self.assertEqual(len(listings_in_context), 1)
        self.assertEqual(listings_in_context[0].title, 'Female Room')

        # MCDM match percentage should be computed and attached
        self.assertEqual(listings_in_context[0].match_percentage, 100)


class PaymentFlowTests(TestCase):
    """Test suite for the mock payment flow (review-first: pending_payment -> active)."""

    def setUp(self):
        self.client = Client()
        self.host = User.objects.create_user(
            username='payhost', password='pw', role='resident_host',
            gender='male', is_questionnaire_completed=True,
        )
        self.other_user = User.objects.create_user(
            username='otheruser', password='pw', role='resident_host',
            gender='male', is_questionnaire_completed=True,
        )
        self.listing = Listing.objects.create(
            owner=self.host,
            listing_type='roommate_needed',
            title='Payment Test Room',
            description='Desc',
            location='Riyadh',
            price=1500,
            status='pending_payment',
        )

    def test_payment_page_get(self):
        """Verify that a GET request to the payment page renders the payment form."""
        self.client.login(username='payhost', password='pw')
        response = self.client.get(reverse('listings:payment', args=[self.listing.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'listings/payment.html')

    def test_payment_post_activates_listing(self):
        """Verify that a POST request transitions the listing from pending_payment to active."""
        self.client.login(username='payhost', password='pw')
        response = self.client.post(reverse('listings:payment', args=[self.listing.pk]))
        self.assertRedirects(response, reverse('listings:my_listings'))

        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, 'active')

    def test_payment_already_paid(self):
        """Verify that duplicate payment is prevented for a listing not in pending_payment status."""
        self.listing.status = 'active'
        self.listing.save()

        self.client.login(username='payhost', password='pw')
        response = self.client.get(reverse('listings:payment', args=[self.listing.pk]))
        self.assertRedirects(response, reverse('listings:my_listings'))

    def test_other_user_cannot_pay(self):
        """Verify that a non-owner user cannot access the payment page (returns 404)."""
        self.client.login(username='otheruser', password='pw')
        response = self.client.get(reverse('listings:payment', args=[self.listing.pk]))
        self.assertEqual(response.status_code, 404)


class CreateListingFlowTests(TestCase):
    """Test suite for the listing creation flow (redirects to my_listings, not payment)."""

    def setUp(self):
        self.client = Client()
        self.host = User.objects.create_user(
            username='createhost', password='pw', role='resident_host',
            gender='male', is_questionnaire_completed=True,
        )

    def test_create_listing_redirects_to_my_listings(self):
        """Verify that after creating a listing, the user is redirected to my_listings."""
        self.client.login(username='createhost', password='pw')
        response = self.client.post(reverse('listings:create'), {
            'listing_type': 'roommate_needed',
            'title': 'New Test Room',
            'description': 'A new room for rent',
            'location': 'Riyadh',
            'price': '1500',
            'capacity': '2',
        })
        self.assertRedirects(response, reverse('listings:my_listings'))

        # Verify the listing was created with pending_review status
        listing = Listing.objects.get(title='New Test Room')
        self.assertEqual(listing.status, 'pending_review')


class MyListingsViewTests(TestCase):
    """Test suite for the 'My Listings' page."""

    def setUp(self):
        self.client = Client()
        self.host = User.objects.create_user(
            username='mylisthost', password='pw', role='resident_host',
            gender='female', is_questionnaire_completed=True,
        )
        self.seeker = User.objects.create_user(
            username='mylistseeker', password='pw', role='seeker',
            gender='female', is_questionnaire_completed=True,
        )
        # Create listings with different statuses
        Listing.objects.create(
            owner=self.host, listing_type='roommate_needed',
            title='Pending Review', description='D', location='L',
            price=100, status='pending_review',
        )
        Listing.objects.create(
            owner=self.host, listing_type='roommate_needed',
            title='Active Listing', description='D', location='L',
            price=200, status='active',
        )
        Listing.objects.create(
            owner=self.host, listing_type='roommate_needed',
            title='Rejected Listing', description='D', location='L',
            price=300, status='rejected',
        )

    def test_host_sees_all_own_listings(self):
        """Verify that a host sees all their own listings across all statuses."""
        self.client.login(username='mylisthost', password='pw')
        response = self.client.get(reverse('listings:my_listings'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['listings']), 3)

    def test_seeker_redirected_from_my_listings(self):
        """Verify that seekers are redirected away from the 'My Listings' page."""
        self.client.login(username='mylistseeker', password='pw')
        response = self.client.get(reverse('listings:my_listings'))
        self.assertRedirects(response, reverse('listings:list'))


class SingleListingEnforcementTests(TestCase):
    """Test suite for the single active listing enforcement per resident_host."""

    def setUp(self):
        self.client = Client()
        self.host = User.objects.create_user(
            username='singlehost', password='pw', role='resident_host',
            gender='male', is_questionnaire_completed=True,
        )
        self.owner = User.objects.create_user(
            username='multiowner', password='pw', role='property_owner',
            gender='male',
        )

    def test_resident_host_cannot_create_second_listing(self):
        """A resident_host with an existing non-terminal listing is blocked from creating another."""
        # Create a first listing (pending_review — non-terminal)
        Listing.objects.create(
            owner=self.host, listing_type='roommate_needed',
            title='First Listing', description='D', location='L',
            price=1000, status='pending_review',
        )

        self.client.login(username='singlehost', password='pw')
        response = self.client.get(reverse('listings:create'))

        # Should redirect to my_listings with a warning
        self.assertRedirects(response, reverse('listings:my_listings'))

    def test_resident_host_can_create_after_closing(self):
        """A resident_host can create a new listing if all existing listings are terminal (closed/rejected)."""
        Listing.objects.create(
            owner=self.host, listing_type='roommate_needed',
            title='Closed Listing', description='D', location='L',
            price=1000, status='closed',
        )
        Listing.objects.create(
            owner=self.host, listing_type='roommate_needed',
            title='Rejected Listing', description='D', location='L',
            price=1000, status='rejected',
        )

        self.client.login(username='singlehost', password='pw')
        response = self.client.get(reverse('listings:create'))

        # Should be allowed to access the creation page
        self.assertEqual(response.status_code, 200)

    def test_property_owner_can_create_multiple_listings(self):
        """A property_owner is NOT restricted — can create multiple listings."""
        Listing.objects.create(
            owner=self.owner, listing_type='full_unit',
            title='Owner Listing 1', description='D', location='L',
            price=1000, status='active',
        )

        self.client.login(username='multiowner', password='pw')
        response = self.client.get(reverse('listings:create'))

        # Should be allowed to access the creation page
        self.assertEqual(response.status_code, 200)


class AdminApprovalTests(TestCase):
    """Test suite for admin bulk approval (to pending_payment) and rejection (to rejected)."""

    def setUp(self):
        self.host = User.objects.create_user(
            username='adminhost', password='pw', role='resident_host',
            gender='male', is_questionnaire_completed=True,
        )
        self.listing1 = Listing.objects.create(
            owner=self.host, listing_type='roommate_needed',
            title='Review 1', description='D', location='L',
            price=100, status='pending_review',
        )
        self.listing2 = Listing.objects.create(
            owner=self.host, listing_type='roommate_needed',
            title='Review 2', description='D', location='L',
            price=200, status='pending_review',
        )
        self.active_listing = Listing.objects.create(
            owner=self.host, listing_type='roommate_needed',
            title='Already Active', description='D', location='L',
            price=300, status='active',
        )
        self.site = AdminSite()
        self.admin = ListingAdmin(Listing, self.site)

    def _make_admin_request(self):
        """Helper to create a mock admin request with message support."""
        from django.test import RequestFactory
        from django.contrib.messages.storage.fallback import FallbackStorage
        factory = RequestFactory()
        request = factory.post('/admin/')
        request.user = User.objects.create_superuser(
            username='admin', password='pw', email='a@a.com',
            role='property_owner', gender='male',
        )
        setattr(request, 'session', 'session')
        messages_storage = FallbackStorage(request)
        setattr(request, '_messages', messages_storage)
        return request

    def test_approve_pending_review_to_pending_payment(self):
        """Verify that the approve action transitions pending_review listings to pending_payment."""
        queryset = Listing.objects.filter(
            pk__in=[self.listing1.pk, self.listing2.pk, self.active_listing.pk]
        )
        request = self._make_admin_request()
        self.admin.approve_listings(request, queryset)

        self.listing1.refresh_from_db()
        self.listing2.refresh_from_db()
        self.active_listing.refresh_from_db()

        # Approved listings transition to pending_payment (not active)
        self.assertEqual(self.listing1.status, 'pending_payment')
        self.assertEqual(self.listing2.status, 'pending_payment')
        # The already-active listing should remain unaffected
        self.assertEqual(self.active_listing.status, 'active')

    def test_reject_pending_review_to_rejected(self):
        """Verify that the reject action transitions pending_review listings to rejected status."""
        queryset = Listing.objects.filter(
            pk__in=[self.listing1.pk, self.active_listing.pk]
        )
        request = self._make_admin_request()
        self.admin.reject_listings(request, queryset)

        self.listing1.refresh_from_db()
        self.active_listing.refresh_from_db()

        # Rejected listing transitions to 'rejected' (not 'closed')
        self.assertEqual(self.listing1.status, 'rejected')
        # The active listing should remain unaffected by the reject action
        self.assertEqual(self.active_listing.status, 'active')


class DeleteListingTests(TestCase):
    """Test suite for the listing deletion feature."""

    def setUp(self):
        self.client = Client()
        self.host = User.objects.create_user(
            username='delhost', password='pw', role='resident_host',
            gender='male', is_questionnaire_completed=True,
        )
        self.other_user = User.objects.create_user(
            username='otheruser', password='pw', role='resident_host',
            gender='male', is_questionnaire_completed=True,
        )
        self.listing = Listing.objects.create(
            owner=self.host,
            listing_type='roommate_needed',
            title='Delete Test Room',
            description='Desc',
            location='Riyadh',
            price=1500,
            status='pending_review',
        )

    def test_owner_can_delete_listing_without_requests(self):
        """Verify that the owner can delete a listing that has zero join requests."""
        self.client.login(username='delhost', password='pw')
        response = self.client.post(reverse('listings:delete', args=[self.listing.pk]))
        self.assertRedirects(response, reverse('listings:my_listings'))
        self.assertFalse(Listing.objects.filter(pk=self.listing.pk).exists())

    def test_cannot_delete_listing_with_requests(self):
        """Verify that deletion is blocked when the listing has any join requests."""
        from join_requests.models import JoinRequest
        seeker = User.objects.create_user(
            username='delseeker', password='pw', role='seeker',
            gender='male', is_questionnaire_completed=True,
        )
        JoinRequest.objects.create(seeker=seeker, listing=self.listing)

        self.client.login(username='delhost', password='pw')
        response = self.client.post(reverse('listings:delete', args=[self.listing.pk]))
        self.assertRedirects(response, reverse('listings:my_listings'))
        # Listing should still exist
        self.assertTrue(Listing.objects.filter(pk=self.listing.pk).exists())

    def test_other_user_cannot_delete_listing(self):
        """Verify that a non-owner cannot delete someone else's listing (returns 404)."""
        self.client.login(username='otheruser', password='pw')
        response = self.client.post(reverse('listings:delete', args=[self.listing.pk]))
        self.assertEqual(response.status_code, 404)

    def test_delete_requires_post(self):
        """Verify that GET on delete endpoint returns 405 (Method Not Allowed)."""
        self.client.login(username='delhost', password='pw')
        response = self.client.get(reverse('listings:delete', args=[self.listing.pk]))
        self.assertEqual(response.status_code, 405)
