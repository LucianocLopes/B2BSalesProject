"""Formação de lote e criação de propostas.

Regras (ver precificacao.py e avaliacao.py):
- o máximo de desconto de cada veículo depende da métrica vigente e do tamanho do lote;
- o desconto informado nunca pode passar desse máximo nem ser negativo;
- o preço final é calculado sobre o valor de chamada com desconto técnico.
"""
from decimal import Decimal, InvalidOperation

from django.db import transaction

from .avaliacao import preco_com_desconto
from .models import ItemProposta, Metrica, Proposta
from .precificacao import Regras, precificar_lote

ZERO = Decimal("0")


def parse_percentual(bruto):
    """Converte o desconto digitado ('3,5' ou '3.5') em Decimal. Vazio vale 0. Levanta ValueError se inválido."""
    if bruto is None or str(bruto).strip() == "":
        return ZERO
    try:
        valor = Decimal(str(bruto).replace(",", ".").strip())
    except InvalidOperation:
        raise ValueError(f"Desconto inválido: “{bruto}”.")
    if not valor.is_finite() or valor < 0 or valor > 100:
        raise ValueError(f"Desconto fora da faixa de 0% a 100%: “{bruto}”.")
    return valor


def montar_lote(veiculos, metrica=None):
    """Retorna (metrica, regras, itens). O tamanho do lote é o número de veículos recebidos."""
    metrica = metrica if metrica is not None else Metrica.vigente()
    regras = Regras.de(metrica)
    itens = precificar_lote(list(veiculos), regras)
    return metrica, regras, itens


def aplicar_descontos(itens, pedidos):
    """Aplica os descontos pedidos a cada item do lote.

    `pedidos` é um dicionário {pk_do_veiculo: texto_digitado}. Veículo sem pedido fica com 0%.
    Retorna (linhas, erros). Cada linha tem: item, maximo, aplicado, preco_final, erro.
    """
    linhas, erros = [], []
    for it in itens:
        maximo = it.desconto.total
        erro = ""
        try:
            aplicado = parse_percentual(pedidos.get(str(it.veiculo.pk), ""))
        except ValueError as ex:
            aplicado, erro = ZERO, str(ex)
        if not erro and aplicado > maximo:
            erro = f"{it.veiculo.placa}: desconto de {aplicado:.2f}% acima do máximo permitido ({maximo:.2f}%)."
        if erro:
            erros.append(erro)
        preco = preco_com_desconto(it.preco_tabela, aplicado if not erro else ZERO)
        linhas.append({"item": it, "maximo": maximo, "aplicado": aplicado, "preco_final": preco, "erro": erro,
                       "pedido": pedidos.get(str(it.veiculo.pk), "")})
    return linhas, erros


def totais(linhas):
    tabela = sum((l["item"].preco_tabela for l in linhas), ZERO)
    final = sum((l["preco_final"] for l in linhas), ZERO)
    return {"tabela": tabela, "final": final, "economia": tabela - final}


def criar_proposta(veiculos, pedidos, usuario=None, metrica=None, cliente=None, cliente_nome="", **dados):
    """Cria a proposta com os veículos do lote e os descontos pedidos. Tudo ou nada.

    Levanta ValueError com a lista de problemas se algum desconto estiver fora do permitido.
    O cliente é opcional: pode ser None, um nome livre ou um cliente cadastrado.
    """
    metrica, _regras, itens = montar_lote(veiculos, metrica)
    linhas, erros = aplicar_descontos(itens, pedidos)
    if erros:
        raise ValueError(" ".join(erros))
    with transaction.atomic():
        proposta = Proposta.objects.create(
            metrica=metrica, cliente=cliente, cliente_nome=(cliente_nome or "").strip(),
            criada_por=usuario, **dados)
        for l in linhas:
            it, v = l["item"], l["item"].veiculo
            ItemProposta.objects.create(
                proposta=proposta, veiculo=v, placa=v.placa, descricao=str(v), tempo_patio=v.tempo_patio,
                valor_chamada=v.valor_chamada, desconto_tecnico=v.desconto_tecnico,
                valor_tabela=it.preco_tabela, desconto_maximo=l["maximo"], desconto_aplicado=l["aplicado"],
                preco_final=l["preco_final"])
    return proposta
