"""Email queue tests; never connect to the internet during tests."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from .email_service import queue_email_for_notification, send_one_queued_email
from .models import EmailDelivery, Notification


@override_settings(
    GASLINK_EMAIL_NOTIFICATIONS_ENABLED=True,
    DEFAULT_FROM_EMAIL="GasLink AI <verified@example.com>",
)
class EmailOutboxTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="email_outbox_user", password="test", email="customer@example.com"
        )
        self.notice = Notification.objects.create(
            user=self.user, kind=Notification.ORDER_CREATED,
            title="Order #15 received", message="Order #15 has been received."
        )

    def test_queue_is_idempotent(self):
        a = queue_email_for_notification(self.notice)
        b = queue_email_for_notification(self.notice)
        self.assertEqual(a.pk, b.pk)
        self.assertEqual(EmailDelivery.objects.count(), 1)
        self.assertEqual(a.status, EmailDelivery.PENDING)

    def test_general_notification_not_emailed(self):
        self.notice.kind = Notification.GENERAL
        self.notice.save(update_fields=["kind"])
        self.assertIsNone(queue_email_for_notification(self.notice))
        self.assertEqual(EmailDelivery.objects.count(), 0)

    def test_missing_address_skips_without_attempt(self):
        self.user.email = ""
        self.user.save(update_fields=["email"])
        q = queue_email_for_notification(self.notice)
        self.assertEqual(q.status, EmailDelivery.SKIPPED)
        with patch("notifications.email_service.send_mail") as mock_send:
            self.assertFalse(send_one_queued_email())
            mock_send.assert_not_called()

    @patch("notifications.email_service.send_mail", return_value=1)
    def test_worker_sends_once(self, mock_send):
        q = queue_email_for_notification(self.notice)
        self.assertTrue(send_one_queued_email())
        q.refresh_from_db()
        self.assertEqual(q.status, EmailDelivery.SENT)
        self.assertEqual(q.attempts, 1)
        self.assertIsNotNone(q.sent_at)
        mock_send.assert_called_once()
        self.assertFalse(send_one_queued_email())

    @patch("notifications.email_service.send_mail", side_effect=OSError("SMTP unavailable"))
    def test_worker_failure_does_not_raise(self, mock_send):
        q = queue_email_for_notification(self.notice)
        self.assertTrue(send_one_queued_email())
        q.refresh_from_db()
        self.assertEqual(q.status, EmailDelivery.FAILED)
        self.assertEqual(q.attempts, 1)
        self.assertIsNotNone(q.next_attempt_at)
        self.assertEqual(mock_send.call_count, 1)

    @override_settings(GASLINK_EMAIL_NOTIFICATIONS_ENABLED=False)
    def test_disabled_email_not_queued(self):
        self.assertIsNone(queue_email_for_notification(self.notice))
        self.assertEqual(EmailDelivery.objects.count(), 0)
