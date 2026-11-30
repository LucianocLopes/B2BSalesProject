import base64
import shutil
import tempfile
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from stok.models import AvaliacaoItem, ItemAvaliacao, MidiaVeiculo, NotaTecnica, Veiculo

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
MEDIA = tempfile.mkdtemp(prefix="b2b-media-")


def usuario():
    return get_user_model().objects.create_user("avaliador", password="x")


@override_settings(MEDIA_ROOT=MEDIA)
class AvaliacaoTecnicaTests(TestCase):
    def setUp(self):
        self.client.force_login(usuario())
        self.v = Veiculo.objects.create(placa="AVA0001", modelo="Strada", valor_fipe=Decimal("60000"),
                                        valor_chamada=Decimal("50000"))
        self.url = reverse("stok:veiculo_avaliacao", args=[self.v.pk])

    def test_abrir_cria_um_item_por_padrao(self):
        self.client.get(self.url)
        self.assertEqual(self.v.avaliacoes.count(), ItemAvaliacao.objects.count())
        self.assertEqual(ItemAvaliacao.objects.count(), len(ItemAvaliacao.ITENS_PADRAO))

    def test_abrir_de_novo_nao_duplica(self):
        self.client.get(self.url)
        self.client.get(self.url)
        self.assertEqual(self.v.avaliacoes.count(), len(ItemAvaliacao.ITENS_PADRAO))

    def test_fragmento_do_modal_tem_o_bloco_e_os_grupos(self):
        r = self.client.get(self.url)
        self.assertContains(r, 'id="modal-form-wrapper"')
        self.assertContains(r, "Mecânica e elétrica")
        self.assertContains(r, "Motor")

    def _post_dados(self, **ajustes):
        self.client.get(self.url)
        d = {"av-TOTAL_FORMS": str(self.v.avaliacoes.count()), "av-INITIAL_FORMS": str(self.v.avaliacoes.count()),
             "av-MIN_NUM_FORMS": "0", "av-MAX_NUM_FORMS": "1000"}
        for i, a in enumerate(self.v.avaliacoes.select_related("item").order_by("id")):
            d[f"av-{i}-id"] = str(a.pk)
            d[f"av-{i}-veiculo"] = str(self.v.pk)
            d[f"av-{i}-estado"] = "bom"
            d[f"av-{i}-gasto_previsto"] = "0"
            d[f"av-{i}-observacao"] = ""
        d.update(ajustes)
        return d

    def test_salvar_grava_e_recalcula_a_nota(self):
        primeiro = self.v.avaliacoes.order_by("id").first()
        r = self.client.post(self.url, self._post_dados(**{
            f"av-0-estado": "ruim", "av-0-gasto_previsto": "2000,50", "av-0-observacao": "motor com ruído"}))
        self.assertRedirects(r, reverse("stok:veiculo_detalhe", args=[self.v.pk]), fetch_redirect_response=False)
        a = AvaliacaoItem.objects.get(pk=self.v.avaliacoes.order_by("id").first().pk)
        self.assertEqual((a.estado, a.gasto_previsto, a.observacao), ("ruim", Decimal("2000.50"), "motor com ruído"))
        nota = NotaTecnica.objects.get(veiculo=self.v)
        self.assertLess(nota.nota, Decimal("10"))
        self.assertEqual(nota.fonte, "regras")

    def test_tudo_bom_sem_gastos_da_nota_maxima(self):
        self.client.post(self.url, self._post_dados())
        self.assertEqual(NotaTecnica.objects.get(veiculo=self.v).nota, Decimal("10.0"))

    def test_gasto_negativo_nao_salva(self):
        r = self.client.post(self.url, self._post_dados(**{"av-0-gasto_previsto": "-5"}))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(NotaTecnica.objects.filter(veiculo=self.v).count(), 0)

    def test_recalcular_nota_manual(self):
        self.client.post(reverse("stok:veiculo_nota", args=[self.v.pk]))
        self.assertEqual(NotaTecnica.objects.filter(veiculo=self.v).count(), 1)

    def test_recalcular_nota_so_aceita_post(self):
        self.assertEqual(self.client.get(reverse("stok:veiculo_nota", args=[self.v.pk])).status_code, 405)


@override_settings(MEDIA_ROOT=MEDIA)
class MidiaTests(TestCase):
    def setUp(self):
        self.client.force_login(usuario())
        self.v = Veiculo.objects.create(placa="MID0001", modelo="Uno", valor_chamada=Decimal("1000"))
        self.url = reverse("stok:veiculo_midia", args=[self.v.pk])

    def test_envia_foto(self):
        arq = SimpleUploadedFile("frente.png", PNG, content_type="image/png")
        r = self.client.post(self.url, {"tipo": "foto", "arquivo": arq, "legenda": "frente"})
        self.assertRedirects(r, reverse("stok:veiculo_detalhe", args=[self.v.pk]), fetch_redirect_response=False)
        m = MidiaVeiculo.objects.get()
        self.assertEqual((m.tipo, m.legenda, m.veiculo), ("foto", "frente", self.v))
        self.assertTrue(m.arquivo.name.endswith(".png"))

    def test_envia_video(self):
        arq = SimpleUploadedFile("volta.mp4", b"0000", content_type="video/mp4")
        self.client.post(self.url, {"tipo": "video", "arquivo": arq})
        self.assertEqual(MidiaVeiculo.objects.get().tipo, "video")

    def test_tipo_nao_combina_com_arquivo(self):
        arq = SimpleUploadedFile("volta.mp4", b"0000", content_type="video/mp4")
        r = self.client.post(self.url, {"tipo": "foto", "arquivo": arq})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(MidiaVeiculo.objects.count(), 0)

    def test_extensao_nao_permitida(self):
        arq = SimpleUploadedFile("planilha.exe", b"x", content_type="application/octet-stream")
        r = self.client.post(self.url, {"tipo": "foto", "arquivo": arq})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(MidiaVeiculo.objects.count(), 0)

    def test_remover_apaga_registro(self):
        arq = SimpleUploadedFile("a.png", PNG, content_type="image/png")
        self.client.post(self.url, {"tipo": "foto", "arquivo": arq})
        m = MidiaVeiculo.objects.get()
        r = self.client.post(reverse("stok:veiculo_midia_excluir", args=[self.v.pk, m.pk]))
        self.assertRedirects(r, reverse("stok:veiculo_detalhe", args=[self.v.pk]), fetch_redirect_response=False)
        self.assertEqual(MidiaVeiculo.objects.count(), 0)

    def test_remover_so_aceita_post(self):
        self.assertEqual(self.client.get(reverse("stok:veiculo_midia_excluir", args=[self.v.pk, 1])).status_code, 405)

    def test_midia_de_outro_veiculo_nao_remove(self):
        outro = Veiculo.objects.create(placa="OUT0001", modelo="Gol", valor_chamada=Decimal("1"))
        arq = SimpleUploadedFile("b.png", PNG, content_type="image/png")
        self.client.post(reverse("stok:veiculo_midia", args=[outro.pk]), {"tipo": "foto", "arquivo": arq})
        m = MidiaVeiculo.objects.get()
        r = self.client.post(reverse("stok:veiculo_midia_excluir", args=[self.v.pk, m.pk]))
        self.assertEqual(r.status_code, 404)
        self.assertEqual(MidiaVeiculo.objects.count(), 1)


@override_settings(MEDIA_ROOT=MEDIA)
class FichaComAvaliacaoEMidiaTests(TestCase):
    def setUp(self):
        self.client.force_login(usuario())
        self.v = Veiculo.objects.create(placa="FIC0001", modelo="Onix", valor_chamada=Decimal("1000"))

    def _dados_bons(self):
        self.client.get(reverse("stok:veiculo_avaliacao", args=[self.v.pk]))
        d = {"av-TOTAL_FORMS": str(self.v.avaliacoes.count()), "av-INITIAL_FORMS": str(self.v.avaliacoes.count()),
             "av-MIN_NUM_FORMS": "0", "av-MAX_NUM_FORMS": "1000"}
        for i, a in enumerate(self.v.avaliacoes.order_by("id")):
            d.update({f"av-{i}-id": str(a.pk), f"av-{i}-veiculo": str(self.v.pk), f"av-{i}-estado": "bom",
                      f"av-{i}-gasto_previsto": "0", f"av-{i}-observacao": ""})
        return d

    def test_ficha_mostra_nota_avaliacao_e_midia(self):
        # Fluxo real: abrir a avaliação (cria os itens), salvar tudo como bom e então recalcular.
        self.client.get(reverse("stok:veiculo_avaliacao", args=[self.v.pk]))
        self.client.post(reverse("stok:veiculo_avaliacao", args=[self.v.pk]), self._dados_bons())
        arq = SimpleUploadedFile("c.png", PNG, content_type="image/png")
        self.client.post(reverse("stok:veiculo_midia", args=[self.v.pk]), {"tipo": "foto", "arquivo": arq, "legenda": "lateral"})
        r = self.client.get(reverse("stok:veiculo_detalhe", args=[self.v.pk]))
        self.assertContains(r, "Nota 10,0 / 10")
        self.assertContains(r, "Motor")
        self.assertContains(r, "lateral")
        # A ficha tem o bloco do modal: ao abrir pelo modal, só o conteúdo é inserido, sem o menu lateral.
        self.assertContains(r, 'id="modal-form-wrapper"')

    def test_ficha_sem_avaliacao_mostra_orientacao(self):
        r = self.client.get(reverse("stok:veiculo_detalhe", args=[self.v.pk]))
        self.assertContains(r, "Nenhuma avaliação registrada")
        self.assertContains(r, "Nenhuma foto ou vídeo cadastrado")

    def test_telas_de_avaliacao_e_midia_abrem(self):
        self.assertEqual(self.client.get(reverse("stok:veiculo_avaliacao", args=[self.v.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("stok:veiculo_midia", args=[self.v.pk])).status_code, 200)


def tearDownModule():
    shutil.rmtree(MEDIA, ignore_errors=True)
