from django.apps import AppConfig


# Register the spaces app
class SpacesConfig(AppConfig):
    name = "EduSpace.spaces"

    def ready(self):
        from . import venue_translation  # Register the publication hook.
