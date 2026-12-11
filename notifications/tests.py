"""Read/unread functionality and ownership tests.

Run: python manage.py test notifications
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Notification


class NotificationViewsTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="gaslink_test_owner", password="test-password")
        self.other = User.objects.create_user(username="gaslink_test_other", password="test-password")
        self.mine = Notification.objects.create(
            user=self.owner, title="Welcome", message="This is a test."
        )
        self.not_mine = Notification.objects.create(
            user=self.other, title="Private", message="Another customer's message."
        )
        self.client.force_login(self.owner)

    def test_only_own_notifications_visible(self):
        response = self.client.get(reverse("notifications"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Welcome")
        self.assertNotContains(response, "Another customer's message.")

    def test_get_cannot_mark_read(self):
        response = self.client.get(reverse("notification_mark_read", args=[self.mine.pk]))
        self.assertEqual(response.status_code, 405)
        self.mine.refresh_from_db()
        self.assertFalse(self.mine.is_read)

    def test_mark_read(self):
        self.client.post(reverse("notification_mark_read", args=[self.mine.pk]))
        self.mine.refresh_from_db()
        self.assertTrue(self.mine.is_read)
        self.assertIsNotNone(self.mine.read_at)

    def test_cannot_change_someone_elses_notification(self):
        response = self.client.post(reverse("notification_mark_read", args=[self.not_mine.pk]))
        self.assertEqual(response.status_code, 404)
        self.not_mine.refresh_from_db()
        self.assertFalse(self.not_mine.is_read)

    def test_unread_count_endpoint(self):
        response = self.client.get(reverse("notification_status"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["unread_count"], 1)

    def test_mark_all_does_not_touch_other_users(self):
        self.client.post(reverse("notification_mark_all_read"))
        self.mine.refresh_from_db()
        self.not_mine.refresh_from_db()
        self.assertTrue(self.mine.is_read)
        self.assertFalse(self.not_mine.is_read)
