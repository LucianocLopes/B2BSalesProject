import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from stok.models import Metrica, Veiculo
from django.utils import timezone
from decimal import Decimal

STATIC = Path(settings.BASE_DIR) / "static"
TEMPLATES = [Path(settings.BASE_DIR) / "templates", Path(settings.BASE_DIR) / "stok" / "templates",
             Path(settings.BASE_DIR) / "core" / "templates"]


class SemCodigoEmbutidoTests(SimpleTestCase):
    """CSS e JS ficam em arquivos próprios; templates não têm <script>, <style> nem handlers inline."""

    def test_templates_sem_script_ou_style_embutido(self):
        for pasta in TEMPLATES:
            for arq in pasta.rglob("*.html"):
                texto = arq.read_text(encoding="utf-8")
                self.assertNotIn("<style", texto, arq.name)
                for m in re.finditer(r"<script(?![^>]*\bsrc=)[^>]*>", texto):
                    self.fail(f"{arq.name}: script embutido: {m.group(0)}")

    def test_templates_sem_handlers_inline(self):
        padrao = re.compile(r"\son(click|change|submit|load|error|input)\s*=")
        for pasta in TEMPLATES:
            for arq in pasta.rglob("*.html"):
                self.assertIsNone(padrao.search(arq.read_text(encoding="utf-8")), arq.name)

    def test_arquivos_de_js_e_css_existem(self):
        for rel in ("js/app.js", "js/tema.js", "js/componentes/abas.js", "js/componentes/calculadora.js", "css/app.css"):
            self.assertTrue((STATIC / rel).is_file(), rel)

    def test_base_carrega_os_arquivos(self):
        html = (Path(settings.BASE_DIR) / "templates" / "base.html").read_text(encoding="utf-8")
        for rel in ("js/tema.js", "css/app.css", "js/app.js", "js/componentes/abas.js", "js/componentes/calculadora.js"):
            self.assertIn(rel, html)

    def test_overlay_existe_no_base(self):
        html = (Path(settings.BASE_DIR) / "templates" / "base.html").read_text(encoding="utf-8")
        self.assertIn('id="overlay-processando"', html)
        self.assertIn('id="overlay-texto"', html)

    def test_js_sintaxe_e_contratos(self):
        app = (STATIC / "js" / "app.js").read_text(encoding="utf-8")
        for trecho in ("mostrarProcessando", "ocultarProcessando", "requisicao", "data-open-modal",
                       "data-fechar-modal", "data-add-formset", "data-submit-on-change", "window.App"):
            self.assertIn(trecho, app)


class ViewsComAssetsTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user("vend", password="x"))

    def test_pagina_do_estoque_referencia_o_js(self):
        r = self.client.get(reverse("stok:estoque"))
        self.assertContains(r, "js/app.js")
        self.assertContains(r, "css/app.css")
        self.assertContains(r, 'id="overlay-processando"')

    def test_metrica_tem_componente_de_abas(self):
        staff = get_user_model().objects.create_user("coord", password="x", is_staff=True)
        self.client.force_login(staff)
        r = self.client.get(reverse("stok:metrica_nova"))
        self.assertContains(r, 'data-componente="metrica"')
        self.assertNotContains(r, "<script>")

    def test_metrica_com_erro_abre_a_aba_do_erro(self):
        staff = get_user_model().objects.create_user("coord2", password="x", is_staff=True)
        self.client.force_login(staff)
        self.client.get(reverse("stok:metrica_nova"))
        m = Metrica.objects.get(data=timezone.localdate())
        from stok.tests.test_metrica import dados_post
        r = self.client.post(reverse("stok:metrica_nova"), dados_post(m, desconto_tp_curto="150"))
        self.assertContains(r, 'data-aba-inicial="regras"')

    def test_calculadora_usa_limite_da_metrica(self):
        Metrica.objects.filter(data=timezone.localdate()).delete()
        Metrica.objects.create(
            data=timezone.localdate(),
            limite_tp=30,
            desconto_tp_curto=Decimal("3.00"),
            desconto_tp_longo=Decimal("3.00"),
        )
        v = Veiculo.objects.create(placa="CAL0001", modelo="Uno", valor_chamada=Decimal("50000"),
                                   valor_fipe=Decimal("60000"), tempo_patio=45)
        r = self.client.get(reverse("stok:veiculo_calcular", args=[v.pk]))
        self.assertContains(r, 'data-componente="calculadora"')
        self.assertContains(r, 'data-limite-max="3.00"')
        self.assertContains(r, 'data-preco-base="50000.00"')


class ModalInsereBlocoComAtributosTests(SimpleTestCase):
    """Regressão: o modal copiava só o interior de #modal-form-wrapper, perdendo data-componente
    (abas da métrica e calculadora não funcionavam dentro do modal)."""

    def test_app_js_insere_o_bloco_completo(self):
        js = (STATIC / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("bloco.outerHTML", js)
        self.assertNotIn("fragmento.innerHTML", js)


class SelecaoParaLoteTests(TestCase):
    """Regressão: a seleção ficava só na página atual e o lote recebia poucos veículos.
    Agora a seleção é guardada no navegador e enviada inteira ao montar o lote."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user("sel", password="x"))
        for i in range(25):
            Veiculo.objects.create(placa=f"SEL{i:04d}", modelo=f"M{i:02d}", valor_chamada=Decimal("50000"),
                                   valor_fipe=Decimal("60000"), tempo_patio=45)

    def test_caixas_nao_enviam_ids_diretamente(self):
        r = self.client.get(reverse("stok:estoque"))
        self.assertContains(r, 'data-selecao-id=')
        self.assertNotContains(r, 'name="ids"')
        self.assertContains(r, 'data-componente="selecao-lote"')

    def test_componente_de_selecao_existe_e_e_carregado(self):
        js = (STATIC / "js" / "componentes" / "selecao-lote.js").read_text(encoding="utf-8")
        for trecho in ("sessionStorage", "data-ids-injetados", "window.App.componentes[\"selecao-lote\"]"):
            self.assertIn(trecho, js)
        base = (Path(settings.BASE_DIR) / "templates" / "base.html").read_text(encoding="utf-8")
        self.assertIn("js/componentes/selecao-lote.js", base)

    def test_lote_recebe_todos_os_ids_enviados(self):
        ids = list(Veiculo.objects.values_list("pk", flat=True)[:12])
        r = self.client.get(reverse("stok:lote"), {"ids": ids})
        self.assertEqual(r.context["qtd"], 12)


class PdfCorIndigoTests(TestCase):
    def test_exportar_pdf_usa_indigo_no_hover_e_nao_vermelho(self):
        self.client.force_login(get_user_model().objects.create_user("pdfc", password="x"))
        r = self.client.get(reverse("stok:estoque"))
        html = r.content.decode()
        bloco = html[html.index('title="Exportar PDF"') - 200: html.index('Exportar PDF</span>')]
        self.assertIn("hover:bg-indigo-600", bloco)
        self.assertNotIn("rose", bloco)


class FichaAbreComoFragmentoTests(TestCase):
    """Regressão: a ficha abria no modal com o menu lateral, porque faltava o bloco #modal-form-wrapper."""

    def test_ficha_tem_o_bloco_do_modal(self):
        from stok.models import Veiculo
        self.client.force_login(get_user_model().objects.create_user("frag", password="x"))
        v = Veiculo.objects.create(placa="FRG0001", modelo="Uno", valor_chamada=Decimal("1"))
        html = self.client.get(reverse("stok:veiculo_detalhe", args=[v.pk])).content.decode()
        self.assertIn('id="modal-form-wrapper"', html)
        # O menu lateral (sidebar) fica fora do bloco: o modal insere só o conteúdo.
        self.assertLess(html.index('id="sidebar"'), html.index('id="modal-form-wrapper"'))
        self.assertLess(html.index('id="modal-form-wrapper"'), html.index("Identificação"))
