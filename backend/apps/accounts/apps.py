from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"

    def ready(self):
        # Import signals so a UserProfile is created for every new user.
        from . import signals  # noqa: F401
