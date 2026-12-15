from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Space


# Test text search and combined filters
class SpaceSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        owner = User.objects.create_user(username="host", password="TestPassword!438")
        Space.objects.create(
            owner=owner,
            name="قاعة الإبداع",
            category=Space.Category.TRAINING,
            description="قاعة للدورات التدريبية",
            city="الرياض",
            district="النرجس",
            address="شارع المعرفة",
            capacity=24,
            amenities="سبورة، جهاز عرض",
            price_per_hour="120.00",
        )
        Space.objects.create(
            owner=owner,
            name="معمل التقنية",
            category=Space.Category.LAB,
            description="أجهزة حاسب حديثة",
            city="جدة",
            district="الصفا",
            address="طريق العلم",
            capacity=12,
            amenities="حاسب، إنترنت",
            price_per_hour="90.00",
        )

    def test_q_search_matches_multiple_text_fields(self):
        response = self.client.get(reverse("spaces:list"), {"q": "جهاز عرض"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "قاعة الإبداع")
        self.assertNotContains(response, "معمل التقنية")

    def test_city_category_and_capacity_filters_combine(self):
        response = self.client.get(
            reverse("spaces:list"),
            {
                "city": "الرياض",
                "category": Space.Category.TRAINING,
                "capacity": "20",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "قاعة الإبداع")
        self.assertNotContains(response, "معمل التقنية")


# Verify that a gallery save failure rolls back venue creation
class SpaceTransactionTests(TestCase):
    def test_space_rolls_back_if_gallery_save_fails(self):
        owner = User.objects.create_user(
            username="transaction-host", password="TestPassword!438"
        )
        self.client.force_login(owner)
        data = {
            "name": "قاعة مؤقتة",
            "category": Space.Category.TRAINING,
            "description": "مكان تجريبي",
            "city": "الرياض",
            "district": "",
            "address": "شارع الاختبار",
            "capacity": "10",
            "amenities": "",
            "price_per_hour": "100.00",
            "photos-TOTAL_FORMS": "0",
            "photos-INITIAL_FORMS": "0",
            "photos-MIN_NUM_FORMS": "0",
            "photos-MAX_NUM_FORMS": "8",
        }

        with patch(
            "spaces.views.SpacePhotoFormSet.save",
            side_effect=RuntimeError("gallery save failed"),
        ):
            with self.assertRaises(RuntimeError):
                self.client.post(reverse("spaces:create"), data)

        self.assertFalse(Space.objects.filter(name="قاعة مؤقتة").exists())


# Test both languages and image uploads
class IntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.core.management import call_command
        from io import StringIO

        call_command("seed_demo_data", stdout=StringIO())
        cls.space = Space.objects.first()

    def test_pages_in_both_languages(self):
        from .models import Booking

        for language in ("en", "ar"):
            self.client.logout()
            self.client.post("/language/", {"language": language, "next": "/"})

            def check(paths):
                for path in paths:
                    response = self.client.get(path)
                    self.assertEqual(response.status_code, 200, path)
                    self.assertContains(response, f'lang="{language}"')

            check(
                [
                    "/",
                    "/spaces/",
                    self.space.get_absolute_url(),
                    "/accounts/signup/",
                    "/accounts/login/",
                ]
            )
            self.client.force_login(self.space.owner)
            check(
                [
                    "/owner/",
                    "/owner/bookings/",
                    "/owner/payments/",
                    "/owner/refunds/",
                    "/spaces/add/",
                    self.space.get_absolute_url() + "edit/",
                    self.space.get_absolute_url() + "delete/",
                ]
            )
            self.client.logout()
            self.client.force_login(User.objects.get(username="demo_trainer"))
            self.client.post("/language/", {"language": language, "next": "/"})
            booking = Booking.objects.get(status="pending")
            check(
                [
                    "/my-bookings/",
                    "/my-payments/",
                    self.space.get_absolute_url() + "book/",
                    f"/bookings/{booking.pk}/checkout/",
                ]
            )

    def test_upload_and_display(self):
        from tempfile import TemporaryDirectory
        from django.core.files.uploadedfile import SimpleUploadedFile
        from io import BytesIO
        from PIL import Image

        stream = BytesIO()
        Image.new("RGB", (8, 8)).save(stream, "PNG")
        self.client.force_login(self.space.owner)
        with TemporaryDirectory() as media, self.settings(MEDIA_ROOT=media):
            response = self.client.post(
                "/spaces/add/",
                {
                    "name": "Upload test",
                    "description": "Class",
                    "category": "lab",
                    "city": "City",
                    "address": "Street",
                    "capacity": 5,
                    "price_per_hour": 50,
                    "is_published": "on",
                    "cover_image": SimpleUploadedFile(
                        "cover.png", stream.getvalue(), "image/png"
                    ),
                    "photos-TOTAL_FORMS": 1,
                    "photos-INITIAL_FORMS": 0,
                    "photos-0-sort_order": 1,
                    "photos-0-image": SimpleUploadedFile(
                        "gallery.png", stream.getvalue(), "image/png"
                    ),
                },
            )
            self.assertEqual(response.status_code, 302)
            space = Space.objects.get(name="Upload test")
            detail = self.client.get(space.get_absolute_url())
            self.assertContains(detail, space.cover_image.url)
            self.assertContains(detail, space.photos.get().image.url)
