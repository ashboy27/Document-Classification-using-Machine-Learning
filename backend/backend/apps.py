import os
from django.apps import AppConfig


class BackendConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "backend"

    def ready(self):
        # Prevent double execution in dev server
        if os.environ.get("RUN_MAIN") != "true":
            return

        from .model_cache import load_models
        load_models()
