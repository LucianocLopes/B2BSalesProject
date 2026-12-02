from django.test import SimpleTestCase
from django.urls import NoReverseMatch, resolve, reverse

from core import views


class CoreUrlsTests(SimpleTestCase):
    """Rotas declaradas em core/urls.py."""

    def test_reverse_index_aponta_para_raiz(self):
        self.assertEqual(reverse("core:index"), "/core/")

    def test_resolve_raiz_para_view_index(self):
        match = resolve("/core/")
        self.assertIs(match.func, views.index)

    def test_namespace_e_nome_da_rota(self):
        match = resolve("/core/")
        self.assertEqual(match.app_name, "core")
        self.assertEqual(match.namespace, "core")
        self.assertEqual(match.url_name, "index")
        self.assertEqual(match.view_name, "core:index")

    def test_nome_sem_namespace_nao_existe(self):
        with self.assertRaises(NoReverseMatch):
            reverse("index")

    def test_rota_nao_aceita_argumentos(self):
        with self.assertRaises(NoReverseMatch):
            reverse("core:index", args=[1])
