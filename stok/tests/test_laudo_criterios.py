from pathlib import Path

from django.test import SimpleTestCase

from stok.laudo_criterios import (APROVADO, REPROVADO, RESTRICAO, avaliar_texto, estado_estrutural,
                                  texto_criterios)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "laudos"


def laudo(texto):
    return (FIXTURES / f"{texto}.txt").read_text(encoding="utf-8")


def sintetico(situacao="APROVADO", observacao="NADA CONSTA", estrutura=(), chassi=(), docs=(), hist=()):
    linhas = ["SITUAÇÃO GERAL", situacao, "OBSERVAÇÃO", observacao, "TESTE FUNCIONAL/ACESSÓRIOS",
              "FUNCIONAMENTO DO VEÍCULO. : FUNCIONAL", "CHASSI .", *chassi,
              "ESTRUTURA VEICULAR", *estrutura, "HIST. VEICULAR (CONF. PESQUISA CONTRATADA):", *hist,
              "DOCUMENTAÇÃO", *docs, "CONST.(ESTÉTICA FRONTAL)", "PARACHOQUE DIANT. : AVARIA ATÉ 10CM/PEQUENAS AVARIAS"]
    return "\n".join(linhas)


class ResultadoDosLaudosTests(SimpleTestCase):
    def test_aprovado_sem_revistoria_e_com_atencao_de_crlv(self):
        r = avaliar_texto(laudo("aprovado"))
        self.assertEqual(r["situacao_manual"], APROVADO)
        self.assertFalse(r["revistoria"])
        self.assertTrue(any("sem CRLV" in a for a in r["atencoes"]))

    def test_apontamento_reprova_por_corrosao_e_sugere_revistoria(self):
        r = avaliar_texto(laudo("apontamento"))
        self.assertEqual(r["situacao_manual"], REPROVADO)
        self.assertTrue(r["revistoria"])
        self.assertIn("sugerir revistoria", r["motivo_revistoria"])
        self.assertTrue(any("corrosão" in i["motivo"] for i in r["reprovacoes"]))

    def test_nao_conforme_reprova_sem_revistoria(self):
        r = avaliar_texto(laudo("nao_conforme"))
        self.assertEqual(r["situacao_manual"], REPROVADO)
        self.assertFalse(r["revistoria"])
        self.assertTrue(any("trinca" in i["motivo"] for i in r["reprovacoes"]))

    def test_restricao_tributaria_e_atencao_e_nao_reprova(self):
        r = avaliar_texto(laudo("apontamento"))
        self.assertTrue(any("restrição tributária" in a for a in r["atencoes"]))
        sem_reprovacao = sintetico(docs=["CRLV/PESQUISA NOVO", "RESTRIÇÃO TRIBUTÁRIA/BLOQUEIOS DIVERSOS"])
        r = avaliar_texto(sem_reprovacao)
        self.assertEqual(r["situacao_manual"], APROVADO)
        self.assertTrue(any("restrição tributária" in a for a in r["atencoes"]))


class CriteriosDoManualTests(SimpleTestCase):
    def test_corrosao_reprova(self):
        self.assertEqual(estado_estrutural("CORROSÃO INICIAL")[0], REPROVADO)
        self.assertEqual(estado_estrutural("PEQUENO REPARO/AVARIA OU CORROSÃO INICIAL")[0], REPROVADO)

    def test_amassado_e_restricao_e_nao_massa_de_reparo(self):
        self.assertEqual(estado_estrutural("AMASSADO/AVARIADO")[0], RESTRICAO)
        self.assertEqual(estado_estrutural("AVARIA ATÉ 10CM")[0], RESTRICAO)
        self.assertEqual(estado_estrutural("PRESENÇA DE MASSA")[0], REPROVADO)

    def test_trinca_e_deformacao_reprovam(self):
        self.assertEqual(estado_estrutural("TRINCADO")[0], REPROVADO)
        self.assertEqual(estado_estrutural("DEFORMADO")[0], REPROVADO)

    def test_sem_avarias_e_aprovado(self):
        self.assertEqual(estado_estrutural("SEM AVARIAS APARENTES")[0], APROVADO)
        self.assertEqual(estado_estrutural("NÃO APLICADO")[0], APROVADO)

    def test_furto_roubo_renajud_positivo_reprova(self):
        r = avaliar_texto(sintetico(docs=["RENAJUD", "RESTRIÇÃO JUDICIAL RENAJUD POSITIVA"]))
        self.assertEqual(r["situacao_manual"], REPROVADO)

    def test_leilao_positivo_reprova(self):
        r = avaliar_texto(sintetico(hist=["VEÍCULO OFERTADO EM LEILÃO, PÁTIO SP"]))
        self.assertEqual(r["situacao_manual"], REPROVADO)

    def test_sinistro_restringe(self):
        r = avaliar_texto(sintetico(hist=["INDÍCIO DE SINISTRO, NÃO LEILÃO"]))
        self.assertEqual(r["situacao_manual"], RESTRICAO)

    def test_divergencia_de_chassi_reprova(self):
        r = avaliar_texto(sintetico(chassi=["NO. CHASSI NA BIN: 9BD111111111111",
                                            "NO. CHASSI NO VEÍCULO: 9BD222222222222",
                                            "NO. CHASSI NO DOCUMENTO: 9BD222222222222"]))
        self.assertEqual(r["situacao_manual"], REPROVADO)

    def test_bin_sem_cadastro_nao_reprova_chassi(self):
        r = avaliar_texto(sintetico(chassi=["NO. CHASSI NA BIN: VEICULO SEM CRLV",
                                            "NO. CHASSI NO VEÍCULO: 9BD222222222222"]))
        self.assertEqual(r["situacao_manual"], APROVADO)


class RevistoriaTests(SimpleTestCase):
    def test_laudo_aprovado_com_reprovacao_do_manual_sugere_revistoria(self):
        texto = sintetico(situacao="APROVADO", estrutura=["LONGARINA DIANTEI. ESQ. : CORROSÃO INICIAL"])
        r = avaliar_texto(texto)
        self.assertEqual(r["situacao_manual"], REPROVADO)
        self.assertTrue(r["revistoria"])
        self.assertIn("o laudo está aprovado", r["motivo_revistoria"])

    def test_laudo_com_apontamento_sem_reprovacao_do_manual_sugere_revistoria(self):
        texto = sintetico(situacao="APROVADO COM APONTAMENTO", observacao="RISCO NA PORTA")
        r = avaliar_texto(texto)
        self.assertEqual(r["situacao_manual"], APROVADO)
        self.assertTrue(r["revistoria"])
        self.assertIn("não determina", r["motivo_revistoria"])

    def test_resultados_iguais_nao_pedem_revistoria(self):
        r = avaliar_texto(sintetico(situacao="APROVADO"))
        self.assertFalse(r["revistoria"])

    def test_texto_do_parecer_traz_revistoria(self):
        texto = texto_criterios(avaliar_texto(laudo("apontamento")))
        self.assertIn("Revistoria sugerida", texto)
        self.assertIn("Pelo Manual de Vistoria Cautelar", texto)
