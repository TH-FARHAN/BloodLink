from django.apps import AppConfig

class DonorConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'donor'

    def ready(self):
        import donor.signals  # noqa: F401
