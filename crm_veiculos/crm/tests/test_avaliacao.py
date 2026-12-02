from decimal import Decimal as D

from django.test import SimpleTestCase

from crm.avaliacao import AvaliacaoPonto as A, LimiteNegociacao, calcular_nota, preco_com_desconto


class NotaTecnicaTests(SimpleTestCase):
    def test_sem_avaliacao_nota_zero(self):
        nota, gasto, texto = calcular_nota([], D("50000"))
        self.assertEqual((nota, gasto), (D("0.0"), D("0")))
        self.assertIn("Sem avaliação", texto)

    def test_tudo_bom_e_sem_gastos_nota_maxima(self):
        nota, gasto, _ = calcular_nota([A("bom", D("0")), A("bom", D("0"))], D("50000"))
        self.assertEqual((nota, gasto), (D("10.0"), D("0")))

    def test_tudo_ruim_e_gastos_altos_nota_minima(self):
        nota, _, _ = calcular_nota([A("ruim", D("50000")), A("ruim", D("50000"))], D("50000"))
        self.assertEqual(nota, D("0.0"))

    def test_quanto_melhor_o_aspecto_maior_a_nota(self):
        n_bom, _, _ = calcular_nota([A("bom", D("1000"))], D("50000"))
        n_reg, _, _ = calcular_nota([A("regular", D("1000"))], D("50000"))
        n_ruim, _, _ = calcular_nota([A("ruim", D("1000"))], D("50000"))
        self.assertGreater(n_bom, n_reg)
        self.assertGreater(n_reg, n_ruim)

    def test_quanto_menor_o_gasto_maior_a_nota(self):
        leve, _, _ = calcular_nota([A("regular", D("500"))], D("50000"))
        pesado, _, _ = calcular_nota([A("regular", D("20000"))], D("50000"))
        self.assertGreater(leve, pesado)

    def test_regular_sem_gasto_nota_intermediaria(self):
        nota, _, _ = calcular_nota([A("regular", D("0"))], D("50000"))
        self.assertEqual(nota, D("7.5"))  # 2,5 do aspecto + 5 dos gastos

    def test_peso_dos_itens_criticos(self):
        leve = calcular_nota([A("bom", D("0"), D("1")), A("ruim", D("0"), D("1"))], D("50000"))[0]
        critico = calcular_nota([A("bom", D("0"), D("1")), A("ruim", D("0"), D("3"))], D("50000"))[0]
        self.assertLess(critico, leve)  # item ruim e crítico pesa mais

    def test_gasto_total_e_soma(self):
        _, gasto, _ = calcular_nota([A("bom", D("100")), A("regular", D("250.50"))], D("50000"))
        self.assertEqual(gasto, D("350.50"))

    def test_gasto_acima_da_referencia_limita_a_zero(self):
        nota, _, _ = calcular_nota([A("bom", D("999999"))], D("50000"))
        self.assertEqual(nota, D("5.0"))  # aspecto perfeito, gastos zeram a parcela de gastos

    def test_sem_referencia_qualquer_gasto_conta_como_maximo(self):
        self.assertEqual(calcular_nota([A("bom", D("1"))], D("0"))[0], D("5.0"))
        self.assertEqual(calcular_nota([A("bom", D("0"))], D("0"))[0], D("10.0"))

    def test_nota_sempre_entre_0_e_10(self):
        for estado in ("bom", "regular", "ruim"):
            for gasto in (D("0"), D("1"), D("10000"), D("10000000")):
                n = calcular_nota([A(estado, gasto)], D("50000"))[0]
                self.assertTrue(D("0") <= n <= D("10"), (estado, gasto, n))

    def test_justificativa_cita_aspecto_e_gastos(self):
        _, _, texto = calcular_nota([A("ruim", D("1200"))], D("50000"))
        self.assertIn("0% do ideal", texto)
        self.assertIn("1 item(ns) ruim(ns)", texto)
        self.assertIn("R$ 1200.00", texto)


class LimiteNegociacaoTests(SimpleTestCase):
    def test_aceita_valores_no_intervalo(self):
        lim = LimiteNegociacao(maximo=D("5"))
        self.assertEqual(lim.validar("0"), D("0"))
        self.assertEqual(lim.validar("3.5"), D("3.5"))
        self.assertEqual(lim.validar(D("5")), D("5"))

    def test_rejeita_acima_do_limite_do_modelo(self):
        with self.assertRaisesMessage(ValueError, "entre 0,00%"):
            LimiteNegociacao(maximo=D("3")).validar("3.01")

    def test_rejeita_negativo(self):
        with self.assertRaises(ValueError):
            LimiteNegociacao(maximo=D("3")).validar("-1")

    def test_preco_com_desconto_arredonda(self):
        self.assertEqual(preco_com_desconto(D("75500"), D("3")), D("73235.00"))
        self.assertEqual(preco_com_desconto(D("75500"), D("0")), D("75500.00"))
        self.assertEqual(preco_com_desconto(D("100"), D("0.5")), D("99.50"))
