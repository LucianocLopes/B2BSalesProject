from io import StringIO

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from crm.management.commands.seed_roteiros import ROTEIROS
from crm.models import TIPOS_NEGOCIO, Atendimento, Pergunta, Roteiro
from crm.roteiros_segmentos import ROTEIROS_SEGMENTOS
from crm.services import proximo_roteiro
from .factories import criar_empresa, criar_roteiro


def feito(empresa, roteiro):
    return Atendimento.objects.create(empresa=empresa, roteiro=roteiro)


class ProximoRoteiroTests(TestCase):
    def setUp(self):
        self.e = criar_empresa()

    def test_sem_roteiros_retorna_none(self):
        self.assertIsNone(proximo_roteiro(self.e))

    def test_comeca_no_primeiro_ciclo(self):
        r1 = criar_roteiro(ciclo=1)
        criar_roteiro(ciclo=2)
        self.assertEqual(proximo_roteiro(self.e), r1)

    def test_avanca_para_o_ciclo_seguinte(self):
        r1, r2 = criar_roteiro(ciclo=1), criar_roteiro(ciclo=2)
        feito(self.e, r1)
        self.assertEqual(proximo_roteiro(self.e), r2)

    def test_repete_o_ultimo_ciclo_como_manutencao(self):
        r1, r2 = criar_roteiro(ciclo=1), criar_roteiro(ciclo=2)
        feito(self.e, r1)
        feito(self.e, r2)
        self.assertEqual(proximo_roteiro(self.e), r2)

    def test_avanco_e_por_empresa(self):
        r1, r2 = criar_roteiro(ciclo=1), criar_roteiro(ciclo=2)
        feito(criar_empresa(razao_social="Outra"), r1)
        self.assertEqual(proximo_roteiro(self.e), r1)

    def test_filtra_por_canal(self):
        lig = criar_roteiro(ciclo=1, canal="ligacao")
        vis = criar_roteiro(ciclo=2, canal="visita")
        self.assertEqual(proximo_roteiro(self.e, "ligacao"), lig)
        self.assertEqual(proximo_roteiro(self.e, "visita"), vis)

    def test_canal_ambos_serve_aos_dois(self):
        amb = criar_roteiro(ciclo=1, canal="ambos")
        self.assertEqual(proximo_roteiro(self.e, "ligacao"), amb)
        self.assertEqual(proximo_roteiro(self.e, "visita"), amb)

    def test_ignora_roteiros_inativos(self):
        criar_roteiro(ciclo=1, ativo=False)
        ativo = criar_roteiro(ciclo=2)
        self.assertEqual(proximo_roteiro(self.e), ativo)

    def test_prefere_roteiro_do_tipo_da_empresa(self):
        criar_roteiro(ciclo=1, tipo="todos", nome="Geral")
        espec = criar_roteiro(ciclo=1, tipo="locadora", nome="Locadora")
        e = criar_empresa(razao_social="Loc", tipo_negocio="locadora")
        self.assertEqual(proximo_roteiro(e), espec)

    def test_sem_roteiro_especifico_usa_o_geral(self):
        geral = criar_roteiro(ciclo=1, tipo="todos")
        criar_roteiro(ciclo=1, tipo="locadora")
        e = criar_empresa(razao_social="Oficina", tipo_negocio="oficina")
        self.assertEqual(proximo_roteiro(e), geral)

    def test_empresa_sem_tipo_nao_recebe_roteiro_especifico(self):
        criar_roteiro(ciclo=1, tipo="locadora")
        self.assertIsNone(proximo_roteiro(self.e))
        geral = criar_roteiro(ciclo=1, tipo="todos")
        self.assertEqual(proximo_roteiro(self.e), geral)


class EstruturaDosRoteirosPadraoTests(SimpleTestCase):
    def test_cinco_tipos_com_quatro_ciclos(self):
        self.assertEqual(len(ROTEIROS_SEGMENTOS), 20)
        for tipo, _ in TIPOS_NEGOCIO:
            ciclos = sorted(r["ciclo"] for r in ROTEIROS_SEGMENTOS if r["tipo_negocio"] == tipo)
            self.assertEqual(ciclos, [1, 2, 3, 4], tipo)

    def test_canais_por_ciclo(self):
        esperado = {1: "ligacao", 2: "ligacao", 3: "visita", 4: "ambos"}
        for r in ROTEIROS_SEGMENTOS:
            self.assertEqual(r["canal"], esperado[r["ciclo"]], r["nome"])

    def test_perguntas_validas(self):
        for r in list(ROTEIROS_SEGMENTOS) + ROTEIROS:
            self.assertTrue(r["perguntas"], r["nome"])
            for q in r["perguntas"]:
                tipo, texto = q[0], q[1]
                self.assertIn(tipo, ("sim_nao", "opcoes", "texto"))
                self.assertLessEqual(len(texto), 300)
                if tipo == "opcoes":
                    self.assertGreaterEqual(len(q[2].splitlines()), 2, texto)

    def test_nomes_unicos(self):
        nomes = [r["nome"] for r in list(ROTEIROS_SEGMENTOS) + ROTEIROS]
        self.assertEqual(len(nomes), len(set(nomes)))

    def test_todo_roteiro_tem_abertura_e_encerramento(self):
        for r in list(ROTEIROS_SEGMENTOS) + ROTEIROS:
            self.assertTrue(r["abertura"] and r["encerramento"], r["nome"])


class SeedRoteirosTests(TestCase):
    def rodar(self):
        call_command("seed_roteiros", stdout=StringIO())

    def test_cria_roteiros_gerais_e_por_tipo(self):
        self.rodar()
        self.assertEqual(Roteiro.objects.count(), len(ROTEIROS) + len(ROTEIROS_SEGMENTOS))
        self.assertEqual(Roteiro.objects.filter(tipo_negocio="todos").count(), len(ROTEIROS))
        for tipo, _ in TIPOS_NEGOCIO:
            self.assertEqual(Roteiro.objects.filter(tipo_negocio=tipo).count(), 4)

    def test_cria_as_perguntas(self):
        self.rodar()
        esperado = sum(len(r["perguntas"]) for r in list(ROTEIROS) + list(ROTEIROS_SEGMENTOS))
        self.assertEqual(Pergunta.objects.count(), esperado)

    def test_e_idempotente_mesmo_rodando_duas_vezes_no_mesmo_processo(self):
        self.rodar()
        total_r, total_p = Roteiro.objects.count(), Pergunta.objects.count()
        self.rodar()
        self.assertEqual((Roteiro.objects.count(), Pergunta.objects.count()), (total_r, total_p))

    def test_nao_sobrescreve_edicoes_do_usuario(self):
        self.rodar()
        r = Roteiro.objects.get(nome="Pequena locadora — Descoberta")
        r.objetivo = "Editado"
        r.save()
        self.rodar()
        r.refresh_from_db()
        self.assertEqual(r.objetivo, "Editado")

    def test_tipos_de_pergunta_e_opcoes_gravados(self):
        self.rodar()
        p = Pergunta.objects.get(roteiro__nome="Loja de veículos — Descoberta", texto="Giro médio do estoque")
        self.assertEqual(p.tipo, "opcoes")
        self.assertIn("Mais de 90 dias", p.lista_opcoes())
        sn = Pergunta.objects.get(roteiro__nome="Loja de veículos — Descoberta", texto__startswith="Você é o responsável")
        self.assertEqual(sn.tipo, "sim_nao")

    def test_integra_com_proximo_roteiro_por_tipo(self):
        self.rodar()
        casos = {"loja_veiculos": "Loja de veículos", "locadora": "Pequena locadora", "transporte": "Empresa de transporte",
                 "autopecas": "Autopeças", "oficina": "Mecânica / reparadora"}
        for tipo, label in casos.items():
            e = criar_empresa(razao_social=tipo, tipo_negocio=tipo)
            self.assertEqual(proximo_roteiro(e, "ligacao").nome, f"{label} — Descoberta")
            self.assertEqual(proximo_roteiro(e, "visita").nome, f"{label} — Visita e levantamento")

    def test_empresa_sem_tipo_usa_roteiros_gerais(self):
        self.rodar()
        self.assertEqual(proximo_roteiro(criar_empresa()).nome, "Descoberta")
