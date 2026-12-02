import os

from django.core.handlers.asgi import ASGIHandler
from django.core.handlers.wsgi import WSGIHandler
from django.test import RequestFactory, SimpleTestCase, TestCase

from B2BSales import asgi, wsgi


class WsgiTests(SimpleTestCase):
    def test_application_e_um_wsgi_handler(self):
        self.assertIsInstance(wsgi.application, WSGIHandler)

    def test_settings_module_configurado(self):
        self.assertEqual(os.environ["DJANGO_SETTINGS_MODULE"], "B2BSales.settings")

    def test_responde_a_requisicao_wsgi_na_raiz(self):
        capturado = {}

        def start_response(status, headers, exc_info=None):
            capturado["status"] = status

        environ = RequestFactory().get("/core/").environ
        corpo = b"".join(wsgi.application(environ, start_response))

        self.assertTrue(capturado["status"].startswith("200"))
        self.assertIn("Bem-vindo ao B2B Sales".encode(), corpo)


class AsgiTests(TestCase):
    def test_application_e_um_asgi_handler(self):
        self.assertIsInstance(asgi.application, ASGIHandler)

    async def test_raiz_responde_via_cliente_assincrono(self):
        response = await self.async_client.get("/core/")
        self.assertEqual(response.status_code, 200)
