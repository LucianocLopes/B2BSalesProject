from django.test import SimpleTestCase, TestCase
from django.urls import resolve, reverse


class UrlsDoProjetoTests(SimpleTestCase):
    """B2BSales/urls.py"""

    def test_admin_montado_em_admin(self):
        self.assertEqual(reverse("admin:index"), "/admin/")
        self.assertEqual(resolve("/admin/").app_name, "admin")

    def test_core_incluido_na_raiz(self):
        self.assertEqual(resolve("/").namespace, "accounts")


class RespostasHttpTests(TestCase):
    """Comportamento HTTP geral das rotas do projeto."""

    def test_url_inexistente_retorna_404(self):
        for caminho in ("/nao-existe/", "/index", "/login-antigo/"):
            with self.subTest(caminho=caminho):
                self.assertEqual(self.client.get(caminho).status_code, 404)

    def test_admin_sem_barra_final_redireciona_permanentemente(self):
        response = self.client.get("/admin")
        self.assertRedirects(
            response, "/admin/", status_code=301, fetch_redirect_response=False
        )

    def test_media_nao_e_servida_pelo_django(self):
        # A linha static(MEDIA_URL...) está comentada em urls.py.
        self.assertEqual(self.client.get("/media/qualquer.png").status_code, 404)

    def test_metodos_nao_quebram_a_raiz(self):
        for metodo in ("get", "head", "options"):
            with self.subTest(metodo=metodo):
                response = getattr(self.client, metodo)("/")
                self.assertLess(response.status_code, 500)
