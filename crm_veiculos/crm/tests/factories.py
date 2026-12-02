import itertools
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone

from crm.models import (Categoria, Empresa, EmpresaEstoque, EscalaQuantidade, FaixaTempoPatio, Interacao, Loja, Marca,
                        Metrica, Pergunta, Roteiro, Veiculo)

_placas = itertools.count(1)


def criar_usuario(username="vendedor", staff=False):
    return get_user_model().objects.create_user(username, password="senha-teste", is_staff=staff)


def criar_empresa(**kw):
    dados = {"razao_social": "Empresa Teste Ltda", "nome_fantasia": "Teste"}
    dados.update(kw)
    return Empresa.objects.create(**dados)


def envelhecer_empresa(empresa, dias):
    Empresa.objects.filter(pk=empresa.pk).update(criado_em=timezone.now() - timedelta(days=dias))
    empresa.refresh_from_db()
    return empresa


def criar_interacao(empresa, dias=0, **kw):
    dados = {"resumo": "Conversa", "tipo": "ligacao"}
    dados.update(kw)
    i = Interacao.objects.create(empresa=empresa, **dados)
    Interacao.objects.filter(pk=i.pk).update(data=timezone.now() - timedelta(days=dias))
    i.refresh_from_db()
    return i


def criar_veiculo(**kw):
    """marca/categoria/loja/empresa aceitam o nome (texto) e criam o cadastro se preciso."""
    dados = dict(placa=f"TST{next(_placas):04d}", marca="Fiat", modelo="Strada", categoria="Utilitário", loja="Loja Centro",
                 empresa="Empresa A", cor="Branca", km=1000, tempo_patio=10, codigo_fipe="001",
                 valor_fipe=Decimal("55000"), valor_chamada=Decimal("50000"), desconto_tecnico=Decimal("0"))
    dados.update(kw)
    for campo, cls in (("marca", Marca), ("categoria", Categoria), ("loja", Loja), ("empresa", EmpresaEstoque)):
        if isinstance(dados.get(campo), str):
            dados[campo] = cls.objects.get_or_create(nome=dados[campo])[0]
    return Veiculo.objects.create(**dados)


def criar_metrica(data=None, limite_tp=30, curto="3", longo="3", todos=False, escalas=((1, 0), (2, 1), (3, 2)),
                  faixas=(), **kw):
    """faixas: (tp_min, tp_max, acrescimo, entra_no_escalonamento)"""
    m = Metrica.objects.create(data=data or timezone.localdate(), limite_tp=limite_tp, desconto_tp_curto=Decimal(curto),
                               desconto_tp_longo=Decimal(longo), escalonado_para_todos=todos, **kw)
    for q, a in escalas:
        EscalaQuantidade.objects.create(metrica=m, qtd_minima=q, acrescimo=Decimal(str(a)))
    for tp_min, tp_max, acr, entra in faixas:
        FaixaTempoPatio.objects.create(metrica=m, tp_min=tp_min, tp_max=tp_max, acrescimo=Decimal(str(acr)),
                                       entra_no_escalonamento=entra)
    return m


def dados_metrica(m, **ajustes):
    """Dados de POST da tela de métrica reproduzindo o estado atual de `m` (com ajustes)."""
    d = {"limite_tp": m.limite_tp, "desconto_tp_curto": m.desconto_tp_curto, "desconto_tp_longo": m.desconto_tp_longo,
         "observacao": ""}
    if m.escalonado_para_todos:
        d["escalonado_para_todos"] = "on"
    for prefixo, itens, campos in (("esc", list(m.escalas.all()), ("qtd_minima", "acrescimo")),
                                   ("fx", list(m.faixas.all()),
                                    ("descricao", "tp_min", "tp_max", "acrescimo"))):
        d.update({f"{prefixo}-TOTAL_FORMS": len(itens), f"{prefixo}-INITIAL_FORMS": len(itens),
                  f"{prefixo}-MIN_NUM_FORMS": 0, f"{prefixo}-MAX_NUM_FORMS": 1000})
        for i, obj in enumerate(itens):
            d[f"{prefixo}-{i}-id"] = obj.pk
            for c in campos:
                valor = getattr(obj, c)
                d[f"{prefixo}-{i}-{c}"] = "" if valor is None else valor
            if prefixo == "fx" and obj.entra_no_escalonamento:
                d[f"fx-{i}-entra_no_escalonamento"] = "on"
    d.update(ajustes)
    return d


def criar_roteiro(ciclo=1, canal="ligacao", tipo="todos", nome=None, perguntas=(), ativo=True):
    """perguntas: (tipo, texto, opcoes='', obrigatoria=False)"""
    r = Roteiro.objects.create(nome=nome or f"Roteiro c{ciclo} {tipo} {canal}", ciclo=ciclo, canal=canal,
                               tipo_negocio=tipo, ativo=ativo, objetivo="Objetivo", abertura="Abertura",
                               encerramento="Encerramento")
    for n, p in enumerate(perguntas, 1):
        t, texto, ops, obrig = (tuple(p) + ("", False))[:4]
        Pergunta.objects.create(roteiro=r, ordem=n, tipo=t, texto=texto, opcoes=ops, obrigatoria=obrig)
    return r
