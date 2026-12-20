from datetime import date, time, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .forms import BookingForm
from ..bookings.models import Booking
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

    def test_city_filter_works_without_other_filters(self):
        response = self.client.get(reverse("spaces:list"), {"city": "الرياض"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "قاعة الإبداع")
        self.assertNotContains(response, "معمل التقنية")

    def test_city_dropdown_uses_added_cities(self):
        response = self.client.get(reverse("spaces:list"))
        self.assertContains(response, '<option value="الرياض"')
        self.assertContains(response, '<option value="جدة"')

    def test_homepage_city_filter_uses_added_cities(self):
        response = self.client.get(reverse("spaces:home"))
        self.assertContains(response, '<select id="homeCity"')
        self.assertContains(response, '<option value="الرياض"')
        self.assertContains(response, '<option value="جدة"')
        self.assertNotContains(response, '<input id="homeCity"')

    def test_city_filter_does_not_match_a_district_name(self):
        Space.objects.create(
            owner=User.objects.get(username="host"),
            name="قاعة حي الرياض",
            category=Space.Category.CLASSROOM,
            description="قاعة في جدة",
            city="جدة",
            district="الرياض",
            address="شارع المعرفة",
            capacity=18,
            price_per_hour="80.00",
        )
        response = self.client.get(reverse("spaces:list"), {"city": "الرياض"})
        self.assertContains(response, "قاعة الإبداع")
        self.assertNotContains(response, "قاعة حي الرياض")

    def test_equipment_options_come_from_published_spaces(self):
        response = self.client.get(reverse("spaces:list"))
        self.assertContains(response, 'value="سبورة"')
        self.assertContains(response, 'value="جهاز عرض"')

    def test_multiple_equipment_filters_can_be_selected(self):
        response = self.client.get(
            reverse("spaces:list"),
            {"amenities": ["سبورة", "جهاز عرض"]},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "قاعة الإبداع")
        self.assertNotContains(response, "معمل التقنية")

    def test_capacity_filter_uses_existing_capacity_options(self):
        response = self.client.get(reverse("spaces:list"))
        self.assertContains(response, 'value="10-12"')
        self.assertContains(response, 'value="21-30"')

    def test_capacity_filter_matches_selected_range(self):
        owner = User.objects.get(username="host")
        Space.objects.create(
            owner=owner,
            name="قاعة صغيرة للمجموعات",
            category=Space.Category.CLASSROOM,
            description="فصل بسعة أربعة عشر شخصًا",
            city="الرياض",
            address="شارع المعرفة",
            capacity=14,
            price_per_hour="80.00",
        )
        response = self.client.get(reverse("spaces:list"), {"capacity": "13-16"})
        self.assertContains(response, "قاعة صغيرة للمجموعات")
        self.assertNotContains(response, "قاعة الإبداع")
        self.assertNotContains(response, "معمل التقنية")

    def test_no_filters_shows_all_published_spaces(self):
        response = self.client.get(reverse("spaces:list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "قاعة الإبداع")
        self.assertContains(response, "معمل التقنية")

    def test_city_category_and_capacity_filters_combine(self):
        response = self.client.get(
            reverse("spaces:list"),
            {
                "city": "الرياض",
                "category": Space.Category.TRAINING,
                "capacity": "21-30",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "قاعة الإبداع")
        self.assertNotContains(response, "معمل التقنية")

    def test_availability_filter_excludes_spaces_booked_in_selected_range(self):
        owner = User.objects.get(username="host")
        space = Space.objects.get(name="قاعة الإبداع")
        Booking.objects.create(
            space=space,
            organizer=owner,
            date=date.today() + timedelta(days=3),
            start_time=time(10, 0),
            end_time=time(12, 0),
            attendees=8,
            activity=Booking.Activity.COURSE,
            status=Booking.Status.APPROVED,
        )

        response = self.client.get(
            reverse("spaces:list"),
            {
                "date": (date.today() + timedelta(days=3)).isoformat(),
                "start_time": "11:00",
                "end_time": "13:00",
            },
        )

        self.assertNotContains(response, "قاعة الإبداع")
        self.assertContains(response, "معمل التقنية")

    def test_invalid_availability_range_returns_no_spaces_and_an_error(self):
        response = self.client.get(
            reverse("spaces:list"),
            {
                "date": (date.today() + timedelta(days=3)).isoformat(),
                "start_time": "18:00",
                "end_time": "17:00",
            },
        )

        self.assertContains(response, "Choose a time from 8:00 AM")
        self.assertNotContains(response, "قاعة الإبداع")


# Confirm the detail timetable uses active database bookings for the selected date
class SpaceAvailabilityTests(TestCase):
    def test_detail_shows_available_confirmed_and_pending_periods(self):
        owner = User.objects.create_user(
            username="schedule-host", password="TestPassword!438"
        )
        space = Space.objects.create(
            owner=owner,
            name="قاعة الجدول",
            category=Space.Category.TRAINING,
            description="قاعة اختبار الجدول",
            city="الرياض",
            address="شارع الاختبار",
            capacity=20,
            price_per_hour="100.00",
        )
        selected_date = date.today() + timedelta(days=5)
        Booking.objects.create(
            space=space,
            organizer=owner,
            date=selected_date,
            start_time=time(10, 0),
            end_time=time(12, 0),
            attendees=8,
            activity=Booking.Activity.COURSE,
            status=Booking.Status.APPROVED,
        )
        Booking.objects.create(
            space=space,
            organizer=owner,
            date=selected_date,
            start_time=time(14, 0),
            end_time=time(15, 0),
            attendees=8,
            activity=Booking.Activity.WORKSHOP,
            status=Booking.Status.PENDING,
        )

        response = self.client.get(
            space.get_absolute_url(), {"date": selected_date.isoformat()}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["selected_date"], selected_date)
        schedule = response.context["schedule"]
        self.assertEqual(len(schedule), 5)
        self.assertEqual(
            (schedule[0]["start"], schedule[0]["end"]),
            (time(8), time(10)),
        )
        self.assertEqual(schedule[0]["kind"], "available")
        self.assertEqual(schedule[1]["kind"], "booked")
        self.assertEqual(
            (schedule[1]["start"], schedule[1]["end"]), (time(10), time(12))
        )
        self.assertEqual(schedule[3]["kind"], "pending")
        self.assertEqual(schedule[4]["kind"], "available")
        self.assertEqual(schedule[4]["end"], time(22))
        self.assertEqual(schedule[0]["hours"], [time(8), time(9), time(10)])
        self.assertContains(response, "data-booking-hours")
        self.assertLess(
            response.content.index(b"Choose a date and time"),
            response.content.index(b"About this space"),
        )

        organizer = User.objects.create_user(
            username="schedule-organizer", password="TestPassword!438"
        )
        self.client.force_login(organizer)
        booking_redirect = self.client.get(
            reverse("bookings:book", args=[space.pk]),
            {
                "date": selected_date.isoformat(),
                "start_time": "12:00",
                "end_time": "14:00",
            },
        )
        self.assertRedirects(
            booking_redirect,
            f"{reverse('spaces:detail', args=[space.pk])}?date={selected_date.isoformat()}",
        )

    def test_booking_form_rejects_times_with_minutes(self):
        owner = User.objects.create_user(
            username="hour-host", password="TestPassword!438"
        )
        space = Space.objects.create(
            owner=owner,
            name="قاعة الساعة",
            category=Space.Category.TRAINING,
            description="حجز بساعات كاملة",
            city="الرياض",
            address="شارع الاختبار",
            capacity=20,
            price_per_hour="100.00",
        )
        form = BookingForm(
            data={
                "date": (date.today() + timedelta(days=3)).isoformat(),
                "start_time": "08:30",
                "end_time": "10:00",
                "attendees": 8,
                "activity": Booking.Activity.COURSE,
                "notes": "",
            },
            space=space,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("Choose a full-hour start time.", form.errors["start_time"])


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
            "city": "Riyadh",
            "district": "",
            "address": "شارع الاختبار",
            "capacity": "10",
            "price_per_hour": "100.00",
            "photos-TOTAL_FORMS": "0",
            "photos-INITIAL_FORMS": "0",
            "photos-MIN_NUM_FORMS": "0",
            "photos-MAX_NUM_FORMS": "8",
        }

        with patch(
            "EduSpace.spaces.views.SpacePhotoFormSet.save",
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
        from ..bookings.models import Booking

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
            if language == "ar":
                spaces_page = self.client.get("/spaces/")
                self.assertContains(spaces_page, "كل المدن")
                self.assertContains(spaces_page, "أي سعة")
                self.assertContains(spaces_page, "اختر التاريخ والوقت")
            else:
                spaces_page = self.client.get("/spaces/")
                self.assertContains(spaces_page, "All cities")
                self.assertContains(spaces_page, "Any capacity")
                self.assertContains(spaces_page, "Choose a date and time")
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
            self.assertRedirects(
                self.client.get(self.space.get_absolute_url() + "book/"),
                self.space.get_absolute_url(),
            )
            check(
                [
                    "/my-bookings/",
                    "/my-payments/",
                    f"/bookings/{booking.pk}/checkout/",
                ]
            )

    def test_booking_clock_and_host_check_in(self):
        from ..payments.models import Payment
        from ..bookings.models import BookingCheckIn
        from .views import booking_window

        booking = Booking.objects.get(status="approved")
        payment = Payment.objects.create(booking=booking, amount=1080, status="paid")
        start, end = booking_window(booking)
        detail = reverse("bookings:booking_detail", args=[booking.pk])
        clock = reverse("bookings:booking_clock", args=[booking.pk])
        confirm = reverse("bookings:booking_check_in", args=[booking.pk])
        self.client.force_login(booking.organizer)
        self.assertContains(self.client.get("/my-bookings/"), f'href="{detail}"', count=2)
        for language, label in (("ar", "تفاصيل الحجز"), ("en", "Booking details")):
            self.client.post("/language/", {"language": language, "next": "/"})
            response = self.client.get(detail)
            self.assertContains(response, label)
            self.assertContains(response, "clock-data")
            self.assertNotContains(response, "data-booking-hours")
        self.assertContains(self.client.get(booking.space.get_absolute_url()), "data-booking-hours")
        self.assertIsNone(self.client.get(clock).json()["entered"])
        self.assertEqual(self.client.post(confirm).status_code, 404)
        self.client.force_login(booking.space.owner)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.get(clock).status_code, 404)
        self.assertEqual(self.client.get(confirm).status_code, 405)
        with patch("EduSpace.spaces.views.timezone.now") as now:
            for now.return_value in (start - timedelta(seconds=1), end):
                self.client.post(confirm)
                self.assertFalse(BookingCheckIn.objects.exists())
            arrived = start + timedelta(minutes=5)
            now.return_value = arrived
            payment.status = "unpaid"
            payment.save()
            self.client.post(confirm)
            self.assertFalse(BookingCheckIn.objects.exists())
            payment.status = "paid"
            payment.save()
            self.assertContains(self.client.get("/owner/bookings/"), confirm)
            self.client.post(confirm)
            now.return_value = arrived + timedelta(minutes=2)
            self.client.post(confirm)
            self.assertEqual(BookingCheckIn.objects.get().entered_at, arrived)
        self.client.force_login(booking.organizer)
        self.assertTrue(self.client.get(clock).json()["entered"])
        self.assertContains(self.client.get(detail), arrived.strftime("%H:%M:%S"))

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
                    "city": "Medina",
                    "address": "Street",
                    "capacity": 10,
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
            self.assertTrue(space.pending_approval)
            self.assertFalse(space.is_published)
            space.pending_approval = False
            space.is_published = True
            space.save()
            detail = self.client.get(space.get_absolute_url())
            self.assertContains(detail, space.cover_image.url)
            self.assertContains(detail, space.photos.get().image.url)
