"""
Messaging Application Test Suite.

Covers the following areas:
- Thread list view: Verifies that participants can view their conversations.
- Thread detail view: Tests access control and message submission.
- Contact Guard utility: Validates detection of phone numbers, email
  addresses, and external URLs.
- Contact Guard integration: Verifies that messages with contact info are
  BLOCKED entirely (not sent), a warning is shown, and an auto-report is created.
"""

from django.test import TestCase
from django.urls import reverse
from accounts.models import CustomUser
from listings.models import Listing
from profiles.models import LifestyleQuestionnaire
from .models import Thread, Message
from .utils import apply_contact_guard


class MessagingTests(TestCase):
    """Core test cases for the messaging functionality."""

    def setUp(self):
        # Create test users
        self.host = CustomUser.objects.create_user(
            username='host', email='host@test.com', password='password123',
            role='resident_host', is_questionnaire_completed=True, gender='male',
        )
        self.seeker1 = CustomUser.objects.create_user(
            username='seeker1', email='seeker1@test.com', password='password123',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )
        self.seeker2 = CustomUser.objects.create_user(
            username='seeker2', email='seeker2@test.com', password='password123',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )

        # Create an active listing
        self.listing = Listing.objects.create(
            owner=self.host,
            title='Shared Apartment',
            description='Nice place',
            listing_type='roommate_needed',
            capacity=3,
            price=1500,
            location='Jeddah',
            status='active',
        )

        # Create a thread manually (in production, threads are created when a listing reaches full capacity)
        self.thread = Thread.objects.create(listing=self.listing)
        self.thread.participants.add(self.host, self.seeker1)

    def test_thread_list_view(self):
        """A participant can view their list of conversation threads."""
        self.client.login(username='seeker1', password='password123')
        response = self.client.get(reverse('messaging:thread_list'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'messaging/thread_list.html')
        self.assertContains(response, 'Shared Apartment')

    def test_unauthorized_user_cannot_view_thread(self):
        """A non-participant is denied access to a conversation thread."""
        self.client.login(username='seeker2', password='password123')
        response = self.client.get(
            reverse('messaging:thread_detail', args=[self.thread.pk])
        )
        self.assertRedirects(response, reverse('messaging:thread_list'))

    def test_participant_can_view_and_send_messages(self):
        """A participant can view the thread and submit messages."""
        self.client.login(username='seeker1', password='password123')
        url = reverse('messaging:thread_detail', args=[self.thread.pk])

        # GET
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'messaging/thread_detail.html')

        # POST message
        response = self.client.post(url, {'content': 'Hello roommates!'})
        self.assertRedirects(response, url)

        self.assertTrue(
            Message.objects.filter(
                thread=self.thread, sender=self.seeker1,
                content='Hello roommates!',
            ).exists()
        )


class ContactGuardTests(TestCase):
    """Test cases for the Contact Masking Filter."""

    def test_saudi_phone_masked(self):
        """Saudi mobile phone numbers are masked."""
        text = 'تواصل معي على 0551234567'
        result = apply_contact_guard(text)
        self.assertNotIn('0551234567', result)
        self.assertIn('[رقم محجوب]', result)

    def test_saudi_phone_with_code_masked(self):
        """Saudi numbers with the country code prefix are masked."""
        text = 'رقمي +966551234567'
        result = apply_contact_guard(text)
        self.assertNotIn('+966551234567', result)
        self.assertIn('[رقم محجوب]', result)

    def test_email_masked(self):
        """Email addresses are masked."""
        text = 'راسلني على user@example.com'
        result = apply_contact_guard(text)
        self.assertNotIn('user@example.com', result)
        self.assertIn('[بريد محجوب]', result)

    def test_url_masked(self):
        """External URLs with https scheme are masked."""
        text = 'زر موقعي https://example.com/page'
        result = apply_contact_guard(text)
        self.assertNotIn('https://example.com', result)
        self.assertIn('[رابط محجوب]', result)

    def test_www_url_masked(self):
        """URLs with www prefix are masked."""
        text = 'شوف www.google.com'
        result = apply_contact_guard(text)
        self.assertNotIn('www.google.com', result)
        self.assertIn('[رابط محجوب]', result)

    def test_normal_text_unchanged(self):
        """Plain text without contact information remains unchanged."""
        text = 'مرحباً، كيف حالكم؟'
        result = apply_contact_guard(text)
        self.assertEqual(result, text)

    def test_empty_text(self):
        """Empty or None input is returned as-is."""
        self.assertEqual(apply_contact_guard(''), '')
        self.assertIsNone(apply_contact_guard(None))

    def test_contact_guard_blocks_message_and_creates_report(self):
        """Messages containing contact info are BLOCKED entirely and an auto-report is created."""
        from core.models import Report

        host = CustomUser.objects.create_user(
            username='guardhost', email='gh@test.com', password='pw',
            role='resident_host', is_questionnaire_completed=True, gender='male',
        )
        seeker = CustomUser.objects.create_user(
            username='guardseeker', email='gs@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )

        listing = Listing.objects.create(
            owner=host, title='Guard Test', description='D', location='L',
            listing_type='roommate_needed', price=1000, status='active',
        )
        thread = Thread.objects.create(listing=listing)
        thread.participants.add(host, seeker)

        self.client.login(username='guardseeker', password='pw')
        url = reverse('messaging:thread_detail', args=[thread.pk])

        # Attempt to send a message containing a phone number
        response = self.client.post(url, {'content': 'رقمي 0551234567 تواصل معي'})

        # The message should NOT be created at all (blocked, not masked)
        self.assertFalse(
            Message.objects.filter(thread=thread, sender=seeker).exists()
        )

        # An auto-report should be created for admin review
        self.assertTrue(
            Report.objects.filter(
                reported_user=seeker,
                report_type='auto_contact_violation',
            ).exists()
        )

        # The blocked content should be stored in the report
        report = Report.objects.get(reported_user=seeker)
        self.assertIn('0551234567', report.blocked_content)

    def test_clean_message_sent_normally(self):
        """Messages without contact info are sent normally (no blocking, no report)."""
        from core.models import Report

        host = CustomUser.objects.create_user(
            username='cleanhost', email='ch@test.com', password='pw',
            role='resident_host', is_questionnaire_completed=True, gender='male',
        )
        seeker = CustomUser.objects.create_user(
            username='cleanseeker', email='cs@test.com', password='pw',
            role='seeker', is_questionnaire_completed=True, gender='male',
        )

        listing = Listing.objects.create(
            owner=host, title='Clean Test', description='D', location='L',
            listing_type='roommate_needed', price=1000, status='active',
        )
        thread = Thread.objects.create(listing=listing)
        thread.participants.add(host, seeker)

        self.client.login(username='cleanseeker', password='pw')
        url = reverse('messaging:thread_detail', args=[thread.pk])

        # Send a clean message
        self.client.post(url, {'content': 'مرحباً، كيف حالك؟'})

        # The message should be created normally
        self.assertTrue(
            Message.objects.filter(
                thread=thread, sender=seeker, content='مرحباً، كيف حالك؟'
            ).exists()
        )

        # No report should be created
        self.assertFalse(Report.objects.filter(reported_user=seeker).exists())
