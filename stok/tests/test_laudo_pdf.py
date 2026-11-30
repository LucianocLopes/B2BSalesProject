import sys
import urllib.error
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from stok import laudo_pdf
from stok.laudo_pdf import LaudoError
from stok.models import ParecerLaudo, Veiculo

LAUDO = "https://laudos.exemplo.com/abc.pdf"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "laudos"


def fixture(nome):
    return (FIXTURES / f"{nome}.txt").read_text(encoding="utf-8")


class BaixarPdfTests(SimpleTestCase):
    def test_exige_https(self):
        with self.assertRaisesMessage(LaudoError, "https://"):
            laudo_pdf.baixar_pdf("http://laudos.exemplo.com/a.pdf")

    def test_aceita_pdf(self):
        resp = mock.MagicMock()
        resp.__enter__.return_value = resp
        resp.headers = {"Content-Type": "application/pdf"}
        resp.read.return_value = b"%PDF-1.4 conteudo"
        with mock.patch("stok.laudo_pdf.urllib.request.urlopen", return_value=resp):
            self.assertTrue(laudo_pdf.baixar_pdf(LAUDO).startswith(b"%PDF"))

    def test_recusa_conteudo_que_nao_e_pdf(self):
        resp = mock.MagicMock()
        resp.__enter__.return_value = resp
        resp.headers = {"Content-Type": "text/html"}
        resp.read.return_value = b"<html>erro</html>"
        with mock.patch("stok.laudo_pdf.urllib.request.urlopen", return_value=resp):
            with self.assertRaisesMessage(LaudoError, "não entregou um PDF"):
                laudo_pdf.baixar_pdf(LAUDO)

    def test_recusa_arquivo_grande(self):
        resp = mock.MagicMock()
        resp.__enter__.return_value = resp
        resp.headers = {"Content-Type": "application/pdf", "Content-Length": str(laudo_pdf.TAMANHO_MAXIMO + 1)}
        with mock.patch("stok.laudo_pdf.urllib.request.urlopen", return_value=resp):
            with self.assertRaisesMessage(LaudoError, "grande demais"):
                laudo_pdf.baixar_pdf(LAUDO)

    def test_falha_de_rede(self):
        with mock.patch("stok.laudo_pdf.urllib.request.urlopen", side_effect=urllib.error.URLError("sem rede")):
            with self.assertRaisesMessage(LaudoError, "Não foi possível baixar"):
                laudo_pdf.baixar_pdf(LAUDO)


class ExtrairTextoTests(SimpleTestCase):
    def fake_pypdf(self, textos):
        fake = mock.MagicMock()
        fake.PdfReader.return_value.pages = [SimpleNamespace(extract_text=lambda t=t: t) for t in textos]
        return fake

    def test_junta_as_paginas(self):
        with mock.patch.dict(sys.modules, {"pypdf": self.fake_pypdf(["pagina 1", "pagina 2"])}):
            self.assertEqual(laudo_pdf.extrair_texto(b"%PDF"), "pagina 1\npagina 2")

    def test_pdf_sem_texto_explica(self):
        with mock.patch.dict(sys.modules, {"pypdf": self.fake_pypdf(["", "  "])}):
            with self.assertRaisesMessage(LaudoError, "não tem texto legível"):
                laudo_pdf.extrair_texto(b"%PDF")

    def test_sem_biblioteca_explica(self):
        with mock.patch.dict(sys.modules, {"pypdf": None}):
            with self.assertRaisesMessage(LaudoError, "pypdf não está instalada"):
                laudo_pdf.extrair_texto(b"%PDF")


class AnalisarLaudoTests(TestCase):
    def setUp(self):
        self.v = Veiculo.objects.create(placa="LAU0001", modelo="Strada", valor_chamada=Decimal("1"), laudo_link=LAUDO)

    def rodar(self, texto):
        with mock.patch("stok.laudo_pdf.baixar_pdf", return_value=b"%PDF-1.4 x"), \
                mock.patch("stok.laudo_pdf.extrair_texto", return_value=texto):
            return laudo_pdf.analisar_laudo(self.v)

    def test_grava_o_parecer_do_laudo_aprovado(self):
        parecer = self.rodar(fixture("aprovado"))
        self.assertTrue(parecer.parecer.startswith("Laudo analisado está Aprovado mas possui observações de carro não possui clrv."))
        self.assertIn("Pneus dianteiros bons e traseiros bons; estepe bom.", parecer.parecer)
        self.assertEqual(parecer.veiculo, self.v)
        self.assertEqual(parecer.sugestoes, [])

    def test_parecer_do_apontamento_traz_pneus_e_restricao(self):
        parecer = self.rodar(fixture("apontamento"))
        self.assertIn("restrição tributária/bloqueios diversos", parecer.parecer)
        self.assertIn("Pneus dianteiros precisam trocar e traseiros precisam trocar; estepe ausente.", parecer.parecer)

    def test_parecer_do_nao_conforme(self):
        parecer = self.rodar(fixture("nao_conforme"))
        self.assertTrue(parecer.parecer.startswith("Laudo analisado não conforme e consta a seguinte observação"))
        self.assertIn("caixa de roda trasei. esq. (amassado/avariado/trincado)", parecer.parecer)

    def test_texto_sem_situacao_recusa(self):
        with self.assertRaisesMessage(LaudoError, "Não encontrei a situação geral"):
            self.rodar("texto qualquer sem laudo")
        self.assertEqual(ParecerLaudo.objects.count(), 0)

    def test_sem_link(self):
        self.v.laudo_link = ""
        self.v.save()
        with self.assertRaisesMessage(LaudoError, "não tem link"):
            laudo_pdf.analisar_laudo(self.v)


class TelaAnaliseDoLaudoTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user("lau", password="x"))
        self.v = Veiculo.objects.create(placa="LAU0002", modelo="Uno", valor_chamada=Decimal("1"), laudo_link=LAUDO)
        self.url = reverse("stok:veiculo_laudo_ia", args=[self.v.pk])
        self.client.get(reverse("stok:veiculo_avaliacao", args=[self.v.pk]))

    def test_botao_mostra_analisar_laudo_sem_ia(self):
        html = self.client.get(reverse("stok:veiculo_avaliacao", args=[self.v.pk])).content.decode()
        self.assertIn("Analisar laudo", html)
        self.assertNotIn("com IA", html)

    def test_analise_mostra_o_parecer_sem_alterar_a_avaliacao(self):
        with mock.patch("stok.laudo_pdf.baixar_pdf", return_value=b"%PDF-1.4 x"), \
                mock.patch("stok.laudo_pdf.extrair_texto", return_value=fixture("apontamento")):
            r = self.client.post(self.url, {})
        self.assertContains(r, "restrição tributária/bloqueios diversos")
        self.assertEqual(ParecerLaudo.objects.count(), 1)
        self.assertEqual(self.v.avaliacoes.exclude(estado="bom").count(), 0)

    def test_erro_aparece_na_tela(self):
        with mock.patch("stok.laudo_pdf.baixar_pdf", side_effect=LaudoError("O link não entregou um PDF.")):
            r = self.client.post(self.url, {})
        self.assertContains(r, "O link não entregou um PDF.")
        self.assertEqual(ParecerLaudo.objects.count(), 0)

    def test_analise_so_aceita_post(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
