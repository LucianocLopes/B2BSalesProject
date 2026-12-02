"""Números do dashboard. Cada indicador vem de um app; quando o app não está liberado, o número não é calculado."""
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from .models import MetaMensal
from .services import apps_do_usuario


def _progresso(realizado, objetivo):
    if not objetivo:
        return 0
    return min(100, round(realizado * 100 / objetivo))


def calcular(usuario, hoje=None):
    hoje = hoje or timezone.localdate()
    liberados = apps_do_usuario(usuario)
    indicadores = {"hoje": hoje}

    from .models import ObjetivoDiario
    objetivo = ObjetivoDiario.objects.filter(data=hoje).first()
    indicadores["objetivo_dia"] = objetivo

    if "crm" in liberados:
        from crm.models import Agendamento, Cliente
        agenda_hoje = Agendamento.objects.filter(data_hora__date=hoje)
        ligacoes = agenda_hoje.filter(tipo="ligacao")
        visitas = agenda_hoje.filter(tipo="visita")
        indicadores["clientes"] = Cliente.objects.filter(ativo=True).count()
        indicadores["ligacoes_previstas"] = ligacoes.count()
        indicadores["ligacoes_realizadas"] = ligacoes.filter(status="realizado").count()
        indicadores["ligacoes_progresso"] = _progresso(indicadores["ligacoes_realizadas"], objetivo.ligacoes if objetivo else 0)
        indicadores["ligacoes_objetivo"] = objetivo.ligacoes if objetivo else 0
        indicadores["visitas_previstas"] = visitas.count()
        indicadores["visitas_realizadas"] = visitas.filter(status="realizado").count()
        indicadores["visitas_progresso"] = _progresso(indicadores["visitas_realizadas"], objetivo.visitas if objetivo else 0)
        indicadores["visitas_objetivo"] = objetivo.visitas if objetivo else 0
        indicadores["agenda_previstos"] = agenda_hoje.filter(status="previsto").count()
        indicadores["agenda_confirmados"] = agenda_hoje.filter(status="confirmado").count()
        indicadores["agenda_realizados"] = agenda_hoje.filter(status="realizado").count()

    if "stok" in liberados:
        from stok.models import Metrica, Veiculo
        indicadores["veiculos_estoque"] = Veiculo.objects.filter(ativo=True).count()
        indicadores["veiculos_entrantes"] = Veiculo.objects.filter(ativo=True, criado_em__date=hoje).count()
        metrica = Metrica.vigente()
        indicadores["metrica"] = metrica
        from stok.models import Proposta
        vendas = Proposta.objects.filter(status="aceita", criada_em__year=hoje.year, criada_em__month=hoje.month)
        meta = MetaMensal.objects.filter(ano=hoje.year, mes=hoje.month).first()
        indicadores["meta"] = meta
        indicadores["vendas_realizadas"] = vendas.count()
        indicadores["vendas_objetivo"] = meta.vendas_objetivo if meta else 0
        indicadores["vendas_progresso"] = _progresso(indicadores["vendas_realizadas"], indicadores["vendas_objetivo"])
        faturamento = vendas.aggregate(total=Sum("faturamento_realizado"))["total"] or Decimal("0")
        indicadores["faturamento_realizado"] = faturamento
        indicadores["faturamento_objetivo"] = meta.faturamento_objetivo if meta else Decimal("0")
        indicadores["faturamento_progresso"] = _progresso(faturamento, indicadores["faturamento_objetivo"])
    return indicadores
