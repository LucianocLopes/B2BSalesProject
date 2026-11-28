from django.test import TestCase
from django.urls import reverse


class IndexViewTests(TestCase):
    """View `core.views.index` (página inicial)."""

    def setUp(self):
        self.url = reverse("core:index")

    def test_get_retorna_200(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_usa_templates_esperados(self):
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, "core/index.html")
        self.assertTemplateUsed(response, "base.html")

    def test_exibe_mensagem_de_boas_vindas(self):
        response = self.client.get(self.url)
        self.assertContains(response, "Bem-vindo ao B2B Sales")
        self.assertContains(response, "Sua plataforma de vendas B2B")

    def test_content_type_e_charset(self):
        response = self.client.get(self.url)
        self.assertTrue(response["Content-Type"].startswith("text/html"))
        self.assertEqual(response.charset, "utf-8")

    def test_acentuacao_renderizada_corretamente(self):
        # "confiável" tem acento: garante que não há problema de encoding.
        response = self.client.get(self.url)
        self.assertContains(response, "eficiente e confiável")

    def test_aceita_head(self):
        response = self.client.head(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"")

    def test_acessivel_sem_login(self):
        response = self.client.get(self.url)
        self.assertNotIn(response.status_code, (301, 302, 401, 403))

    def test_nao_consulta_o_banco(self):
        with self.assertNumQueries(0):
            self.client.get(self.url)

    def test_cabecalhos_de_seguranca_padrao(self):
        response = self.client.get(self.url)
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")

    def test_contexto_contem_request(self):
        response = self.client.get(self.url)
        request = response.context.get("request", response.wsgi_request)
        self.assertEqual(request.path, "/")
