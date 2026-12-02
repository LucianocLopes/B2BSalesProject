import json
import sys
from decimal import Decimal
from types import SimpleNamespace
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from stok import laudo_ia
from stok.laudo_ia import LaudoError, normalizar, _extrair_json
from stok.models import AvaliacaoItem, ItemAvaliacao, ParecerLaudo, Veiculo

LAUDO = "https://laudos.exemplo.com/abc.pdf"


def resposta_ia(texto):
    cliente = mock.MagicMock()
    cliente.messages.create.return_value = SimpleNamespace(content=[SimpleNamespace(text=texto)])
    fake = mock.MagicMock()
    fake.Anthropic.return_value = cliente
    return fake, cliente


class BaixarPdfTests(SimpleTestCase):
    def test_exige_https(self):
        with self.assertRaisesMessage(LaudoError, "https://"):
            laudo_ia.baixar_pdf("http://laudos.exemplo.com/a.pdf")

    def test_aceita_pdf_e_recusa_outro_conteudo(self):
        resp = mock.MagicMock()
        resp.__enter__.return_value = resp
        resp.headers = {"Content-Type": "application/pdf"}
        resp.read.return_value = b"%PDF-1.4 conteudo"
        with mock.patch("stok.laudo_ia.urllib.request.urlopen", return_value=resp):
            self.assertTrue(laudo_ia.baixar_pdf(LAUDO).startswith(b"%PDF"))
        resp.read.return_value = b"<html>erro</html>"
        resp.headers = {"Content-Type": "text/html"}
        with mock.patch("stok.laudo_ia.urllib.request.urlopen", return_value=resp):
            with self.assertRaisesMessage(LaudoError, "não entregou um PDF"):
                laudo_ia.baixar_pdf(LAUDO)

    def test_recusa_arquivo_grande_pelo_cabecalho(self):
        resp = mock.MagicMock()
        resp.__enter__.return_value = resp
        resp.headers = {"Content-Type": "application/pdf", "Content-Length": str(laudo_ia.TAMANHO_MAXIMO + 1)}
        with mock.patch("stok.laudo_ia.urllib.request.urlopen", return_value=resp):
            with self.assertRaisesMessage(LaudoError, "grande demais"):
                laudo_ia.baixar_pdf(LAUDO)

    def test_falha_de_rede_vira_mensagem(self):
        import urllib.error
        with mock.patch("stok.laudo_ia.urllib.request.urlopen", side_effect=urllib.error.URLError("sem rede")):
            with self.assertRaisesMessage(LaudoError, "Não foi possível baixar"):
                laudo_ia.baixar_pdf(LAUDO)


class ExtrairEValidarTests(SimpleTestCase):
    NOMES = ["Teto", "Motor", "Pneus"]

    def test_extrai_json_com_cercas_de_markdown(self):
        self.assertEqual(_extrair_json('```json\n{"a": 1}\n```'), {"a": 1})
        self.assertEqual(_extrair_json('Segue o parecer: {"a": 2} obrigado'), {"a": 2})

    def test_resposta_sem_json_e_recusada(self):
        with self.assertRaisesMessage(LaudoError, "formato esperado"):
            _extrair_json("não consigo analisar")
        with self.assertRaisesMessage(LaudoError, "não pôde ser lido"):
            _extrair_json("{quebrado: }")

    def test_descarta_item_desconhecido_e_estado_invalido(self):
        dados = normalizar({"parecer": "ok", "itens": [
            {"item": "motor", "estado": "RUIM", "observacao": "vaza óleo"},
            {"item": "Inventado", "estado": "bom"},
            {"item": "Teto", "estado": "ótimo"},
        ]}, self.NOMES)
        self.assertEqual(dados["itens"], [{"item": "Motor", "estado": "ruim", "observacao": "vaza óleo"}])

    def test_nota_fica_entre_0_e_10_e_invalida_vira_none(self):
        self.assertEqual(normalizar({"nota_sugerida": 12}, self.NOMES)["nota_sugerida"], Decimal("10.0"))
        self.assertEqual(normalizar({"nota_sugerida": -3}, self.NOMES)["nota_sugerida"], Decimal("0.0"))
        self.assertIsNone(normalizar({"nota_sugerida": "muito bom"}, self.NOMES)["nota_sugerida"])

    def test_pontos_sao_limitados(self):
        dados = normalizar({"pontos_de_atencao": ["x"] * 30}, self.NOMES)
        self.assertEqual(len(dados["pontos"]), 10)


class AnalisarLaudoTests(TestCase):
    def setUp(self):
        for ordem, nome in enumerate(["Teto", "Motor", "Pneus"]):
            ItemAvaliacao.objects.create(nome=nome, grupo="externo", ordem=ordem)
        self.v = Veiculo.objects.create(placa="IA00001", modelo="Strada", valor_chamada=Decimal("1"),
                                        laudo_link=LAUDO)

    @override_settings(ANTHROPIC_API_KEY="")
    def test_sem_chave_explica(self):
        with self.assertRaisesMessage(LaudoError, "não está configurada"):
            laudo_ia.analisar_laudo(self.v)

    @override_settings(ANTHROPIC_API_KEY="chave")
    def test_sem_link_explica(self):
        self.v.laudo_link = ""
        self.v.save()
        with self.assertRaisesMessage(LaudoError, "não tem link"):
            laudo_ia.analisar_laudo(self.v)

    @override_settings(ANTHROPIC_API_KEY="chave")
    def test_envia_o_pdf_e_grava_o_parecer(self):
        texto = json.dumps({"parecer": "Motor com vazamento leve.", "itens": [
            {"item": "Motor", "estado": "regular", "observacao": "vazamento leve"},
            {"item": "Pneus", "estado": "bom", "observacao": ""}],
            "nota_sugerida": 7.5, "pontos_de_atencao": ["vazamento de óleo"]})
        fake, cliente = resposta_ia(texto)
        with mock.patch("stok.laudo_ia.baixar_pdf", return_value=b"%PDF-1.4 x"), \
                mock.patch.dict(sys.modules, {"anthropic": fake}):
            parecer = laudo_ia.analisar_laudo(self.v)
        enviado = cliente.messages.create.call_args.kwargs["messages"][0]["content"]
        self.assertEqual(enviado[0]["type"], "document")
        self.assertEqual(enviado[0]["source"]["media_type"], "application/pdf")
        self.assertIn("Teto; Motor; Pneus", enviado[1]["text"])  # a IA só pode usar itens cadastrados
        self.assertEqual(parecer.parecer, "Motor com vazamento leve.")
        self.assertEqual(parecer.sugestoes[0], {"item": "Motor", "estado": "regular", "observacao": "vazamento leve"})
        self.assertEqual(parecer.nota_sugerida, Decimal("7.5"))
        self.assertEqual(parecer.veiculo, self.v)

    @override_settings(ANTHROPIC_API_KEY="chave")
    def test_falha_da_ia_nao_grava_parecer(self):
        fake = mock.MagicMock()
        fake.Anthropic.return_value.messages.create.side_effect = RuntimeError("limite de uso")
        with mock.patch("stok.laudo_ia.baixar_pdf", return_value=b"%PDF-1.4 x"), \
                mock.patch.dict(sys.modules, {"anthropic": fake}):
            with self.assertRaisesMessage(LaudoError, "A IA não respondeu"):
                laudo_ia.analisar_laudo(self.v)
        self.assertEqual(ParecerLaudo.objects.count(), 0)


class TelaAvaliacaoComIATests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user("av-ia", password="x"))
        self.v = Veiculo.objects.create(placa="IA00002", modelo="Uno", valor_chamada=Decimal("1"), laudo_link=LAUDO)
        self.url_ia = reverse("stok:veiculo_laudo_ia", args=[self.v.pk])
        self.client.get(reverse("stok:veiculo_avaliacao", args=[self.v.pk]))

    def test_botao_de_analise_so_com_laudo(self):
        html = self.client.get(reverse("stok:veiculo_avaliacao", args=[self.v.pk])).content.decode()
        self.assertIn("Analisar laudo com IA", html)
        self.v.laudo_link = ""
        self.v.save()
        html = self.client.get(reverse("stok:veiculo_avaliacao", args=[self.v.pk])).content.decode()
        self.assertNotIn("Analisar laudo com IA", html)

    def test_salvar_continua_sendo_o_botao_padrao(self):
        html = self.client.get(reverse("stok:veiculo_avaliacao", args=[self.v.pk])).content.decode()
        self.assertLess(html.index('class="sr-only"'), html.index("Analisar laudo com IA"))

    @override_settings(ANTHROPIC_API_KEY="")
    def test_sem_chave_mostra_mensagem_e_nao_grava(self):
        r = self.client.post(self.url_ia, {})
        self.assertContains(r, "não está configurada")
        self.assertEqual(ParecerLaudo.objects.count(), 0)

    @override_settings(ANTHROPIC_API_KEY="chave")
    def test_analise_mostra_parecer_e_sugestoes_sem_salvar_avaliacao(self):
        texto = json.dumps({"parecer": "Veículo bem conservado.", "itens": [
            {"item": "Teto", "estado": "ruim", "observacao": "amassado"}], "nota_sugerida": 6, "pontos_de_atencao": []})
        fake, _ = resposta_ia(texto)
        with mock.patch("stok.laudo_ia.baixar_pdf", return_value=b"%PDF-1.4 x"), \
                mock.patch.dict(sys.modules, {"anthropic": fake}):
            r = self.client.post(self.url_ia, {})
        self.assertContains(r, "Veículo bem conservado.")
        self.assertContains(r, 'data-componente="parecer-laudo"')
        self.assertContains(r, 'id="sugestoes-laudo"')
        self.assertContains(r, "amassado")
        self.assertEqual(ParecerLaudo.objects.count(), 1)
        self.assertEqual(self.v.avaliacoes.filter(estado="ruim").count(), 0)  # nada aplicado sem salvar

    @override_settings(ANTHROPIC_API_KEY="chave")
    def test_analise_mantem_alteracoes_nao_salvas(self):
        texto = json.dumps({"parecer": "ok", "itens": [], "nota_sugerida": None, "pontos_de_atencao": []})
        fake, _ = resposta_ia(texto)
        item = self.v.avaliacoes.order_by("id").first()
        dados = {"av-TOTAL_FORMS": str(self.v.avaliacoes.count()), "av-INITIAL_FORMS": str(self.v.avaliacoes.count()),
                 "av-MIN_NUM_FORMS": "0", "av-MAX_NUM_FORMS": "1000", "av-0-id": str(item.pk),
                 "av-0-veiculo": str(self.v.pk), "av-0-estado": "bom", "av-0-gasto_previsto": "0",
                 "av-0-observacao": "OBS NAO SALVA"}
        with mock.patch("stok.laudo_ia.baixar_pdf", return_value=b"%PDF-1.4 x"), \
                mock.patch.dict(sys.modules, {"anthropic": fake}):
            r = self.client.post(self.url_ia, dados)
        self.assertContains(r, "OBS NAO SALVA")
        item.refresh_from_db()
        self.assertEqual(item.observacao, "")

    def test_analise_so_aceita_post(self):
        self.assertEqual(self.client.get(self.url_ia).status_code, 405)


class ContratoJsSugestoesTests(SimpleTestCase):
    def test_modal_respeita_o_botao_acionado(self):
        js = open("static/js/app.js", encoding="utf-8").read()
        self.assertIn("evento.submitter", js)
        self.assertIn('getAttribute("formaction")', js)

    def test_componente_de_sugestoes_existe(self):
        js = open("static/js/componentes/parecer-laudo.js", encoding="utf-8").read()
        self.assertIn('"parecer-laudo"', js)
        self.assertIn("Aspecto de ", js)
