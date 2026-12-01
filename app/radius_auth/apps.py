from django.apps import AppConfig


class RadiusAuthConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'radius_auth'
    verbose_name = 'RADIUS Management'

    def ready(self):
        from . import signals  # noqa: F401