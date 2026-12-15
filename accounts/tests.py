from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


# Test incomplete and successful registration
class SignupTests(TestCase):
    def test_incomplete_signup_does_not_create_user(self):
        response = self.client.post(
            reverse("accounts:signup"),
            {
                "username": "incomplete",
                "password1": "GoodPassword!438",
                "password2": "GoodPassword!438",
                "first_name": "",
                "last_name": "User",
                "email": "incomplete@example.com",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="incomplete").exists())

    def test_complete_signup_creates_hashed_password_and_session(self):
        response = self.client.post(
            reverse("accounts:signup"),
            {
                "username": "complete",
                "password1": "GoodPassword!438",
                "password2": "GoodPassword!438",
                "first_name": "Complete",
                "last_name": "User",
                "email": "complete@example.com",
            },
        )

        user = User.objects.get(username="complete")
        self.assertEqual(response.status_code, 302)
        self.assertNotEqual(user.password, "GoodPassword!438")
        self.assertTrue(user.check_password("GoodPassword!438"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
