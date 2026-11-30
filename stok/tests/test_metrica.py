from decimal import Decimal

from django import forms as djforms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from stok.forms import MetricaForm, PercentualField
from stok.models import EscalaQuantidade, FaixaTempoPatio, Metrica


class PercentualFieldTests(SimpleTestCase):
    def campo(self):
        return PercentualField()

    def test_aceita_virgula_como_decimal(self):
        self.assertEqual(self.campo().clean("3,5"), Decimal("3.5"))

    def test_aceita_ponto_como_decimal(self):
        self.assertEqual(self.campo().clean("3.5"), Decimal("3.5"))

    def test_milhar_com_virgula_decimal(self):
        # 1.234,5 não é percentual válido (acima de 100), mas o parsing deve ser correto
        with self.assertRaises(ValidationError):
            self.campo().clean("1.234,5")
        self.assertEqual(PercentualField(max_value=None, max_digits=10).clean("1.234,5"), Decimal("1234.5"))

    def test_limites_de_0_a_100(self):
        with self.assertRaises(ValidationError):
            self.campo().clean("-1")
        with self.assertRaises(ValidationError):
            self.campo().clean("100,01")
        self.assertEqual(self.campo().clean("100"), Decimal("100"))

    def test_texto_invalido_e_obrigatorio(self):
        with self.assertRaises(ValidationError):
            self.campo().clean("abc")
        with self.assertRaises(ValidationError):
            self.campo().clean("")


class MetricaFormTests(TestCase):
    def test_form_aceita_virgula_nos_descontos(self):
        f = MetricaForm({"limite_tp": "30", "desconto_tp_curto": "3,5", "desconto_tp_longo": "4,25"})
        self.assertTrue(f.is_valid(), f.errors)
        self.assertEqual(f.cleaned_data["desconto_tp_curto"], Decimal("3.5"))
        self.assertEqual(f.cleaned_data["desconto_tp_longo"], Decimal("4.25"))

    def test_rotulos_de_negocio(self):
        f = MetricaForm()
        self.assertEqual(f.fields["desconto_tp_curto"].label, "Desconto máximo (%) para TP até o limite")
        self.assertIsInstance(f.fields["desconto_tp_curto"], PercentualField)


def dados_post(metrica, **ajustes):
    """Dados de POST da tela, como o navegador enviaria, com os formsets já existentes."""
    d = {"limite_tp": str(metrica.limite_tp), "desconto_tp_curto": "3", "desconto_tp_longo": "3", "observacao": ""}
    if metrica.escalonado_para_todos:
        d["escalonado_para_todos"] = "on"
    for prefixo, itens, campos in (
        ("esc", list(metrica.escalas.all()), ("qtd_minima", "acrescimo")),
        ("fx", list(metrica.faixas.all()), ("descricao", "tp_min", "tp_max", "acrescimo")),
    ):
        d.update({f"{prefixo}-TOTAL_FORMS": str(len(itens)), f"{prefixo}-INITIAL_FORMS": str(len(itens)),
                  f"{prefixo}-MIN_NUM_FORMS": "0", f"{prefixo}-MAX_NUM_FORMS": "1000"})
        for i, obj in enumerate(itens):
            d[f"{prefixo}-{i}-id"] = str(obj.pk)
            d[f"{prefixo}-{i}-metrica"] = str(metrica.pk)
            for c in campos:
                valor = getattr(obj, c)
                d[f"{prefixo}-{i}-{c}"] = "" if valor is None else str(valor)
            if prefixo == "fx" and obj.entra_no_escalonamento:
                d[f"fx-{i}-entra_no_escalonamento"] = "on"
    d.update(ajustes)
    return d


class MetricaTelaTests(TestCase):
    def setUp(self):
        self.coord = get_user_model().objects.create_user("coord", password="x", is_staff=True)
        self.client.force_login(self.coord)
        self.url = reverse("stok:metrica_nova")
        Metrica.objects.filter(data=timezone.localdate()).delete()
        self.client.get(self.url)  # cria a métrica do dia com o padrão
        self.metrica = Metrica.objects.get(data=timezone.localdate())
        self.metrica.desconto_tp_curto = Decimal("3.00")
        self.metrica.desconto_tp_longo = Decimal("3.00")
        self.metrica.save(update_fields=["desconto_tp_curto", "desconto_tp_longo"])
        self.metrica.faixas.all().delete()

    def test_primeira_abertura_cria_uma_metrica_por_dia(self):
        self.client.get(self.url)
        self.assertEqual(Metrica.objects.filter(data=timezone.localdate()).count(), 1)

    def test_salvar_com_virgula_grava_os_descontos(self):
        """Regressão: '3,5' era rejeitado e a métrica nunca era salva."""
        r = self.client.post(self.url, dados_post(self.metrica, desconto_tp_curto="3,5", desconto_tp_longo="4,25"))
        self.assertRedirects(r, reverse("stok:estoque"), fetch_redirect_response=False)
        self.metrica.refresh_from_db()
        self.assertEqual((self.metrica.desconto_tp_curto, self.metrica.desconto_tp_longo), (Decimal("3.50"), Decimal("4.25")))
        self.assertEqual(self.metrica.definido_por, self.coord)

    def test_salvar_com_ponto_continua_funcionando(self):
        self.client.post(self.url, dados_post(self.metrica, desconto_tp_curto="3.5"))
        self.metrica.refresh_from_db()
        self.assertEqual(self.metrica.desconto_tp_curto, Decimal("3.50"))

    def test_erro_de_campo_nao_salva_e_mostra_resumo(self):
        r = self.client.post(self.url, dados_post(self.metrica, desconto_tp_curto="150"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Não foi possível salvar")
        self.assertContains(r, "Desconto máximo (%) para TP até o limite")
        self.metrica.refresh_from_db()
        self.assertEqual(self.metrica.desconto_tp_curto, Decimal("3.00"))

    def test_escala_repetida_mostra_mensagem_clara(self):
        EscalaQuantidade.objects.filter(metrica=self.metrica).delete()
        d = dados_post(self.metrica)
        d.update({"esc-TOTAL_FORMS": "2", "esc-0-qtd_minima": "2", "esc-0-acrescimo": "1",
                  "esc-1-qtd_minima": "2", "esc-1-acrescimo": "3"})
        for k in ("esc-0-id", "esc-1-id", "esc-0-metrica", "esc-1-metrica"):
            d.pop(k, None)
        r = self.client.post(self.url, d)
        self.assertContains(r, "foi informada mais de uma vez")
        self.assertEqual(EscalaQuantidade.objects.filter(metrica=self.metrica).count(), 0)

    def test_faixa_com_tp_final_menor_que_inicial(self):
        d = dados_post(self.metrica, **{"fx-TOTAL_FORMS": "1", "fx-0-descricao": "x", "fx-0-tp_min": "60",
                                         "fx-0-tp_max": "40", "fx-0-acrescimo": "1", "fx-0-entra_no_escalonamento": "on"})
        d.pop("fx-0-id", None)
        d.pop("fx-0-metrica", None)
        r = self.client.post(self.url, d)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "TP final não pode ser menor que o TP inicial")
        self.assertEqual(FaixaTempoPatio.objects.filter(metrica=self.metrica).count(), 0)

    def test_escalas_e_faixas_sao_salvas(self):
        d = dados_post(self.metrica, **{"fx-TOTAL_FORMS": "1", "fx-0-descricao": "45 a 60", "fx-0-tp_min": "45",
                                         "fx-0-tp_max": "60", "fx-0-acrescimo": "1,5", "fx-0-entra_no_escalonamento": "on"})
        d.pop("fx-0-id", None)
        d.pop("fx-0-metrica", None)
        self.client.post(self.url, d)
        f = FaixaTempoPatio.objects.get(metrica=self.metrica)
        self.assertEqual((f.tp_min, f.tp_max, f.acrescimo, f.entra_no_escalonamento), (45, 60, Decimal("1.50"), True))

    def test_previa_reflete_a_metrica_salva(self):
        self.client.post(self.url, dados_post(self.metrica, desconto_tp_curto="3,5", desconto_tp_longo="4"))
        r = self.client.get(self.url)
        linhas = {linha["tp"]: linha["valores"] for linha in r.context["previa"]}
        self.assertEqual(linhas[10][0], Decimal("3.5"))  # TP curto, 1 veículo
        self.assertEqual(linhas[90][0], Decimal("4"))    # TP longo, 1 veículo

    def test_abas_presentes(self):
        r = self.client.get(self.url)
        for trecho in ('data-aba="regras"', 'data-aba="escalas"', 'data-aba="faixas"', 'data-aba="previa"',
                       'id="painel-regras"', 'id="painel-escalas"'):
            self.assertContains(r, trecho)

    def test_usuario_comum_nao_altera_a_metrica(self):
        self.client.force_login(get_user_model().objects.create_user("vend", password="x"))
        r = self.client.post(self.url, dados_post(self.metrica, desconto_tp_curto="9"))
        self.assertEqual(r.status_code, 302)
        self.metrica.refresh_from_db()
        self.assertEqual(self.metrica.desconto_tp_curto, Decimal("3.00"))


class MetricaModosTests(TestCase):
    def setUp(self):
        self.coord = get_user_model().objects.create_user("coord3", password="x", is_staff=True)
        self.client.force_login(self.coord)
        self.url = reverse("stok:metrica_nova")
        self.client.get(self.url)
        self.metrica = Metrica.objects.get(data=timezone.localdate())

    def test_abre_em_visualizar_com_previa_primeiro(self):
        html = self.client.get(self.url).content.decode()
        self.assertIn('data-modo="visualizar"', html)
        self.assertIn('data-aba-inicial="regras"', html)  # sem erro, a inicial é prévia pelo componente
        self.assertLess(html.index('data-aba="previa"'), html.index('data-aba="regras"'))
        self.assertIn("data-entrar-edicao", html)
        self.assertIn("Retornar", html)
        self.assertIn('data-so-editar hidden', html)  # botões Cancelar/Salvar começam ocultos

    def test_rodape_tem_os_dois_grupos_de_botoes(self):
        html = self.client.get(self.url).content.decode()
        self.assertIn("data-so-visualizar", html)
        self.assertIn("data-so-editar", html)
        self.assertIn("data-cancelar-edicao", html)
        self.assertIn('type="submit"', html)

    def test_salvar_pelo_modal_volta_para_visualizar(self):
        r = self.client.post(self.url, dados_post(self.metrica, desconto_tp_curto="4,5"),
                             HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        html = r.content.decode()
        self.assertIn('id="modal-form-wrapper"', html)
        self.assertIn('data-modo="visualizar"', html)
        self.assertIn("Métrica salva", html)
        self.metrica.refresh_from_db()
        self.assertEqual(self.metrica.desconto_tp_curto, Decimal("4.50"))

    def test_salvar_sem_ajax_redireciona(self):
        r = self.client.post(self.url, dados_post(self.metrica, desconto_tp_curto="4"))
        self.assertRedirects(r, reverse("stok:estoque"), fetch_redirect_response=False)

    def test_erro_mantem_o_modo_editar_com_a_aba_do_erro(self):
        r = self.client.post(self.url, dados_post(self.metrica, desconto_tp_curto="150"),
                             HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        html = r.content.decode()
        self.assertIn('data-modo="editar"', html)
        self.assertIn('data-aba-inicial="regras"', html)
