"""Cache the other language for each published field, never replacing the source."""
import json
import logging
import re
from urllib.request import Request, urlopen

from django.db import transaction
from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils.translation import get_language

from .models import Space

FIELDS = ("name", "description", "layout", "amenities")
log = logging.getLogger(__name__)


def target(text):
    return "en" if re.search(r"[\u0621-\u064a\u0671-\u06d3]", text) else "ar"


def display(space, field):
    text = getattr(space, field)
    if (get_language() or "en").split("-")[0] == target(text):
        return getattr(space, field + "_translation") or text
    return text


def configured():
    return bool(re.fullmatch(r"https://script\.google\.com/macros/s/[\w-]+/exec",
                             settings.SPACE_TRANSLATOR_URL)
                and len(settings.SPACE_TRANSLATOR_SECRET) >= 32)


def translate(items):
    payload = {"secret": settings.SPACE_TRANSLATOR_SECRET, "items": items}
    request = Request(settings.SPACE_TRANSLATOR_URL,
                      data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=8) as response:
        results = json.load(response)["results"]
    if not isinstance(results, list) or len(results) != len(items) or not all(
        isinstance(v, str) and v.strip() for v in results
    ):
        raise ValueError("Invalid translation response")
    return results


def refresh(pk):
    if not configured():
        return False
    space = Space.objects.filter(pk=pk, is_published=True).first()
    if not space:
        return True
    missing = {f: getattr(space, f) for f in FIELDS
               if getattr(space, f).strip() and not getattr(space, f + "_translation")}
    if not missing:
        return True
    try:
        items = [{"text": text, "to": target(text)} for text in missing.values()]
        values = translate(items)
        for field, value in zip(missing, values):
            dest = field + "_translation"
            # Do not overwrite newer edits or an administrator's corrections.
            Space.objects.filter(pk=pk, is_published=True,
                                 **{field: missing[field], dest: ""}).update(**{dest: value})
        return True
    except Exception as error:
        log.warning("Space %s translation deferred (%s)", pk, type(error).__name__)
        return False


@receiver(post_save, sender=Space)
def schedule(sender, instance, raw, **kwargs):
    if not raw and instance.is_published and configured():
        transaction.on_commit(lambda pk=instance.pk: refresh(pk), robust=True)
