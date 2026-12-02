from decimal import Decimal as D
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase

from crm.precificacao import Regras, calcular_desconto, preco_unitario, precificar_lote, resumo_lote
from .factories import criar_metrica

ESC = ((1, D("0")), (2, D("1")), (3, D("2")))
REGRA = Regras(limite_tp=30, desc_curto=D("3"), desc_longo=D("3"), escalas=ESC)


def v(tp, valor="50000"):
    return SimpleNamespace(tempo_patio=tp, valor_chamada_com_desconto=D(valor))


def total(tp, qtd, regras=REGRA):
    return calcular_desconto(tp, qtd, regras).total


class SemMetricaTests(SimpleTestCase):
    def test_sem_regras_nao_ha_desconto(self):
        self.assertEqual(total(100, 5, Regras()), 0)
        self.assertEqual(preco_unitario(v(50, "1000"), Regras()).preco_final, D("1000.00"))


class TempoPatioCurtoTests(SimpleTestCase):
    def test_ate_30_dias_tem_so_o_teto_e_nao_escalona(self):
        for qtd in (1, 2, 3, 10):
            d = calcular_desconto(30, qtd, REGRA)
            self.assertEqual((d.total, d.escala, d.escalonavel), (D("3"), D("0"), False), qtd)

    def test_limite_e_inclusivo(self):
        self.assertFalse(calcular_desconto(30, 3, REGRA).escalonavel)
        self.assertTrue(calcular_desconto(31, 3, REGRA).escalonavel)

    def test_tp_zero(self):
        self.assertEqual(total(0, 3), D("3"))


class TempoPatioLongoTests(SimpleTestCase):
    def test_escalonamento_por_quantidade(self):
        esperado = {1: "3", 2: "4", 3: "5", 4: "5", 10: "5"}
        for qtd, pct in esperado.items():
            self.assertEqual(total(31, qtd), D(pct), qtd)

    def test_componentes_do_desconto(self):
        d = calcular_desconto(45, 2, REGRA)
        self.assertEqual((d.base, d.faixa, d.escala, d.escalonavel), (D("3"), D("0"), D("1"), True))

    def test_bases_diferentes_para_curto_e_longo(self):
        r = Regras(limite_tp=30, desc_curto=D("2"), desc_longo=D("4"), escalas=ESC)
        self.assertEqual(total(10, 1, r), D("2"))
        self.assertEqual(total(40, 1, r), D("4"))

    def test_limite_configuravel(self):
        r = Regras(limite_tp=60, desc_curto=D("3"), desc_longo=D("3"), escalas=ESC)
        self.assertEqual(total(45, 3, r), D("3"))  # agora é "curto"
        self.assertEqual(total(61, 3, r), D("5"))

    def test_sem_escalas_nao_acrescenta(self):
        self.assertEqual(total(40, 5, Regras(desc_longo=D("3"))), D("3"))


class EscalonadoParaTodosTests(SimpleTestCase):
    def test_dia_com_escalonamento_para_todos(self):
        r = Regras(limite_tp=30, desc_curto=D("3"), desc_longo=D("3"), escalonado_para_todos=True, escalas=ESC)
        self.assertEqual(total(10, 3, r), D("5"))
        self.assertEqual(total(10, 2, r), D("4"))
        self.assertEqual(total(10, 1, r), D("3"))


class FaixaTempoPatioTests(SimpleTestCase):
    def regra(self, *faixas, **kw):
        return Regras(limite_tp=30, desc_curto=D("3"), desc_longo=D("3"), escalas=ESC, faixas=tuple(faixas), **kw)

    def test_faixa_soma_acrescimo_e_participa_do_escalonamento(self):
        r = self.regra((45, 60, D("1"), True))
        self.assertEqual(total(50, 2, r), D("5"))  # 3 + 1 + 1
        self.assertEqual(total(44, 2, r), D("4"))  # fora da faixa: 3 + 1 (escala)

    def test_limites_da_faixa_sao_inclusivos(self):
        r = self.regra((45, 60, D("1"), True))
        self.assertEqual(calcular_desconto(45, 1, r).faixa, D("1"))
        self.assertEqual(calcular_desconto(60, 1, r).faixa, D("1"))
        self.assertEqual(calcular_desconto(61, 1, r).faixa, D("0"))
        self.assertEqual(calcular_desconto(44, 1, r).faixa, D("0"))

    def test_faixa_fora_do_escalonamento(self):
        r = self.regra((45, 60, D("1"), False))
        d = calcular_desconto(50, 3, r)
        self.assertEqual((d.faixa, d.escala, d.escalonavel, d.total), (D("1"), D("0"), False, D("4")))

    def test_faixa_pode_incluir_tp_curto_no_escalonamento(self):
        r = self.regra((10, 20, D("0.5"), True))
        d = calcular_desconto(15, 3, r)
        self.assertEqual((d.base, d.faixa, d.escala, d.total), (D("3"), D("0.5"), D("2"), D("5.5")))
        self.assertEqual(total(25, 3, r), D("3"))  # TP curto fora da faixa continua sem escalonar

    def test_faixa_aberta_sem_tp_maximo(self):
        r = self.regra((90, None, D("2"), True))
        self.assertEqual(total(500, 1, r), D("5"))
        self.assertEqual(total(89, 1, r), D("3"))

    def test_faixas_se_somam(self):
        r = self.regra((40, 60, D("1"), True), (50, 70, D("0.5"), True))
        self.assertEqual(calcular_desconto(55, 1, r).faixa, D("1.5"))

    def test_exclusao_prevalece_sobre_inclusao(self):
        r = self.regra((40, 60, D("1"), True), (50, 70, D("1"), False))
        d = calcular_desconto(55, 3, r)
        self.assertEqual((d.faixa, d.escala, d.escalonavel), (D("2"), D("0"), False))

    def test_faixa_exclui_mesmo_com_escalonado_para_todos(self):
        r = self.regra((10, 20, D("1"), False), escalonado_para_todos=True)
        self.assertEqual(total(15, 3, r), D("4"))


class PrecoETotaisTests(SimpleTestCase):
    def test_preco_final_aplica_o_desconto_total(self):
        self.assertEqual(preco_unitario(v(40, "47000"), REGRA).preco_final, D("45590.00"))
        itens = precificar_lote([v(40, "47000")] * 3, REGRA)
        self.assertEqual(itens[0].preco_final, D("44650.00"))

    def test_arredonda_meio_centavo_para_cima(self):
        self.assertEqual(preco_unitario(v(40, "0.50"), REGRA).preco_final, D("0.49"))
        self.assertEqual(preco_unitario(v(40, "99.99"), REGRA).preco_final, D("96.99"))

    def test_preco_tabela_e_a_chamada_com_desconto_tecnico(self):
        self.assertEqual(preco_unitario(v(40, "75500"), REGRA).preco_tabela, D("75500"))

    def test_lote_mistura_tempos_de_patio(self):
        a, b = precificar_lote([v(10), v(40)], REGRA)
        self.assertEqual((a.desconto.total, a.preco_final), (D("3"), D("48500.00")))   # TP curto não escalona
        self.assertEqual((b.desconto.total, b.preco_final), (D("4"), D("48000.00")))   # lote de 2: +1%

    def test_quantidade_conta_todos_os_veiculos_do_lote(self):
        itens = precificar_lote([v(10), v(10), v(40)], REGRA)  # 3 carros, só 1 elegível
        self.assertEqual([i.desconto.total for i in itens], [D("3"), D("3"), D("5")])

    def test_lote_vazio(self):
        self.assertEqual(precificar_lote([], REGRA), [])

    def test_resumo_do_lote(self):
        r = resumo_lote(precificar_lote([v(10), v(40)], REGRA))
        self.assertEqual((r["total_tabela"], r["total_final"], r["economia"]),
                         (D("100000"), D("96500.00"), D("3500.00")))


class ResumoTextoTests(SimpleTestCase):
    def test_resumo_basico(self):
        t = REGRA.resumo()
        for trecho in ("TP até 30 dias: desconto máx. 3,00%", "TP acima de 30 dias: 3,00%", "2+ un.: +1,00%",
                       "3+ un.: +2,00%", "somente TP acima de 30 dias"):
            self.assertIn(trecho, t)
        self.assertNotIn("1+ un.", t)  # acréscimo zero não aparece

    def test_resumo_escalonado_para_todos_e_faixas(self):
        r = Regras(escalonado_para_todos=True, escalas=ESC,
                   faixas=((45, 60, D("1"), False), (90, None, D("2"), True)))
        t = r.resumo()
        self.assertIn("para todos os veículos", t)
        self.assertIn("TP 45–60 dias: +1,00% (fora do escalonamento)", t)
        self.assertIn("TP a partir de 90 dias: +2,00% (entra no escalonamento)", t)


class RegrasDeMetricaTests(TestCase):
    def test_sem_metrica(self):
        self.assertEqual(Regras.de(None), Regras())

    def test_carrega_regras_do_banco(self):
        m = criar_metrica(limite_tp=45, curto="2", longo="4", todos=True, escalas=((2, "1.5"),),
                          faixas=((60, None, "1", False),))
        r = Regras.de(m)
        self.assertEqual((r.limite_tp, r.desc_curto, r.desc_longo, r.escalonado_para_todos),
                         (45, D("2"), D("4"), True))
        self.assertEqual(r.escalas, ((2, D("1.50")),))
        self.assertEqual(r.faixas, ((60, None, D("1.00"), False),))

    def test_calculo_com_regras_do_banco(self):
        r = Regras.de(criar_metrica())
        self.assertEqual(calcular_desconto(31, 3, r).total, D("5"))
