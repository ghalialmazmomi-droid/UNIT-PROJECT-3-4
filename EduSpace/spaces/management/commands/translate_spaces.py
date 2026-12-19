from django.core.management.base import BaseCommand, CommandError
from EduSpace.spaces.models import Space
from EduSpace.spaces.venue_translation import configured, refresh


class Command(BaseCommand):
    help = "Translate missing fields on published spaces. Repeat to retry failed requests."

    def add_arguments(self, parser):
        parser.add_argument("--id", type=int)

    def handle(self, *args, **options):
        if not configured():
            raise CommandError("Set SPACE_TRANSLATOR_URL and SPACE_TRANSLATOR_SECRET first.")
        spaces = Space.objects.filter(is_published=True)
        if options["id"]:
            spaces = spaces.filter(pk=options["id"])
        ids = list(spaces.values_list("pk", flat=True))
        failed = [pk for pk in ids if not refresh(pk)]
        if failed:
            raise CommandError(f"Retry these spaces: {failed}")
        self.stdout.write(f"Published spaces checked: {len(ids)}")
