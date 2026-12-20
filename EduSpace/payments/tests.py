from datetime import date, time, timedelta
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from ..bookings.models import Booking
from ..spaces.models import Space
from .models import Payment, RefundRequest


@override_settings(MOYASAR_SECRET_KEY="test", MOYASAR_PUBLISHABLE_KEY="test",
                   SPACE_TRANSLATOR_URL="")
class PaymentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.host = User.objects.create_user(username="host")
        cls.guest = User.objects.create_user(username="guest")
        space = Space.objects.create(
            owner=cls.host, name="Lab", category="lab", price_per_hour=100,
            city="Riyadh", address="Test", description="Training", capacity=10,
        )
        cls.booking = Booking.objects.create(
            space=space, organizer=cls.guest, date=date.today() + timedelta(days=2),
            start_time=time(9), end_time=time(10), activity="course", attendees=5,
        )
        cls.payment = Payment.objects.create(booking=cls.booking, amount=100)

    def setUp(self):
        self.client.force_login(self.guest)

    def test_pages_and_existing_checkout_url(self):
        url = reverse("payments:payment_checkout", args=[self.booking.pk])
        self.assertEqual(url, f"/bookings/{self.booking.pk}/checkout/")
        self.assertTemplateUsed(self.client.get(url), "payments/payment_checkout.html")
        self.assertEqual(self.client.get("/my-payments/").status_code, 200)
        self.client.force_login(self.host)
        for path in ["/owner/payments/", "/owner/refunds/", f"/payments/{self.payment.pk}/"]:
            self.assertEqual(self.client.get(path).status_code, 200)

    def test_unrelated_user_cannot_open_receipt(self):
        self.client.force_login(User.objects.create_user(username="other"))
        self.assertRedirects(self.client.get(f"/payments/{self.payment.pk}/"), "/my-bookings/")

    @patch("EduSpace.payments.views.fetch_moyasar_payment")
    def test_callback_checks_metadata_and_handles_repeat(self, fetch):
        ref = str(uuid4())
        url = f"/bookings/{self.booking.pk}/moyasar-return/?id={ref}"
        metadata = {
            "eduspace_payment_id": str(self.payment.pk),
            "eduspace_booking_id": "wrong",
            "eduspace_user_id": str(self.guest.pk),
        }
        fetch.return_value = dict(id=ref, amount=10000, currency="SAR",
                                  status="paid", metadata=metadata)
        self.client.get(url)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.UNPAID)
        metadata["eduspace_booking_id"] = str(self.booking.pk)
        self.client.get(url)
        self.client.get(url)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PAID)
        self.assertEqual(self.payment.transaction_reference, ref)
        self.assertEqual(self.payment.attempts.count(), 1)

    @patch("EduSpace.payments.views.refund_moyasar_payment")
    def test_only_host_can_approve_refund_once(self, refund):
        ref = str(uuid4())
        self.payment.transaction_reference = ref
        self.payment.status = Payment.Status.PAID
        self.payment.save()
        self.client.post(f"/payments/{self.payment.pk}/refund/",
                         {"amount": "20", "reason": "Schedule change"})
        request = self.payment.refund_requests.get()
        url = f"/owner/refunds/{request.pk}/decision/"
        self.assertEqual(self.client.post(url, {"action": "approve"}).status_code, 404)
        refund.assert_not_called()
        self.client.force_login(self.host)
        refund.return_value = {"refunded": 2000}
        self.client.post(url, {"action": "approve"})
        self.client.post(url, {"action": "approve"})
        refund.assert_called_once_with(ref, 2000, 2000)
        request.refresh_from_db()
        self.payment.refresh_from_db()
        self.assertEqual(request.status, RefundRequest.Status.APPROVED)
        self.assertEqual(self.payment.status, Payment.Status.PARTIAL)
        self.assertEqual(self.payment.remaining_refundable, 80)

    @override_settings(MOYASAR_PUBLISHABLE_KEY="pk_test_demo", MOYASAR_SECRET_KEY="sk_test_demo")
    @patch("EduSpace.payments.views.refund_moyasar_payment")
    def test_demo_acceptance_closes_request_without_moving_money(self, gateway):
        self.payment.status = Payment.Status.PAID
        self.payment.transaction_reference = str(uuid4())
        self.payment.save()
        refund = RefundRequest.objects.create(
            payment=self.payment, requested_by=self.guest, amount=80, reason="Demo reason"
        )
        url = reverse("payments:refund_decision", args=[refund.pk])
        self.assertEqual(self.client.post(url, {"action": "approve"}).status_code, 404)
        self.client.force_login(self.host)
        self.client.post("/language/", {"language": "ar", "next": "/"})
        self.assertContains(self.client.get("/owner/refunds/"), "قبول الطلب")
        response = self.client.post(url, {"action": "approve", "note": "Reviewed"}, follow=True)
        self.assertContains(response, "تم قبول الطلب")
        self.assertNotContains(response, "Demo reason")
        self.client.post(url, {"action": "approve"})
        self.assertNotContains(self.client.get("/owner/refunds/"), "Demo reason")
        refund.refresh_from_db()
        self.payment.refresh_from_db()
        self.assertEqual(refund.status, RefundRequest.Status.ACCEPTED)
        self.assertEqual(refund.host_note, "Reviewed")
        self.assertIsNotNone(refund.processed_at)
        self.assertEqual(self.payment.status, Payment.Status.PAID)
        self.assertEqual(self.payment.refunded_amount, 0)
        self.client.force_login(self.guest)
        self.client.post("/language/", {"language": "ar", "next": "/"})
        receipt = self.client.get(reverse("payments:payment_detail", args=[self.payment.pk]))
        self.assertContains(receipt, "مقبول (تجريبي)")
        self.assertNotContains(receipt, 'id="refundAmount"')
        gateway.assert_not_called()
