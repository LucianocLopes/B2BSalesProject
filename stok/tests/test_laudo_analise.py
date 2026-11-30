from pathlib import Path

from django.test import SimpleTestCase

from stok.laudo_analise import analisar_texto, formatar, pontos_para_verificar

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "laudos"


def carregar(nome):
    return (FIXTURES / f"{nome}.txt").read_text(encoding="utf-8")


class SituacaoEObservacaoTests(SimpleTestCase):
    def test_situacao_de_cada_laudo(self):
        self.assertEqual(analisar_texto(carregar("aprovado"))["situacao"], "APROVADO")
        self.assertEqual(analisar_texto(carregar("apontamento"))["situacao"], "APROVADO COM APONTAMENTO")
        self.assertEqual(analisar_texto(carregar("nao_conforme"))["situacao"], "NÃO CONFORME")

    def test_observacao_nada_consta_vira_sem_observacao(self):
        self.assertEqual(analisar_texto(carregar("apontamento"))["observacao"], "")

    def test_observacao_real_e_lida(self):
        self.assertEqual(analisar_texto(carregar("aprovado"))["observacao"], "CARRO NÃO POSSUI CLRV")
        self.assertIn("REPARADOS DEFORMADOS", analisar_texto(carregar("nao_conforme"))["observacao"])


class ClassificacaoTests(SimpleTestCase):
    def test_sem_avarias_aparentes_nao_e_problema(self):
        itens = analisar_texto(carregar("aprovado"))["itens"]
        sem = [i for i in itens if i["valor"] == "SEM AVARIAS APARENTES"]
        self.assertTrue(sem)
        self.assertTrue(all(i["sev"] == "ok" for i in sem))

    def test_estrutura_amassada_e_critica(self):
        itens = analisar_texto(carregar("nao_conforme"))["itens"]
        caixa = [i for i in itens if "CAIXA DE RODA TRASEI. ESQ." in i["item"]]
        self.assertEqual(caixa[0]["sev"], "critico")

    def test_restricao_no_crlv_e_critica(self):
        itens = analisar_texto(carregar("apontamento"))["itens"]
        self.assertTrue(any(i["item"] == "CRLV / pesquisa" and i["sev"] == "critico" for i in itens))

    def test_nao_funcional_e_atencao(self):
        itens = analisar_texto(carregar("apontamento"))["itens"]
        ar = [i for i in itens if i["item"].upper().startswith("AR CONDICIONADO")]
        self.assertEqual(ar[0]["sev"], "atencao")


class TextoFinalTests(SimpleTestCase):
    def test_aprovado_com_observacao(self):
        texto = formatar(analisar_texto(carregar("aprovado")))
        self.assertTrue(texto.startswith("Laudo analisado está Aprovado mas possui observações de carro não possui clrv."))
        self.assertIn("Possui alguns pontos para verificar como", texto)
        self.assertIn("avaria(s) estética(s) leve(s) até 10 cm", texto)

    def test_apontamento_sem_observacao_mas_com_restricao(self):
        texto = formatar(analisar_texto(carregar("apontamento")))
        self.assertTrue(texto.startswith("Laudo analisado está Aprovado com apontamentos, sem observações descritas."))
        self.assertIn("crlv / pesquisa (restrição tributária/bloqueios diversos)", texto)
        self.assertIn("ar condicionado. (não funcional)", texto)

    def test_nao_conforme_com_observacao(self):
        texto = formatar(analisar_texto(carregar("nao_conforme")))
        self.assertTrue(texto.startswith("Laudo analisado não conforme e consta a seguinte observação"))
        self.assertIn("caixa de roda trasei. esq. (amassado/avariado/trincado)", texto)

    def test_aprovado_sem_observacao_e_sem_pontos(self):
        analise = {"situacao": "APROVADO", "observacao": "", "itens": []}
        self.assertEqual(formatar(analise), "Laudo analisado está Aprovado, sem observações descritas. "
                                            "Não há pontos adicionais para verificar.")

    def test_pontos_sem_repeticao(self):
        analise = analisar_texto(carregar("nao_conforme"))
        pontos = pontos_para_verificar(analise)
        self.assertEqual(len(pontos), len(set(pontos)))


class PneusTests(SimpleTestCase):
    def test_regras_de_estado_do_pneu(self):
        from stok.laudo_analise import estado_pneu
        self.assertEqual(estado_pneu("EM BOAS CONDIÇÕES (TWI IGUAL OU MAIOR QUE 1,6 MM)"), "bom")
        self.assertEqual(estado_pneu("DESGASTADO OU DANIFICADO (OU TWI MENOR QUE 1,6 MM)"), "ruim")
        self.assertEqual(estado_pneu("AUSENTE/AVARIADO"), "ausente")
        self.assertEqual(estado_pneu("DESGASTADO"), "regular")

    def test_pneus_do_aprovado(self):
        from stok.laudo_analise import resumo_pneus
        self.assertEqual(resumo_pneus(analisar_texto(carregar("aprovado"))),
                         "Pneus dianteiros bons e traseiros bons; estepe bom.")

    def test_pneus_nao_viram_pontos_separados(self):
        pontos = pontos_para_verificar(analisar_texto(carregar("apontamento")))
        self.assertFalse(any("pneu" in p for p in pontos))

    def test_pneu_regular_e_misto_por_lado(self):
        from stok.laudo_analise import resumo_pneus
        analise = {"itens": [
            {"secao": "PNEUS VEÍCULOS LEVES", "item": "PNEU DIANTEIRO DIREITO", "valor": "DESGASTADO"},
            {"secao": "PNEUS VEÍCULOS LEVES", "item": "PNEU DIANTEIRO ESQUERDO", "valor": "EM BOAS CONDIÇÕES"},
        ]}
        self.assertEqual(resumo_pneus(analise), "Pneus dianteiros: direito regular, esquerdo bom.")
