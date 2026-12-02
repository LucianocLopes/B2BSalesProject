from decimal import Decimal as D
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from crm.relatorios import gerar_pdf_estoque, linha_pdf
from .factories import criar_metrica, criar_usuario, criar_veiculo


class LogadoTestCase(TestCase):
    def setUp(self):
        self.client.force_login(criar_usuario())


class PaginacaoTests(LogadoTestCase):
    def setUp(self):
        super().setUp()
        for i in range(120):
            criar_veiculo(modelo=f"M{i:03d}")

    def test_tamanhos_disponiveis(self):
        for n in (10, 20, 30, 40, 50, 100):
            r = self.client.get(reverse("estoque"), {"per_page": n})
            self.assertEqual(len(r.context["page"]), n, n)
            self.assertEqual(r.context["por_pagina"], n)

    def test_tamanho_invalido_volta_ao_padrao(self):
        for ruim in ("7", "abc", "1000"):
            r = self.client.get(reverse("estoque"), {"per_page": ruim})
            self.assertEqual(r.context["por_pagina"], 20, ruim)

    def test_links_de_tamanho_preservam_filtros(self):
        r = self.client.get(reverse("estoque"), {"modelo": "M00", "per_page": 20})
        self.assertContains(r, "modelo=M00")
        self.assertContains(r, "per_page=100")

    def test_barra_fixa_e_rolagem(self):
        r = self.client.get(reverse("estoque"))
        self.assertContains(r, 'class="pagina-fixa"')
        self.assertContains(r, "tabela-rolagem")
        self.assertContains(r, "120 veículo(s)")


class FiltrosTests(LogadoTestCase):
    def setUp(self):
        super().setUp()
        criar_metrica()
        # margem = (FIPE − mínimo) ÷ FIPE × 100
        self.a = criar_veiculo(modelo="Strada Freedom", km=1000, valor_fipe=D("60000"), valor_chamada=D("50000"),
                               desconto_tecnico=D("0"), loja="Loja Norte")  # margem 16,67%
        self.b = criar_veiculo(modelo="Onix LT", km=50000, valor_fipe=D("50000"), valor_chamada=D("50000"),
                               desconto_tecnico=D("0"), loja="Loja Sul")  # margem 0%
        self.c = criar_veiculo(modelo="Uno Way", km=20000, valor_fipe=D("0"), valor_chamada=D("30000"),
                               desconto_tecnico=D("0"), loja="Loja Norte")  # sem FIPE: sem margem

    def modelos(self, **params):
        return sorted(v.modelo for v in self.client.get(reverse("estoque"), params).context["page"])

    def test_modelo_contem_texto(self):
        self.assertEqual(self.modelos(modelo="onix"), ["Onix LT"])

    def test_faixa_de_km(self):
        self.assertEqual(self.modelos(km_min=10000), ["Onix LT", "Uno Way"])
        self.assertEqual(self.modelos(km_max=20000), ["Strada Freedom", "Uno Way"])
        self.assertEqual(self.modelos(km_min=2000, km_max=30000), ["Uno Way"])

    def test_preco_final_maximo(self):
        self.assertEqual(self.modelos(preco_max=40000), ["Uno Way"])
        self.assertEqual(self.modelos(preco_max=50000), ["Onix LT", "Strada Freedom", "Uno Way"])

    def test_filtro_por_cor_e_placa(self):
        self.assertEqual(self.modelos(cor="bran"), ["Onix LT", "Strada Freedom", "Uno Way"])
        self.assertEqual(self.modelos(placa=self.a.placa[:3]), ["Strada Freedom"])

    def test_faixa_de_margem(self):
        self.assertEqual(self.modelos(margem_min=10), ["Strada Freedom"])
        self.assertEqual(self.modelos(margem_min=0), ["Onix LT", "Strada Freedom"])  # veículo sem FIPE não entra
        self.assertEqual(self.modelos(margem_valor_min=5000), ["Strada Freedom"])  # FIPE − mínimo ≥ R$ 5.000
        self.assertEqual(self.modelos(margem_valor_min=0), ["Onix LT", "Strada Freedom"])

    def test_loja(self):
        loja = self.a.loja.pk
        self.assertEqual(self.modelos(loja=loja), ["Strada Freedom", "Uno Way"])

    def test_filtros_combinados(self):
        loja = self.a.loja.pk
        self.assertEqual(self.modelos(loja=loja, km_max=5000), ["Strada Freedom"])

    def test_valores_com_virgula_e_invalidos(self):
        self.assertEqual(self.modelos(margem_min="16,5"), ["Strada Freedom"])
        self.assertEqual(self.modelos(km_min="abc"), ["Onix LT", "Strada Freedom", "Uno Way"])

    def test_pagina_mostra_margem_em_percentual_sobre_fipe(self):
        r = self.client.get(reverse("estoque"), {"modelo": "Strada"})
        self.assertContains(r, "16,67%")


class ExportacaoPdfTests(LogadoTestCase):
    def test_exige_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("estoque_pdf")).status_code, 302)

    def test_gera_pdf_para_download(self):
        criar_veiculo(modelo="Strada")
        r = self.client.get(reverse("estoque_pdf"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertIn("attachment", r["Content-Disposition"])
        self.assertTrue(r.content.startswith(b"%PDF"))

    def test_pdf_respeita_os_filtros(self):
        criar_veiculo(modelo="Strada", km=1000)
        criar_veiculo(modelo="Onix", km=90000)
        with mock.patch("crm.views.gerar_pdf_estoque", wraps=gerar_pdf_estoque) as gerar:
            self.client.get(reverse("estoque_pdf"), {"km_min": 50000})
        linhas = gerar.call_args.args[0]
        self.assertEqual(len(linhas), 1)
        self.assertIn("Onix", linhas[0]["veiculo"])

    def test_pdf_lista_filtros_no_cabecalho(self):
        criar_veiculo(modelo="Strada")
        with mock.patch("crm.views.gerar_pdf_estoque", wraps=gerar_pdf_estoque) as gerar:
            self.client.get(reverse("estoque_pdf"), {"modelo": "Strada", "margem_min": "5"})
        filtros = gerar.call_args.args[1]
        self.assertIn("Modelo: Strada", filtros)
        self.assertIn("Margem mín. (%): 5", filtros)


class RelatorioLinhasTests(SimpleTestCase):
    def veiculo(self, **kw):
        base = dict(placa="ABC1D23", laudo_id=1, laudo=SimpleNamespace(cor_hex="FF0000"),
                    laudo_link="https://laudos.exemplo.com/a.pdf", marca_id=None, marca=None, modelo="Strada",
                    cor="Branca", km=41200, loja_id=None, loja=None, valor_fipe=D("60000"),
                    valor_chamada_com_desconto=D("50000"), margem_pct=D("16.67"))
        base.update(kw)
        return SimpleNamespace(**base)

    def test_linha_com_cor_do_laudo_e_link(self):
        l = linha_pdf(self.veiculo())
        self.assertEqual((l["cor"], l["link"]), ("FF0000", "https://laudos.exemplo.com/a.pdf"))
        self.assertEqual((l["fipe"], l["minimo"], l["margem"]), ("R$ 60.000,00", "R$ 50.000,00", "R$ 10.000,00"))
        self.assertEqual(l["veiculo"], "Strada · Branca · 41200 km")

    def test_sem_laudo_fica_preto_e_sem_link(self):
        l = linha_pdf(self.veiculo(laudo_id=None, laudo=None, laudo_link=""))
        self.assertEqual((l["cor"], l["link"]), ("000000", ""))

    def test_link_que_nao_e_http_e_descartado(self):
        self.assertEqual(linha_pdf(self.veiculo(laudo_link="javascript:alert(1)"))["link"], "")

    def test_margem_indisponivel_sem_fipe(self):
        self.assertEqual(linha_pdf(self.veiculo(valor_fipe=D("0")))["margem"], "—")

    def test_veiculo_mostra_loja_e_km(self):
        l = linha_pdf(self.veiculo(loja_id=3, loja=SimpleNamespace(__str__=lambda s: "Loja Norte")))
        self.assertIn("41200 km", l["veiculo"])

    def test_pdf_com_caracteres_especiais(self):
        linhas = [linha_pdf(self.veiculo(modelo="Uno & <b>", placa="A<B>1"))]
        pdf = gerar_pdf_estoque(linhas, ["Busca: <script>"], __import__("datetime").datetime(2026, 11, 24, 10, 0))
        self.assertTrue(pdf.startswith(b"%PDF"))


class PdfSemBibliotecaTests(LogadoTestCase):
    def test_sem_reportlab_mostra_mensagem_em_vez_de_erro(self):
        with mock.patch("crm.views.gerar_pdf_estoque", side_effect=ImportError("reportlab")):
            r = self.client.get(reverse("estoque_pdf"), follow=True)
        self.assertRedirects(r, reverse("estoque"))
        self.assertTrue(any("pip install reportlab" in str(m) for m in r.context["messages"]))
