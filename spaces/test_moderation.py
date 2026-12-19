from django.contrib.auth.models import Permission, User
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import Space


@override_settings(SPACE_TRANSLATOR_URL="")
class ModerationTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user("host")
        self.reviewer = User.objects.create_user("reviewer", is_staff=True)
        self.reviewer.user_permissions.add(Permission.objects.get(
            content_type__app_label="spaces", codename="change_space"))
        self.data = dict(name="Training Center", category="training", city="Medina",
                         description="Modern training room", address="North St",
                         capacity=30, price_per_hour="150.00", district="Al Iskan")
        self.space = Space.objects.create(owner=self.host, pending_approval=True,
                                          is_published=False, **self.data)
        self.queue = reverse("spaces:space_reviews")
        self.preview = reverse("spaces:review_space", args=[self.space.pk])
        self.decision = reverse("spaces:review_decision", args=[self.space.pk])
        self.edit = reverse("spaces:update", args=[self.space.pk])

    def test_permissions_and_post_only(self):
        self.assertEqual(self.client.get(self.queue).status_code, 302)
        for user in (self.host, User.objects.create_user("staff", is_staff=True)):
            self.client.force_login(user)
            self.assertNotContains(self.client.get("/"), self.queue)
            for path in (self.queue, self.preview):
                self.assertEqual(self.client.get(path).status_code, 403)
            self.assertEqual(self.client.post(self.decision, {"action":"approve"}).status_code, 403)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.get(self.decision).status_code, 405)
        self.assertEqual(self.client.post(self.decision, {"action":"bad"}).status_code, 400)
        secure = Client(enforce_csrf_checks=True)
        secure.force_login(self.reviewer)
        self.assertEqual(secure.post(self.decision, {"action":"approve"}).status_code, 403)

    def test_queue_and_preview(self):
        self.client.force_login(self.reviewer)
        for lang, label in (("en", "Admin dashboard"), ("ar", "لوحة الإدارة")):
            self.client.post("/language/", {"language": lang, "next": "/"})
            page = self.client.get(self.queue)
            self.assertContains(page, label)
            self.assertEqual(page.context["space_review_count"], 1)
            self.assertContains(page, self.preview)
            detail = self.client.get(self.preview)
            self.assertContains(detail, self.decision)
            self.assertNotContains(detail, "data-booking-hours")
            self.assertNotContains(detail, "images.unsplash.com")
            self.assertContains(detail, "North St")
        self.assertEqual(self.client.get(self.space.get_absolute_url()).status_code, 404)

    def test_reject_resubmit_and_publish(self):
        self.client.force_login(self.reviewer)
        for reason in ("   ", "x" * 501):
            self.client.post(self.decision, {"action":"reject", "reason":reason})
            self.space.refresh_from_db()
            self.assertTrue(self.space.pending_approval)
        reason = "أضف صورًا للمقاعد"
        self.client.post(self.decision, {"action":"reject", "reason":reason})
        self.space.refresh_from_db()
        self.assertFalse(self.space.pending_approval)
        self.assertFalse(self.space.is_published)
        self.assertEqual(self.client.post(self.decision, {"action":"approve"}).status_code, 404)
        self.client.force_login(self.host)
        self.assertContains(self.client.get("/owner/"), reason)
        edit = self.client.get(self.edit)
        self.assertContains(edit, reason)
        self.assertNotContains(edit, 'name="is_published"')
        post = self.client.post(self.edit, dict(self.data, is_published="on", description="Updated"))
        self.assertEqual(post.status_code, 302)
        self.space.refresh_from_db()
        self.assertTrue(self.space.pending_approval)
        self.assertFalse(self.space.is_published)
        self.assertFalse(self.space.rejection_reason)
        self.client.force_login(self.reviewer)
        self.assertContains(self.client.get(self.preview), "Updated")
        result = self.client.post(self.decision, {"action":"approve"}, follow=True)
        self.assertEqual(result.context["space_review_count"], 0)
        self.assertContains(result, "No spaces awaiting review")
        self.assertEqual(self.client.post(self.decision, {"action":"reject","reason":"late"}).status_code, 404)
        self.client.logout()
        self.assertContains(self.client.get(self.space.get_absolute_url()), "Updated")
