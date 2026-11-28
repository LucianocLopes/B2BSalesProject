from django.apps import apps
from django.test import SimpleTestCase

from core.apps import CoreConfig


class CoreAppConfigTests(SimpleTestCase):
    """Garante que o app `core` está registrado e configurado corretamente."""

    def test_app_esta_instalado(self):
        self.assertTrue(apps.is_installed("core"))

    def test_nome_do_app(self):
        self.assertEqual(CoreConfig.name, "core")

    def test_app_config_registrado_e_da_classe_correta(self):
        self.assertIsInstance(apps.get_app_config("core"), CoreConfig)

    def test_default_auto_field_vem_do_settings(self):
        self.assertEqual(
            apps.get_app_config("core").default_auto_field,
            "django.db.models.BigAutoField",
        )
