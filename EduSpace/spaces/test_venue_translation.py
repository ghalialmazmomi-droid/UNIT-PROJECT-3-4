from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils.translation import override

from .models import Space
from .venue_translation import refresh


@override_settings(SPACE_TRANSLATOR_URL="", SPACE_TRANSLATOR_SECRET="")
class TranslationTests(TestCase):
    def setUp(self):
        self.space = Space.objects.create(
            owner=User.objects.create_user("test_venue_owner"), name="التعلم الذاتي",
            description="تعليم ذاتي", city="Medina", address="Street", capacity=30,
            category="training", price_per_hour=150, name_translation="Self-Directed Learning",
            description_translation="Independent study",
        )

    @override_settings(SPACE_TRANSLATOR_URL="google")
    @patch("EduSpace.spaces.venue_translation.urlopen")
    def test_direct_google_translation(self, fetch):
        from io import BytesIO
        fetch.return_value = BytesIO(b'[[["New "],["description"]]]')
        with self.captureOnCommitCallbacks(execute=True):
            self.space.description = "وصف جديد"
            self.space.save()
        self.space.refresh_from_db()
        self.assertEqual(self.space.description_translation, "New description")
        self.assertEqual(self.space.name_translation, "Self-Directed Learning")
        self.assertIn("sl=ar&tl=en", fetch.call_args.args[0])
        self.assertTrue(refresh(self.space.pk))
        fetch.assert_called_once()

    def test_cards_search_and_detail_in_both_languages(self):
        for code, label in (("en", "Self-Directed Learning"), ("ar", "التعلم الذاتي")):
            self.client.post("/language/", {"language": code, "next": "/"})
            for path in ("/", "/spaces/?q=Independent", self.space.get_absolute_url()):
                self.assertContains(self.client.get(path), label)

    def test_only_edited_translation_is_invalidated(self):
        self.space.description = "وصف جديد"
        self.space.save(update_fields=["description"])
        self.space.refresh_from_db()
        self.assertEqual(self.space.description_translation, "")
        self.assertEqual(self.space.display_name, "Self-Directed Learning")
        self.assertEqual(self.space.display_description, "وصف جديد")

    @patch("EduSpace.spaces.venue_translation.translate")
    def test_publication_and_retries(self, service):
        with self.settings(SPACE_TRANSLATOR_URL="https://script.google.com/macros/s/example/exec",
                           SPACE_TRANSLATOR_SECRET="x"*32):
            self.space.layout = "Open floor"
            self.space.is_published = False
            self.space.save()
            refresh(self.space.pk)
            service.assert_not_called()
            service.side_effect = TimeoutError
            with self.captureOnCommitCallbacks(execute=True):
                self.space.is_published = True
                self.space.save()
            service.assert_called_once_with([{"text": "Open floor", "to": "ar"}])
            service.side_effect = None
            service.return_value = ["مساحة مفتوحة"]
            self.assertTrue(refresh(self.space.pk))
            self.assertTrue(refresh(self.space.pk))
            self.assertEqual(service.call_count, 2)
            self.space.refresh_from_db()
            with override("ar"):
                self.assertEqual(self.space.display_layout, "مساحة مفتوحة")
