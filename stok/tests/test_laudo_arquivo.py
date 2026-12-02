import shutil
import tempfile
import urllib.error
from decimal import Decimal
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from stok import laudo_pdf
from stok.laudo_pdf import LaudoError
from stok.models import LaudoArquivo, ParecerLaudo, Veiculo

MEDIA = tempfile.mkdtemp(prefix="laudo-media-")
PDF = b"%PDF-1.4 conteudo do laudo"
LAUDO = "https://laudos.exemplo.com/abc.pdf"
FIXTURE = (Path(__file__).resolve().parent / "fixtures" / "laudos" / "apontamento.txt").read_text(encoding="utf-8")


def resposta_pdf(conteudo=PDF, tipo="application/pdf"):
    resp = mock.MagicMock()
    resp.__enter__.return_value = resp
    resp.headers = {"Content-Type": tipo}
    resp.read.return_value = conteudo
    return resp


def erro_http(codigo):
    return urllib.error.HTTPError(LAUDO, codigo, "Forbidden", {}, None)


@override_settings(MEDIA_ROOT=MEDIA)
class DownloadTests(TestCase):
    def setUp(self):
        self.v = Veiculo.objects.create(placa="LAR0001", modelo="Strada", valor_chamada=Decimal("1"), laudo_link=LAUDO)

    def test_403_pede_envio_manual_com_mensagem_clara(self):
        with mock.patch("stok.laudo_pdf.urllib.request.urlopen", side_effect=erro_http(403)):
            with self.assertRaises(LaudoError) as contexto:
                laudo_pdf.baixar_pdf(LAUDO)
        self.assertTrue(contexto.exception.precisa_upload)
        self.assertIn("erro 403", str(contexto.exception))

    def test_envia_cabecalhos_de_navegador(self):
        with mock.patch("stok.laudo_pdf.urllib.request.urlopen", return_value=resposta_pdf()) as abrir:
            laudo_pdf.baixar_pdf(LAUDO)
        requisicao = abrir.call_args[0][0]
        self.assertIn("Mozilla", requisicao.get_header("User-agent"))
        self.assertIn("application/pdf", requisicao.get_header("Accept"))

    def test_download_com_sucesso_guarda_o_arquivo_no_veiculo(self):
        with mock.patch("stok.laudo_pdf.urllib.request.urlopen", return_value=resposta_pdf()), \
                mock.patch("stok.laudo_pdf.extrair_texto", return_value=FIXTURE):
            laudo_pdf.analisar_laudo(self.v)
        guardado = LaudoArquivo.objects.get(veiculo=self.v)
        self.assertEqual(guardado.origem, "download")
        self.assertEqual(guardado.tamanho, len(PDF))
        self.assertTrue(guardado.arquivo.name.startswith("laudos/"))
        self.assertEqual(ParecerLaudo.objects.count(), 1)

    def test_analise_seguinte_usa_o_arquivo_guardado(self):
        with mock.patch("stok.laudo_pdf.urllib.request.urlopen", return_value=resposta_pdf()), \
                mock.patch("stok.laudo_pdf.extrair_texto", return_value=FIXTURE):
            laudo_pdf.analisar_laudo(self.v)
        with mock.patch("stok.laudo_pdf.urllib.request.urlopen") as abrir, \
                mock.patch("stok.laudo_pdf.extrair_texto", return_value=FIXTURE):
            laudo_pdf.analisar_laudo(self.v)
        abrir.assert_not_called()
        self.assertEqual(ParecerLaudo.objects.count(), 2)

    def test_pagina_que_nao_e_pdf_pede_envio_manual(self):
        with mock.patch("stok.laudo_pdf.urllib.request.urlopen", return_value=resposta_pdf(b"<html>x</html>", "text/html")):
            with self.assertRaises(LaudoError) as contexto:
                laudo_pdf.baixar_pdf(LAUDO)
        self.assertTrue(contexto.exception.precisa_upload)
        self.assertFalse(LaudoArquivo.objects.exists())


@override_settings(MEDIA_ROOT=MEDIA)
class EnvioManualTests(TestCase):
    def setUp(self):
        self.v = Veiculo.objects.create(placa="LAR0002", modelo="Uno", valor_chamada=Decimal("1"), laudo_link=LAUDO)

    def test_envio_manual_guarda_e_analisa_sem_baixar(self):
        with mock.patch("stok.laudo_pdf.urllib.request.urlopen") as abrir, \
                mock.patch("stok.laudo_pdf.extrair_texto", return_value=FIXTURE):
            laudo_pdf.analisar_laudo(self.v, pdf_enviado=PDF)
        abrir.assert_not_called()
        self.assertEqual(LaudoArquivo.objects.get(veiculo=self.v).origem, "upload")

    def test_arquivo_que_nao_e_pdf_nao_e_guardado(self):
        with self.assertRaises(LaudoError) as contexto:
            laudo_pdf.analisar_laudo(self.v, pdf_enviado=b"texto solto")
        self.assertTrue(contexto.exception.precisa_upload)
        self.assertFalse(LaudoArquivo.objects.exists())

    def test_novo_envio_substitui_o_anterior(self):
        with mock.patch("stok.laudo_pdf.extrair_texto", return_value=FIXTURE):
            laudo_pdf.analisar_laudo(self.v, pdf_enviado=PDF)
            laudo_pdf.analisar_laudo(self.v, pdf_enviado=PDF + b" versao 2")
        self.assertEqual(LaudoArquivo.objects.filter(veiculo=self.v).count(), 1)
        self.assertEqual(LaudoArquivo.objects.get(veiculo=self.v).tamanho, len(PDF + b" versao 2"))

    def test_sem_link_e_sem_arquivo_pede_envio(self):
        self.v.laudo_link = ""
        self.v.save()
        with self.assertRaises(LaudoError) as contexto:
            laudo_pdf.analisar_laudo(self.v)
        self.assertTrue(contexto.exception.precisa_upload)


@override_settings(MEDIA_ROOT=MEDIA)
class TelaDoLaudoTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user("lau", password="x"))
        self.v = Veiculo.objects.create(placa="LAR0003", modelo="Ducato", valor_chamada=Decimal("1"), laudo_link=LAUDO)
        self.client.get(reverse("stok:veiculo_avaliacao", args=[self.v.pk]))

    def test_falha_do_download_mostra_campo_de_envio(self):
        with mock.patch("stok.laudo_pdf.urllib.request.urlopen", side_effect=erro_http(403)):
            r = self.client.post(reverse("stok:veiculo_laudo_ia", args=[self.v.pk]), {})
        self.assertContains(r, 'name="laudo_pdf"')
        self.assertContains(r, "Enviar PDF e analisar")
        self.assertContains(r, "erro 403")

    def test_envio_manual_pela_tela_analisa_e_guarda(self):
        arquivo = SimpleUploadedFile("laudo.pdf", PDF, content_type="application/pdf")
        with mock.patch("stok.laudo_pdf.extrair_texto", return_value=FIXTURE):
            r = self.client.post(reverse("stok:veiculo_laudo_upload", args=[self.v.pk]), {"laudo_pdf": arquivo})
        self.assertContains(r, "restrição tributária/bloqueios diversos")
        self.assertEqual(LaudoArquivo.objects.get(veiculo=self.v).origem, "upload")
        self.assertContains(r, "Laudo guardado no veículo: enviado manualmente")

    def test_envio_sem_arquivo_pede_o_pdf(self):
        r = self.client.post(reverse("stok:veiculo_laudo_upload", args=[self.v.pk]), {})
        self.assertContains(r, "Escolha o arquivo PDF do laudo.")
        self.assertFalse(LaudoArquivo.objects.exists())

    def test_envio_nao_pdf_mostra_erro_e_mantem_o_campo(self):
        arquivo = SimpleUploadedFile("laudo.txt", b"nao e pdf", content_type="text/plain")
        r = self.client.post(reverse("stok:veiculo_laudo_upload", args=[self.v.pk]), {"laudo_pdf": arquivo})
        self.assertContains(r, "não é um PDF")
        self.assertContains(r, 'name="laudo_pdf"')

    def test_avaliacao_usa_formulario_com_envio_de_arquivo(self):
        r = self.client.get(reverse("stok:veiculo_avaliacao", args=[self.v.pk]))
        self.assertContains(r, 'enctype="multipart/form-data"')

    def test_tela_nao_mostra_o_campo_quando_o_download_funciona(self):
        with mock.patch("stok.laudo_pdf.urllib.request.urlopen", return_value=resposta_pdf()), \
                mock.patch("stok.laudo_pdf.extrair_texto", return_value=FIXTURE):
            r = self.client.post(reverse("stok:veiculo_laudo_ia", args=[self.v.pk]), {})
        self.assertNotContains(r, 'name="laudo_pdf"')
        self.assertContains(r, "Laudo guardado no veículo: baixado do link")


class EnvioNoModalTests(TestCase):
    """Regressão: o botão de análise/envio não pode depender do botão 'submitter' do navegador,
    e o modal nunca deve copiar a página inteira (menu e cabeçalho) para dentro dele."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user("modal", password="x"))
        self.v = Veiculo.objects.create(placa="LAR0004", modelo="Fiorino", valor_chamada=Decimal("1"), laudo_link=LAUDO)

    def test_botoes_declaram_o_destino(self):
        r = self.client.get(reverse("stok:veiculo_avaliacao", args=[self.v.pk]))
        self.assertContains(r, f'data-enviar-para="{reverse("stok:veiculo_laudo_ia", args=[self.v.pk])}"')
        self.assertNotContains(r, "formaction=")

    def test_envio_manual_declara_o_destino_do_upload(self):
        with mock.patch("stok.laudo_pdf.urllib.request.urlopen", side_effect=erro_http(403)):
            r = self.client.post(reverse("stok:veiculo_laudo_ia", args=[self.v.pk]), {})
        self.assertContains(r, f'data-enviar-para="{reverse("stok:veiculo_laudo_upload", args=[self.v.pk])}"')

    def test_js_usa_o_destino_declarado_e_nao_copia_a_pagina(self):
        js = open("static/js/app.js", encoding="utf-8").read()
        self.assertIn('getAttribute("data-enviar-para")', js)
        self.assertIn("data-enviar-para", js)
        self.assertNotIn("doc.body.innerHTML", js)
