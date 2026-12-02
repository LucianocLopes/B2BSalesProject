import json
from decimal import Decimal as D
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from crm.precificacao import Regras
from crm.services import simular_valores
from .factories import criar_metrica, criar_usuario, criar_veiculo

ESC = ((1, D("0")), (2, D("1")), (3, D("2")))
REGRA = Regras(limite_tp=30, desc_curto=D("3"), desc_longo=D("3"), escalas=ESC)


def v(tp, tabela="50000", pk=1):
    return SimpleNamespace(pk=pk, tempo_patio=tp, valor_chamada_com_desconto=D(tabela))


class SimularValoresTests(SimpleTestCase):
    def test_comeca_sem_desconto_quando_pedido_e_zero(self):
        r = simular_valores([(v(10), "0")], REGRA)
        self.assertEqual(r["itens"][0]["aplicado"], "0.00")
        self.assertEqual(r["itens"][0]["preco"], "50000.00")

    def test_aplica_o_desconto_digitado_ate_o_maximo(self):
        r = simular_valores([(v(10), "2,5")], REGRA)
        self.assertEqual((r["itens"][0]["aplicado"], r["itens"][0]["preco"], r["itens"][0]["aviso"]),
                         ("2.50", "48750.00", ""))

    def test_limita_ao_maximo_da_metrica_e_avisa(self):
        r = simular_valores([(v(10), "9")], REGRA)
        item = r["itens"][0]
        self.assertEqual((item["aplicado"], item["limite"]), ("3.00", "3.00"))
        self.assertIn("Limitado", item["aviso"])
        self.assertEqual(item["preco"], "48500.00")

    def test_lote_muda_o_maximo_conforme_a_quantidade(self):
        um = simular_valores([(v(45, pk=1), "0")], REGRA)["itens"][0]["limite"]
        tres = simular_valores([(v(45, pk=1), "0"), (v(45, pk=2), "0"), (v(45, pk=3), "0")], REGRA)["itens"][0]["limite"]
        self.assertEqual((um, tres), ("3.00", "5.00"))

    def test_tp_curto_nao_escalona_mesmo_no_lote(self):
        r = simular_valores([(v(10, pk=1), "9"), (v(10, pk=2), "9"), (v(10, pk=3), "9")], REGRA)
        self.assertEqual({i["limite"] for i in r["itens"]}, {"3.00"})

    def test_negativo_vira_zero(self):
        item = simular_valores([(v(10), "-4")], REGRA)["itens"][0]
        self.assertEqual((item["aplicado"], item["aviso"] != ""), ("0.00", True))

    def test_entrada_invalida_vira_zero_com_aviso(self):
        for ruim in ("abc", "NaN", None, ""):
            item = simular_valores([(v(10), ruim)], REGRA)["itens"][0]
            self.assertEqual(item["aplicado"], "0.00", ruim)

    def test_sem_regras_nao_ha_desconto(self):
        item = simular_valores([(v(10), "5")], Regras())["itens"][0]
        self.assertEqual((item["limite"], item["aplicado"]), ("0.00", "0.00"))

    def test_devolve_valor_minimo_e_margem_sobre_a_fipe(self):
        veiculo = SimpleNamespace(pk=1, tempo_patio=10, valor_chamada_com_desconto=D("50000"), valor_fipe=D("60000"))
        item = simular_valores([(veiculo, "0")], REGRA)["itens"][0]
        self.assertEqual((item["minimo"], item["margem_valor"], item["margem_pct"]), ("50000.00", "10000.00", "16.67"))

    def test_desconto_adicional_reduz_o_minimo_e_a_margem(self):
        veiculo = SimpleNamespace(pk=1, tempo_patio=10, valor_chamada_com_desconto=D("50000"), valor_fipe=D("50000"))
        item = simular_valores([(veiculo, "2")], REGRA)["itens"][0]
        self.assertEqual((item["minimo"], item["margem_valor"], item["margem_pct"]), ("49000.00", "1000.00", "2.00"))

    def test_sem_metrica_informa_o_motivo(self):
        veiculo = SimpleNamespace(pk=1, tempo_patio=10, valor_chamada_com_desconto=D("50000"), valor_fipe=D("50000"))
        item = simular_valores([(veiculo, "2")], Regras())["itens"][0]
        self.assertEqual(item["aplicado"], "0.00")
        self.assertIn("métrica vigente", item["aviso"])

    def test_margem_sem_fipe_e_traco(self):
        veiculo = SimpleNamespace(pk=1, tempo_patio=10, valor_chamada_com_desconto=D("50000"), valor_fipe=D("0"))
        item = simular_valores([(veiculo, "0")], REGRA)["itens"][0]
        self.assertEqual((item["margem_valor"], item["margem_pct"]), ("—", "—"))

    def test_quantidade_informada(self):
        self.assertEqual(simular_valores([(v(10, pk=i), "0") for i in range(4)], REGRA)["qtd"], 4)

    def test_nao_altera_o_veiculo(self):
        veiculo = v(45)
        simular_valores([(veiculo, "3")], REGRA)
        self.assertEqual(veiculo.valor_chamada_com_desconto, D("50000"))


class MargemTests(SimpleTestCase):
    def test_margem_detalhe(self):
        from crm.services import margem_detalhe
        self.assertEqual(margem_detalhe(D("50000"), D("60000")), (D("10000.00"), D("16.67")))  # 10000 ÷ 60000 × 100
        self.assertEqual(margem_detalhe(D("60000"), D("60000")), (D("0.00"), D("0.00")))
        self.assertEqual(margem_detalhe(D("65000"), D("60000")), (D("-5000.00"), D("-8.33")))
        self.assertEqual(margem_detalhe(D("1"), D("0")), (None, None))


class EndpointCalcularTests(TestCase):
    def setUp(self):
        self.user = criar_usuario()
        self.client.force_login(self.user)
        criar_metrica()
        self.a = criar_veiculo(tempo_patio=45, valor_chamada=D("52000"), desconto_tecnico=D("2000"))
        self.b = criar_veiculo(tempo_patio=45, valor_chamada=D("40000"), desconto_tecnico=D("0"))
        self.url = reverse("estoque_calcular")

    def post(self, payload, **kw):
        return self.client.post(self.url, json.dumps(payload), content_type="application/json", **kw)

    def test_recalcula_os_itens_enviados(self):
        r = self.post({"itens": [{"id": self.a.pk, "desconto": "5"}, {"id": self.b.pk, "desconto": "0"}]})
        self.assertEqual(r.status_code, 200)
        dados = r.json()
        self.assertEqual(dados["qtd"], 2)
        por_id = {i["id"]: i for i in dados["itens"]}
        # lote de 2, TP 45 (acima do limite): 3% base + 1% do escalonamento = máximo 4%
        self.assertEqual(por_id[self.a.pk]["limite"], "4.00")
        self.assertEqual(por_id[self.a.pk]["aplicado"], "4.00")  # pedido de 5% foi limitado
        self.assertIn("Limitado", por_id[self.a.pk]["aviso"])
        self.assertEqual(por_id[self.a.pk]["preco"], "48000.00")  # 50000 com 4% de desconto
        self.assertEqual(por_id[self.b.pk]["preco"], "40000.00")  # sem desconto pedido

    def test_sem_login_redireciona(self):
        self.client.logout()
        self.assertEqual(self.post({"itens": []}).status_code, 302)

    def test_metodo_get_nao_e_permitido(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_json_invalido(self):
        self.assertEqual(self.client.post(self.url, "{não é json", content_type="application/json").status_code, 400)
        self.assertEqual(self.post({"sem_itens": 1}).status_code, 400)
        self.assertEqual(self.post({"itens": [{"id": "abc"}]}).status_code, 400)

    def test_ids_de_outros_veiculos_sao_ignorados(self):
        inativo = criar_veiculo(ativo=False)
        r = self.post({"itens": [{"id": self.a.pk, "desconto": "0"}, {"id": inativo.pk, "desconto": "0"}, {"id": 99999, "desconto": "0"}]})
        self.assertEqual(r.json()["qtd"], 1)

    def test_lista_de_itens_vazia(self):
        self.assertEqual(self.post({"itens": []}).json(), {"qtd": 0, "itens": []})

    def test_tela_de_estoque_tem_legenda_e_botao(self):
        from crm.models import StatusLaudo
        from crm.services import status_laudo_por_codigo
        status_laudo_por_codigo()
        r = self.client.get(reverse("estoque"))
        self.assertContains(r, "Atualizar cálculo")
        self.assertContains(r, "Apontamento")
        self.assertContains(r, "Preço final")
        self.assertContains(r, "Margem")
        self.assertEqual(StatusLaudo.objects.count(), 4)
