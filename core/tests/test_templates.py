from django.template import engines
from django.template.loader import get_template, render_to_string
from django.templatetags.static import static
from django.test import SimpleTestCase


class BaseTemplateTests(SimpleTestCase):
    """templates/base.html (template raiz do projeto)."""

    def test_base_e_encontrado_no_diretorio_de_templates_do_projeto(self):
        origem = get_template("base.html").origin.name.replace("\\", "/")
        self.assertTrue(origem.endswith("templates/base.html"), origem)

    def test_estrutura_html_basica(self):
        html = render_to_string("base.html")
        self.assertTrue(html.lower().startswith("<!doctype html>"))
        self.assertIn('<html lang="pt-br"', html)
        self.assertIn('<meta charset="utf-8">', html)
        self.assertIn("<title>B2B Sales</title>", html)

    def test_meta_viewport_e_theme_color(self):
        html = render_to_string("base.html")
        self.assertIn('name="viewport"', html)
        self.assertIn("width=device-width", html)
        self.assertIn('<meta name="theme-color" content="#0f172a">', html)

    def test_links_de_pwa_usam_static(self):
        html = render_to_string("base.html")
        self.assertIn(static("b2bsales/manifest.webmanifest"), html)
        self.assertIn(static("b2bsales/icons/apple-touch-icon.png"), html)

    def test_block_content_main_existe(self):
        template = engines["django"].from_string(
            '{% extends "base.html" %}'
            "{% block content_main %}CONTEUDO-DE-TESTE{% endblock %}"
        )
        self.assertIn("CONTEUDO-DE-TESTE", template.render())


class BaseTemplateTemaTests(SimpleTestCase):
    """Classe `dark` na tag <html> conforme `preferencias.tema`."""

    def _html_tag(self, contexto=None):
        html = render_to_string("base.html", contexto or {})
        return html.split("<html", 1)[1].split(">", 1)[0]

    def test_sem_preferencias_nao_aplica_dark(self):
        self.assertNotIn("dark", self._html_tag())

    def test_tema_escuro_aplica_dark(self):
        tag = self._html_tag({"preferencias": {"tema": "escuro"}})
        self.assertIn('class="dark"', tag)

    def test_tema_claro_nao_aplica_dark(self):
        tag = self._html_tag({"preferencias": {"tema": "claro"}})
        self.assertNotIn("dark", tag)

    def test_tema_sistema_nao_aplica_dark_no_servidor(self):
        tag = self._html_tag({"preferencias": {"tema": "sistema"}})
        self.assertNotIn("dark", tag)


class IndexTemplateTests(SimpleTestCase):
    """core/templates/core/index.html"""

    def test_template_e_encontrado_no_app_core(self):
        origem = get_template("core/index.html").origin.name.replace("\\", "/")
        self.assertTrue(origem.endswith("core/templates/core/index.html"), origem)

    def test_estende_base_e_renderiza_conteudo(self):
        html = render_to_string("core/index.html")
        self.assertIn("<title>B2B Sales</title>", html)  # veio do base.html
        self.assertIn("<h1", html)
        self.assertIn("Bem-vindo ao B2B Sales", html)

    def test_possui_um_unico_h1(self):
        html = render_to_string("core/index.html")
        self.assertEqual(html.count("<h1"), 1)
