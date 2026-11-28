import os
import sys
from unittest import mock

from django.test import SimpleTestCase

import manage


class ManagePyTests(SimpleTestCase):
    """manage.py: ponto de entrada de comandos administrativos."""

    def test_define_settings_module_padrao(self):
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch(
            "django.core.management.execute_from_command_line"
        ):
            manage.main()
            self.assertEqual(os.environ["DJANGO_SETTINGS_MODULE"], "B2BSales.settings")

    def test_nao_sobrescreve_settings_module_ja_definido(self):
        with mock.patch.dict(
            os.environ, {"DJANGO_SETTINGS_MODULE": "outro.settings"}
        ), mock.patch("django.core.management.execute_from_command_line"):
            manage.main()
            self.assertEqual(os.environ["DJANGO_SETTINGS_MODULE"], "outro.settings")

    def test_repassa_argv_para_o_django(self):
        with mock.patch(
            "django.core.management.execute_from_command_line"
        ) as executar:
            manage.main()
            executar.assert_called_once_with(sys.argv)

    def test_erro_amigavel_quando_django_nao_esta_instalado(self):
        # `None` em sys.modules faz o `import` levantar ImportError.
        with mock.patch.dict(sys.modules, {"django.core.management": None}):
            with self.assertRaises(ImportError) as ctx:
                manage.main()
        self.assertIn("Couldn't import Django", str(ctx.exception))
