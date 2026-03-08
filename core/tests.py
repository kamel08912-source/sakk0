"""
Core Application Test Suite.

Covers the following areas:
- Report model: creation, default status, string representation.
- Report admin actions: mark_reviewed, mark_dismissed.
- Notification model: creation, default is_read, ordering.
- Notification view: list and mark-as-read behavior.
- Notification context processor: unread count in template context.
"""

from django.test import TestCase, Client
from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.urls import reverse
from .models import Report, Notification
from .admin import ReportAdmin

User = get_user_model()


class ReportModelTests(TestCase):
    """Test suite for the Report model."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='reported_user', password='pw',
            role='seeker', gender='male',
            is_questionnaire_completed=True,
        )

    def test_report_creation(self):
        """Verify that a Report can be created with all required fields."""
        report = Report.objects.create(
            reported_user=self.user,
            report_type='auto_contact_violation',
            reason='Attempted to share phone number in chat.',
            blocked_content='رقمي 0551234567',
        )
        self.assertEqual(report.reported_user, self.user)
        self.assertEqual(report.report_type, 'auto_contact_violation')
        self.assertIn('0551234567', report.blocked_content)

    def test_default_status_is_pending(self):
        """Verify that the default status for a new report is 'pending'."""
        report = Report.objects.create(
            reported_user=self.user,
            report_type='inappropriate_content',
            reason='Test reason',
        )
        self.assertEqual(report.status, 'pending')

    def test_string_representation(self):
        """Verify that __str__ returns the expected format."""
        report = Report.objects.create(
            reported_user=self.user,
            report_type='auto_contact_violation',
            reason='Test',
        )
        expected = f"بلاغ ضد {self.user.username} - مخالفة مشاركة بيانات تواصل"
        self.assertEqual(str(report), expected)

    def test_blocked_content_defaults_to_empty(self):
        """Verify that blocked_content defaults to empty string when not provided."""
        report = Report.objects.create(
            reported_user=self.user,
            report_type='harassment',
            reason='Harassment report',
        )
        self.assertEqual(report.blocked_content, '')

    def test_ordering_newest_first(self):
        """Verify that reports are ordered by newest first (descending created_at)."""
        r1 = Report.objects.create(
            reported_user=self.user,
            report_type='other',
            reason='First report',
        )
        r2 = Report.objects.create(
            reported_user=self.user,
            report_type='other',
            reason='Second report',
        )
        reports = list(Report.objects.all())
        self.assertEqual(reports[0].pk, r2.pk)
        self.assertEqual(reports[1].pk, r1.pk)


class ReportAdminTests(TestCase):
    """Test suite for the Report admin actions."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='admin_reported', password='pw',
            role='seeker', gender='female',
            is_questionnaire_completed=True,
        )
        self.report1 = Report.objects.create(
            reported_user=self.user,
            report_type='auto_contact_violation',
            reason='Auto report 1',
        )
        self.report2 = Report.objects.create(
            reported_user=self.user,
            report_type='inappropriate_content',
            reason='Manual report',
        )
        self.site = AdminSite()
        self.admin = ReportAdmin(Report, self.site)

    def _make_admin_request(self):
        """Helper to create a mock admin request with message support."""
        from django.test import RequestFactory
        from django.contrib.messages.storage.fallback import FallbackStorage
        factory = RequestFactory()
        request = factory.post('/admin/')
        request.user = User.objects.create_superuser(
            username='superadmin', password='pw', email='sa@test.com',
            role='property_owner', gender='male',
        )
        setattr(request, 'session', 'session')
        messages_storage = FallbackStorage(request)
        setattr(request, '_messages', messages_storage)
        return request

    def test_mark_reviewed_action(self):
        """Verify that the mark_reviewed action transitions reports to 'reviewed' status."""
        queryset = Report.objects.filter(pk=self.report1.pk)
        request = self._make_admin_request()
        self.admin.mark_reviewed(request, queryset)

        self.report1.refresh_from_db()
        self.assertEqual(self.report1.status, 'reviewed')

        # report2 should remain unchanged
        self.report2.refresh_from_db()
        self.assertEqual(self.report2.status, 'pending')

    def test_mark_dismissed_action(self):
        """Verify that the mark_dismissed action transitions reports to 'dismissed' status."""
        queryset = Report.objects.filter(pk__in=[self.report1.pk, self.report2.pk])
        request = self._make_admin_request()
        self.admin.mark_dismissed(request, queryset)

        self.report1.refresh_from_db()
        self.report2.refresh_from_db()
        self.assertEqual(self.report1.status, 'dismissed')
        self.assertEqual(self.report2.status, 'dismissed')


class NotificationModelTests(TestCase):
    """Test suite for the Notification model."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='notif_user', password='pw',
            role='seeker', gender='male',
            is_questionnaire_completed=True,
        )

    def test_notification_creation(self):
        """Verify that a Notification can be created with required fields."""
        notif = Notification.objects.create(
            recipient=self.user,
            notification_type='request_accepted',
            message='تم قبول طلبك.',
        )
        self.assertEqual(notif.recipient, self.user)
        self.assertEqual(notif.notification_type, 'request_accepted')
        self.assertFalse(notif.is_read)

    def test_default_is_read_false(self):
        """Verify that new notifications default to unread."""
        notif = Notification.objects.create(
            recipient=self.user,
            notification_type='request_rejected',
            message='تم رفض طلبك.',
        )
        self.assertFalse(notif.is_read)

    def test_ordering_newest_first(self):
        """Verify that notifications are ordered by newest first."""
        n1 = Notification.objects.create(
            recipient=self.user,
            notification_type='request_accepted',
            message='First',
        )
        n2 = Notification.objects.create(
            recipient=self.user,
            notification_type='request_rejected',
            message='Second',
        )
        notifications = list(Notification.objects.filter(recipient=self.user))
        self.assertEqual(notifications[0].pk, n2.pk)
        self.assertEqual(notifications[1].pk, n1.pk)


class NotificationViewTests(TestCase):
    """Test suite for the notifications list view and mark-as-read behavior."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username='notif_view_user', password='pw',
            role='seeker', gender='male',
            is_questionnaire_completed=True,
        )
        self.notif1 = Notification.objects.create(
            recipient=self.user,
            notification_type='request_accepted',
            message='تم قبول طلبك للإعلان "غرفة اختبار".',
        )
        self.notif2 = Notification.objects.create(
            recipient=self.user,
            notification_type='listing_rejected',
            message='تم رفض إعلانك.',
        )

    def test_notifications_page_renders(self):
        """Verify that the notifications page renders successfully."""
        self.client.login(username='notif_view_user', password='pw')
        response = self.client.get(reverse('core:notifications'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/notifications.html')
        self.assertEqual(len(response.context['notifications']), 2)

    def test_visiting_marks_as_read(self):
        """Verify that visiting the notifications page marks all unread as read."""
        self.client.login(username='notif_view_user', password='pw')

        # Both notifications start unread
        self.assertFalse(self.notif1.is_read)
        self.assertFalse(self.notif2.is_read)

        self.client.get(reverse('core:notifications'))

        self.notif1.refresh_from_db()
        self.notif2.refresh_from_db()
        self.assertTrue(self.notif1.is_read)
        self.assertTrue(self.notif2.is_read)

    def test_unread_count_in_context(self):
        """Verify that the unread notification count appears in template context."""
        self.client.login(username='notif_view_user', password='pw')

        # Before visiting notifications page, count should be 2
        response = self.client.get(reverse('core:landing'), follow=True)
        self.assertEqual(response.context['unread_notifications_count'], 2)

        # After visiting, count should be 0
        self.client.get(reverse('core:notifications'))
        response = self.client.get(reverse('core:landing'), follow=True)
        self.assertEqual(response.context['unread_notifications_count'], 0)
