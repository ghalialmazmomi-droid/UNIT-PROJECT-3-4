import json
import re

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .forms import SpaceForm


class DistrictLabelTests(TestCase):
    def test_editor_localizes_districts_without_changing_values(self):
        self.client.force_login(User.objects.create_user("test-district-owner"))
        for lang in ("ar", "en"):
            self.client.post("/language/", {"language": lang, "next": "/"})
            page = self.client.get(reverse("spaces:create"))
            html = page.content.decode()
            self.assertContains(page, "العنوان (العنوان الوطني)" if lang == "ar" else "Address (National Address)")
            if lang == "ar":
                self.assertNotIn("neighborhood", html)
                self.assertIn("اكتب اسم الحي", html)
            data = json.loads(re.search(r'<script id="district-options"[^>]*>(.*?)</script>', html)[1])
            for city, names in SpaceForm.CITY_DISTRICTS.items():
                self.assertEqual([row[0] for row in data[city]], list(names))
                for value, label in data[city]:
                    self.assertEqual(value == label, lang == "en")
            self.assertEqual(dict(data["Medina"])["Al Iskan"], "الإسكان" if lang == "ar" else "Al Iskan")
