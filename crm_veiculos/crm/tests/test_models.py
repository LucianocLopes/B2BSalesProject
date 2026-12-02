from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase, override_settings
from django.utils import timezone

from django.core.exceptions import ValidationError
from django.db import models as dj_models

from crm.models import (AnaliseIA, Atendimento, Categoria, Decisor, EmpresaEstoque, EscalaQuantidade, FaixaTempoPatio,
                        Interacao, Loja, Marca, Metrica, Pergunta, Resposta, Roteiro, Veiculo, Visita)
from .factories import (criar_empresa, criar_interacao, criar_metrica, criar_roteiro, criar_usuario, criar_veiculo,
                        envelhecer_empresa)


class EmpresaTests(TestCase):
    def test_str_prefere_nome_fantasia(self):
        self.assertEqual(str(criar_empresa(nome_fantasia="Fantasia")), "Fantasia")

    def test_str_usa_razao_social_sem_fantasia(self):
        self.assertEqual(str(criar_empresa(nome_fantasia="", razao_social="Razão Ltda")), "Razão Ltda")

    def test_ordenacao_por_nome(self):
        criar_empresa(razao_social="B", nome_fantasia="B")
        criar_empresa(razao_social="A", nome_fantasia="A")
        from crm.models import Empresa
        self.assertEqual([str(e) for e in Empresa.objects.all()], ["A", "B"])

    def test_dias_sem_contato_usa_cadastro_quando_nao_ha_interacao(self):
        e = envelhecer_empresa(criar_empresa(), 10)
        self.assertEqual(e.dias_sem_contato, 10)

    def test_empresa_nova_tem_zero_dias(self):
        self.assertEqual(criar_empresa().dias_sem_contato, 0)

    def test_dias_sem_contato_usa_ultima_interacao(self):
        e = envelhecer_empresa(criar_empresa(), 90)
        criar_interacao(e, dias=40)
        criar_interacao(e, dias=5)
        self.assertEqual(e.dias_sem_contato, 5)

    def test_ultima_interacao(self):
        e = criar_empresa()
        self.assertIsNone(e.ultima_interacao)
        criar_interacao(e, dias=9)
        recente = criar_interacao(e, dias=2)
        self.assertEqual(e.ultima_interacao, recente)

    def test_status_ok(self):
        e = criar_empresa()
        criar_interacao(e, dias=10)
        self.assertEqual(e.status_cadencia, "ok")

    def test_status_ok_com_24_dias(self):
        e = criar_empresa()
        criar_interacao(e, dias=24)
        self.assertEqual(e.status_cadencia, "ok")

    def test_status_ligar_a_partir_do_alerta(self):
        e = criar_empresa()
        criar_interacao(e, dias=25)
        self.assertEqual(e.status_cadencia, "ligar")

    def test_status_vencido_aos_30_dias(self):
        e = criar_empresa()
        criar_interacao(e, dias=30)
        self.assertEqual(e.status_cadencia, "vencido")

    @override_settings(CRM_DIAS_ALERTA=10, CRM_DIAS_MAX=15)
    def test_limites_sao_configuraveis(self):
        e = criar_empresa()
        criar_interacao(e, dias=11)
        self.assertEqual(e.status_cadencia, "ligar")
        e2 = criar_empresa(razao_social="Outra")
        criar_interacao(e2, dias=15)
        self.assertEqual(e2.status_cadencia, "vencido")

    def test_agendamento_para_hoje_gera_ligar(self):
        e = criar_empresa()
        criar_interacao(e, dias=1, proximo_contato=timezone.localdate())
        self.assertEqual(e.status_cadencia, "ligar")

    def test_proximo_contato_sem_interacao_e_cadastro_mais_30(self):
        e = criar_empresa()
        self.assertEqual(e.proximo_contato, e.criado_em.date() + timedelta(days=30))

    def test_proximo_contato_padrao_30_dias_apos_ultimo(self):
        e = criar_empresa()
        i = criar_interacao(e, dias=3)
        self.assertEqual(e.proximo_contato, i.data.date() + timedelta(days=30))

    def test_proximo_contato_agendado_antes_do_limite(self):
        e = criar_empresa()
        alvo = timezone.localdate() + timedelta(days=3)
        criar_interacao(e, dias=1, proximo_contato=alvo)
        self.assertEqual(e.proximo_contato, alvo)

    def test_agendamento_alem_de_30_dias_e_limitado(self):
        e = criar_empresa()
        i = criar_interacao(e, dias=1, proximo_contato=timezone.localdate() + timedelta(days=100))
        self.assertEqual(e.proximo_contato, i.data.date() + timedelta(days=30))


class DecisorInteracaoTests(TestCase):
    def test_decisor_str(self):
        e = criar_empresa()
        self.assertEqual(str(Decisor.objects.create(empresa=e, nome="Ana", cargo="Sócia")), "Ana (Sócia)")
        self.assertEqual(str(Decisor.objects.create(empresa=e, nome="Beto")), "Beto")

    def test_interacoes_mais_recentes_primeiro(self):
        e = criar_empresa()
        antiga = criar_interacao(e, dias=10)
        nova = criar_interacao(e, dias=1)
        self.assertEqual(list(e.interacoes.all()), [nova, antiga])

    def test_excluir_decisor_mantem_interacao(self):
        e = criar_empresa()
        d = Decisor.objects.create(empresa=e, nome="Ana")
        i = criar_interacao(e, decisor=d)
        d.delete()
        i.refresh_from_db()
        self.assertIsNone(i.decisor)

    def test_excluir_empresa_remove_dependentes(self):
        e = criar_empresa()
        Decisor.objects.create(empresa=e, nome="Ana")
        criar_interacao(e)
        AnaliseIA.objects.create(empresa=e, texto="x")
        r = criar_roteiro()
        Atendimento.objects.create(empresa=e, roteiro=r)
        e.delete()
        for modelo in (Decisor, Interacao, AnaliseIA, Atendimento):
            self.assertEqual(modelo.objects.count(), 0)

    def test_visita_um_para_um_com_interacao(self):
        e = criar_empresa()
        i = criar_interacao(e, tipo="visita")
        Visita.objects.create(empresa=e, interacao=i)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Visita.objects.create(empresa=e, interacao=i)

    def test_visitas_ordenadas_por_data_desc(self):
        e = criar_empresa()
        v1 = Visita.objects.create(empresa=e, data=timezone.localdate() - timedelta(days=5))
        v2 = Visita.objects.create(empresa=e, data=timezone.localdate())
        self.assertEqual(list(e.visitas.all()), [v2, v1])

    def test_analises_mais_recentes_primeiro(self):
        e = criar_empresa()
        a1 = AnaliseIA.objects.create(empresa=e, texto="1")
        a2 = AnaliseIA.objects.create(empresa=e, texto="2")
        AnaliseIA.objects.filter(pk=a1.pk).update(criado_em=timezone.now() - timedelta(days=1))
        self.assertEqual(e.analises.first(), a2)
        self.assertEqual(a1.fonte, "regras")


class RoteiroModelTests(TestCase):
    def test_str_roteiro(self):
        self.assertEqual(str(criar_roteiro(ciclo=2, nome="Necessidades")), "Ciclo 2 — Necessidades")

    def test_lista_opcoes_ignora_linhas_vazias_e_espacos(self):
        r = criar_roteiro(perguntas=[("opcoes", "P", "  A \n\nB\n   \nC")])
        self.assertEqual(r.perguntas.first().lista_opcoes(), ["A", "B", "C"])

    def test_perguntas_ordenadas(self):
        r = criar_roteiro()
        Pergunta.objects.create(roteiro=r, ordem=2, texto="segunda")
        Pergunta.objects.create(roteiro=r, ordem=1, texto="primeira")
        self.assertEqual([p.texto for p in r.perguntas.all()], ["primeira", "segunda"])

    def test_roteiros_ordenados_por_ciclo(self):
        criar_roteiro(ciclo=3)
        criar_roteiro(ciclo=1)
        self.assertEqual([r.ciclo for r in Roteiro.objects.all()], [1, 3])

    def test_padroes(self):
        r = Roteiro.objects.create(nome="x", ciclo=1)
        self.assertEqual((r.canal, r.tipo_negocio, r.ativo), ("ligacao", "todos", True))

    def test_roteiro_com_atendimento_nao_pode_ser_excluido(self):
        r = criar_roteiro()
        Atendimento.objects.create(empresa=criar_empresa(), roteiro=r)
        with self.assertRaises(ProtectedError):
            r.delete()

    def test_resposta_preserva_texto_se_pergunta_for_excluida(self):
        r = criar_roteiro(perguntas=[("texto", "Pergunta original")])
        p = r.perguntas.first()
        a = Atendimento.objects.create(empresa=criar_empresa(), roteiro=r)
        resp = Resposta.objects.create(atendimento=a, pergunta=p, pergunta_texto=p.texto, valor="v")
        p.delete()
        resp.refresh_from_db()
        self.assertIsNone(resp.pergunta)
        self.assertEqual(resp.pergunta_texto, "Pergunta original")


class CadastrosAuxiliaresTests(TestCase):
    def test_str_e_nome_unico(self):
        for cls in (EmpresaEstoque, Categoria, Marca, Loja):
            self.assertEqual(str(cls.objects.create(nome="Alfa")), "Alfa")
            with self.assertRaises(IntegrityError), transaction.atomic():
                cls.objects.create(nome="Alfa")

    def test_ordenados_por_nome(self):
        Marca.objects.create(nome="VW")
        Marca.objects.create(nome="Fiat")
        self.assertEqual([m.nome for m in Marca.objects.all()], ["Fiat", "VW"])

    def test_cadastro_em_uso_nao_pode_ser_excluido(self):
        for campo in ("empresa", "categoria", "marca", "loja"):
            v = criar_veiculo()
            with self.assertRaises(ProtectedError):
                getattr(v, campo).delete()


class VeiculoTests(TestCase):
    def test_possui_todos_os_campos_pedidos(self):
        campos = {f.name for f in Veiculo._meta.get_fields()}
        for c in ("empresa", "placa", "categoria", "marca", "modelo", "cor", "km", "tempo_patio", "loja", "codigo_fipe",
                  "valor_fipe", "valor_chamada", "desconto_tecnico", "valor_chamada_com_desconto"):
            self.assertIn(c, campos)

    def test_empresa_categoria_marca_e_loja_sao_chaves_estrangeiras(self):
        for c, cls in (("empresa", EmpresaEstoque), ("categoria", Categoria), ("marca", Marca), ("loja", Loja)):
            campo = Veiculo._meta.get_field(c)
            self.assertIsInstance(campo, dj_models.ForeignKey, c)
            self.assertIs(campo.related_model, cls)

    def test_str(self):
        self.assertEqual(str(criar_veiculo(marca="VW", modelo="Gol", placa="ABC1D23")), "VW Gol ABC1D23")
        v = Veiculo.objects.create(placa="SEM0001", modelo="Uno", valor_chamada=1000)
        self.assertEqual(str(v), "Uno SEM0001")

    def test_chamada_com_desconto_tecnico_e_chamada_menos_desconto(self):
        v = criar_veiculo(valor_chamada=Decimal("78000"), desconto_tecnico=Decimal("2500"))
        self.assertEqual(v.valor_chamada_com_desconto, Decimal("75500.00"))
        v.refresh_from_db()
        self.assertEqual(v.valor_chamada_com_desconto, Decimal("75500.00"))

    def test_chamada_com_desconto_e_recalculada_ao_salvar(self):
        v = criar_veiculo(valor_chamada=Decimal("50000"), desconto_tecnico=Decimal("1000"))
        v.desconto_tecnico = Decimal("3000")
        v.save()
        v.refresh_from_db()
        self.assertEqual(v.valor_chamada_com_desconto, Decimal("47000.00"))
        v.valor_chamada = Decimal("60000")
        v.save()
        v.refresh_from_db()
        self.assertEqual(v.valor_chamada_com_desconto, Decimal("57000.00"))

    def test_campo_calculado_nao_e_editavel(self):
        self.assertFalse(Veiculo._meta.get_field("valor_chamada_com_desconto").editable)

    def test_placa_normalizada_e_unica(self):
        v = criar_veiculo(placa=" abc1d23 ")
        self.assertEqual(v.placa, "ABC1D23")
        with self.assertRaises(IntegrityError), transaction.atomic():
            criar_veiculo(placa="ABC1D23")

    def test_cadastros_sao_opcionais_e_valores_padrao(self):
        v = Veiculo.objects.create(placa="X0001", modelo="Gol", valor_chamada=Decimal("1000"))
        self.assertEqual((v.marca, v.loja, v.categoria, v.empresa), (None, None, None, None))
        self.assertEqual((v.km, v.tempo_patio, v.valor_fipe, v.desconto_tecnico, v.ativo), (0, 0, 0, 0, True))

    def test_ordenacao_marca_modelo(self):
        criar_veiculo(marca="VW", modelo="Gol")
        criar_veiculo(marca="Fiat", modelo="Uno")
        criar_veiculo(marca="Fiat", modelo="Argo")
        self.assertEqual([v.modelo for v in Veiculo.objects.all()], ["Argo", "Uno", "Gol"])


class MetricaTests(TestCase):
    def test_vigente_sem_metrica(self):
        self.assertIsNone(Metrica.vigente())

    def test_vigente_ignora_futuras_e_usa_a_mais_recente(self):
        hoje = timezone.localdate()
        criar_metrica(data=hoje - timedelta(days=5))
        recente = criar_metrica(data=hoje - timedelta(days=1))
        criar_metrica(data=hoje + timedelta(days=1))
        self.assertEqual(Metrica.vigente(), recente)

    def test_vigente_inclui_hoje(self):
        m = criar_metrica()
        self.assertEqual(Metrica.vigente(), m)

    def test_uma_metrica_por_dia(self):
        criar_metrica()
        with self.assertRaises(IntegrityError), transaction.atomic():
            criar_metrica()

    def test_valores_padrao(self):
        m = Metrica.objects.create(data=timezone.localdate())
        self.assertEqual((m.limite_tp, m.desconto_tp_curto, m.desconto_tp_longo, m.escalonado_para_todos),
                         (30, Decimal("3"), Decimal("3"), False))

    def test_percentuais_entre_0_e_100(self):
        for valor in (-1, 101):
            with self.assertRaises(ValidationError):
                Metrica(data=timezone.localdate(), desconto_tp_curto=Decimal(valor)).full_clean()
        Metrica(data=timezone.localdate(), desconto_tp_curto=Decimal("100")).full_clean()

    def test_criar_para_sem_base_usa_o_padrao(self):
        u = criar_usuario("coord", staff=True)
        m = Metrica.criar_para(timezone.localdate(), u)
        self.assertEqual((m.limite_tp, m.desconto_tp_curto, m.definido_por), (30, Decimal("3"), u))
        self.assertEqual([(e.qtd_minima, e.acrescimo) for e in m.escalas.all()],
                         [(1, Decimal("0")), (2, Decimal("1")), (3, Decimal("2"))])
        self.assertEqual(m.faixas.count(), 0)

    def test_criar_para_copia_a_metrica_vigente(self):
        base = criar_metrica(data=timezone.localdate() - timedelta(days=2), limite_tp=45, curto="2", longo="4", todos=True,
                             escalas=((2, "1.5"),), faixas=((60, None, "1", False),))
        nova = Metrica.criar_para(timezone.localdate())
        self.assertEqual((nova.limite_tp, nova.desconto_tp_curto, nova.desconto_tp_longo, nova.escalonado_para_todos),
                         (45, Decimal("2"), Decimal("4"), True))
        self.assertEqual([(e.qtd_minima, e.acrescimo) for e in nova.escalas.all()], [(2, Decimal("1.50"))])
        f = nova.faixas.get()
        self.assertEqual((f.tp_min, f.tp_max, f.acrescimo, f.entra_no_escalonamento), (60, None, Decimal("1.00"), False))
        nova.escalas.all().delete()  # a cópia é independente da base
        self.assertEqual(base.escalas.count(), 1)

    def test_excluir_metrica_remove_escalas_e_faixas(self):
        m = criar_metrica(faixas=((10, 20, 1, True),))
        m.delete()
        self.assertEqual((EscalaQuantidade.objects.count(), FaixaTempoPatio.objects.count()), (0, 0))


class EscalaEFaixaTests(TestCase):
    def test_escala_unica_por_quantidade(self):
        m = criar_metrica(escalas=((2, 1),))
        with self.assertRaises(IntegrityError), transaction.atomic():
            EscalaQuantidade.objects.create(metrica=m, qtd_minima=2, acrescimo=Decimal("5"))

    def test_escalas_ordenadas_e_quantidade_minima_1(self):
        m = criar_metrica(escalas=((3, 2), (1, 0), (2, 1)))
        self.assertEqual([e.qtd_minima for e in m.escalas.all()], [1, 2, 3])
        with self.assertRaises(ValidationError):
            EscalaQuantidade(metrica=m, qtd_minima=0, acrescimo=Decimal("1")).full_clean()

    def test_faixa_nao_aceita_tp_final_menor_que_inicial(self):
        m = criar_metrica()
        with self.assertRaises(ValidationError):
            FaixaTempoPatio(metrica=m, tp_min=50, tp_max=40, acrescimo=Decimal("1")).full_clean()
        FaixaTempoPatio(metrica=m, tp_min=40, tp_max=40, acrescimo=Decimal("1")).full_clean()
        FaixaTempoPatio(metrica=m, tp_min=40, tp_max=None, acrescimo=Decimal("1")).full_clean()

    def test_faixas_ordenadas_por_tp_inicial(self):
        m = criar_metrica(faixas=((60, None, 1, True), (10, 20, 1, True)))
        self.assertEqual([f.tp_min for f in m.faixas.all()], [10, 60])
