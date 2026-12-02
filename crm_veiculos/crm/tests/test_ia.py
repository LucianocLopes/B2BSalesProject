import sys
from decimal import Decimal
from types import SimpleNamespace
from unittest import mock

from django.test import TestCase, override_settings
from django.utils import timezone

from crm.models import Atendimento, Decisor, Resposta, Visita
from crm.services import _contexto, _regras, analisar_empresa
from .factories import criar_empresa, criar_interacao, criar_metrica, criar_roteiro, criar_veiculo


def anthropic_falso(texto="Análise X", erro=None):
    fake = mock.MagicMock()
    criar = fake.Anthropic.return_value.messages.create
    if erro:
        criar.side_effect = erro
    else:
        criar.return_value = SimpleNamespace(content=[SimpleNamespace(text=texto)])
    return fake


@override_settings(ANTHROPIC_API_KEY="")
class RegrasTests(TestCase):
    def test_sem_chave_usa_regras(self):
        texto, fonte = analisar_empresa(criar_empresa())
        self.assertEqual(fonte, "regras")
        self.assertIn("Canal recomendado", texto)
        self.assertIn("ANTHROPIC_API_KEY", texto)

    def test_sem_visitas_sugere_visita(self):
        self.assertIn("visita presencial", _regras(criar_empresa()))

    def test_com_visita_e_contato_recente_sugere_ligacao(self):
        e = criar_empresa()
        Visita.objects.create(empresa=e)
        criar_interacao(e, dias=10)
        self.assertIn("ligação telefônica", _regras(e))

    def test_contato_antigo_volta_a_sugerir_visita(self):
        e = criar_empresa()
        Visita.objects.create(empresa=e)
        criar_interacao(e, dias=90)
        self.assertIn("visita presencial", _regras(e))

    def test_menciona_proximo_roteiro(self):
        e = criar_empresa()
        self.assertIn("nenhum cadastrado", _regras(e))
        criar_roteiro(ciclo=1, nome="Descoberta")
        e = criar_empresa(razao_social="Outra")
        Visita.objects.create(empresa=e)
        criar_interacao(e, dias=5)
        self.assertIn("Ciclo 1 — Descoberta", _regras(e))


class ContextoTests(TestCase):
    def setUp(self):
        self.e = criar_empresa(nome_fantasia="Via Certa", tipo_negocio="locadora", segmento="Frota de aplicativo",
                               cidade="Goiânia", uf="GO")

    def test_empresa_sem_historico(self):
        c = _contexto(self.e)
        self.assertIn("Via Certa", c)
        self.assertIn("Tipo: Pequena locadora", c)
        self.assertIn("Frota de aplicativo", c)
        self.assertIn("Decisores: não cadastrados", c)
        self.assertIn("sem histórico", c)
        self.assertIn("nenhuma métrica definida", c)
        self.assertIn("Estoque atual (preço mínimo para 1 unidade):\n- vazio", c)

    def test_inclui_decisores_historico_e_visitas(self):
        Decisor.objects.create(empresa=self.e, nome="Marcos", cargo="Sócio", papel_na_compra="decide")
        criar_interacao(self.e, dias=3, resumo="Falamos de renovação", resposta_cliente="Quer 5 carros")
        Visita.objects.create(empresa=self.e, espaco_fisico="Pátio coberto", referencias="Compra da Alfa")
        c = _contexto(self.e)
        for trecho in ("Marcos", "decide", "Falamos de renovação", "Quer 5 carros", "Pátio coberto", "Compra da Alfa"):
            self.assertIn(trecho, c)

    def test_inclui_roteiros_respondidos_e_lacunas(self):
        r1 = criar_roteiro(ciclo=1, nome="Descoberta", perguntas=[("sim_nao", "Decide a compra?"), ("texto", "Qual a frota?")])
        p1, p2 = r1.perguntas.all()
        a = Atendimento.objects.create(empresa=self.e, roteiro=r1, observacoes="Cliente atencioso")
        Resposta.objects.create(atendimento=a, pergunta=p1, pergunta_texto=p1.texto, valor="Sim")
        Resposta.objects.create(atendimento=a, pergunta=p2, pergunta_texto=p2.texto, valor="")
        criar_roteiro(ciclo=2, nome="Necessidades", perguntas=[("texto", "Qual o orçamento?")])
        c = _contexto(self.e)
        self.assertIn("Roteiro ciclo 1 'Descoberta'", c)
        self.assertIn("Decide a compra?: Sim", c)
        self.assertIn("Cliente atencioso", c)
        self.assertIn("Perguntas dos roteiros ainda SEM resposta: Qual a frota?", c)
        self.assertIn("Próximo roteiro previsto: ciclo 2 'Necessidades'", c)
        self.assertIn("Qual o orçamento?", c)

    def test_estoque_com_regras_e_preco_minimo(self):
        criar_metrica()
        criar_veiculo(marca="Fiat", modelo="Strada", cor="Branca", km=1000, tempo_patio=45, categoria="Utilitário",
                      loja="Loja Centro", valor_chamada=Decimal("50000"), desconto_tecnico=Decimal("2000"))
        c = _contexto(self.e)
        self.assertIn("Regras de desconto vigentes: TP até 30 dias: desconto máx. 3,00%", c)
        self.assertIn("2+ un.: +1,00%", c)
        self.assertIn("Fiat Strada Branca 1000km TP 45d", c)
        self.assertIn("chamada c/ DT R$ 48000.00", c)
        self.assertIn("desc. máx. 3.00% (1 un.)", c)
        self.assertIn("(Utilitário, Loja Centro)", c)

    def test_veiculo_sem_cadastros_auxiliares(self):
        criar_veiculo(marca=None, categoria=None, loja=None, empresa=None, modelo="Solto")
        self.assertIn("Solto", _contexto(self.e))

    def test_ignora_veiculos_inativos(self):
        criar_veiculo(modelo="Inativo", ativo=False)
        self.assertNotIn("Inativo", _contexto(self.e))

    def test_limita_historico_a_10_e_estoque_a_40(self):
        for i in range(12):
            criar_interacao(self.e, dias=i)
        for i in range(45):
            criar_veiculo(modelo=f"M{i:02d}")
        c = _contexto(self.e)
        self.assertEqual(c.count("| Respostas:"), 10)
        self.assertEqual(c.count("km TP"), 40)


class ChamadaIATests(TestCase):
    def test_chamada_com_chave_retorna_texto_da_ia(self):
        e = criar_empresa(nome_fantasia="Via Certa", tipo_negocio="locadora")
        fake = anthropic_falso("Análise completa")
        with mock.patch.dict(sys.modules, {"anthropic": fake}), \
                override_settings(ANTHROPIC_API_KEY="chave", ANTHROPIC_MODEL="modelo-x"):
            texto, fonte = analisar_empresa(e)
        self.assertEqual((texto, fonte), ("Análise completa", "ia"))
        fake.Anthropic.assert_called_once_with(api_key="chave")
        kw = fake.Anthropic.return_value.messages.create.call_args.kwargs
        self.assertEqual(kw["model"], "modelo-x")
        self.assertEqual(kw["max_tokens"], 1200)
        self.assertIn("lojas de veículos", kw["system"])
        self.assertIn("Lacunas de informação", kw["system"])
        self.assertIn("Via Certa", kw["messages"][0]["content"])
        self.assertEqual(kw["messages"][0]["role"], "user")

    def test_falha_da_api_cai_para_regras(self):
        fake = anthropic_falso(erro=RuntimeError("sem rede"))
        with mock.patch.dict(sys.modules, {"anthropic": fake}), override_settings(ANTHROPIC_API_KEY="chave"):
            texto, fonte = analisar_empresa(criar_empresa())
        self.assertEqual(fonte, "regras")
        self.assertIn("Erro ao chamar a IA: sem rede", texto)
        self.assertIn("Canal recomendado", texto)
