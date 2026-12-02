"""Regras de desconto (métrica) e formação de lote. Funções puras: não acessam o banco depois de Regras.de()."""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal("0")
CENTAVOS = Decimal("0.01")


def _pct(v):
    return f"{Decimal(v):.2f}".replace(".", ",") + "%"


@dataclass(frozen=True)
class Regras:
    limite_tp: int = 30
    desc_curto: Decimal = ZERO
    desc_longo: Decimal = ZERO
    escalonado_para_todos: bool = False
    escalas: tuple = ()  # ((qtd_minima, acrescimo), ...)
    faixas: tuple = ()   # ((tp_min, tp_max ou None, acrescimo, entra_no_escalonamento), ...)

    @classmethod
    def de(cls, metrica):
        if metrica is None:
            return cls()
        return cls(limite_tp=metrica.limite_tp, desc_curto=metrica.desconto_tp_curto, desc_longo=metrica.desconto_tp_longo,
                   escalonado_para_todos=metrica.escalonado_para_todos,
                   escalas=tuple((e.qtd_minima, e.acrescimo) for e in metrica.escalas.all()),
                   faixas=tuple((f.tp_min, f.tp_max, f.acrescimo, f.entra_no_escalonamento) for f in metrica.faixas.all()))

    def resumo(self):
        partes = [f"TP até {self.limite_tp} dias: desconto máx. {_pct(self.desc_curto)}",
                  f"TP acima de {self.limite_tp} dias: {_pct(self.desc_longo)}"]
        escala = "; ".join(f"{q}+ un.: +{_pct(a)}" for q, a in sorted(self.escalas) if a)
        if escala:
            alcance = "para todos os veículos" if self.escalonado_para_todos else f"somente TP acima de {self.limite_tp} dias"
            partes.append(f"Escalonamento por quantidade ({escala}) {alcance}")
        for tp_min, tp_max, acr, entra in self.faixas:
            faixa = f"TP {tp_min}–{tp_max}" if tp_max is not None else f"TP a partir de {tp_min}"
            partes.append(f"{faixa} dias: +{_pct(acr)} ({'entra no' if entra else 'fora do'} escalonamento)")
        return " | ".join(partes)


@dataclass(frozen=True)
class Desconto:
    base: Decimal
    faixa: Decimal
    escala: Decimal
    escalonavel: bool

    @property
    def total(self):
        return self.base + self.faixa + self.escala


@dataclass(frozen=True)
class ItemLote:
    veiculo: object
    desconto: Desconto
    preco_tabela: Decimal  # valor chamada com desconto técnico
    preco_final: Decimal   # preço mínimo, com o desconto máximo da métrica


def calcular_desconto(tempo_patio, qtd, regras):
    """Desconto máximo (%) de um veículo dentro de um lote de `qtd` veículos."""
    curto = tempo_patio <= regras.limite_tp
    base = regras.desc_curto if curto else regras.desc_longo
    escalonavel = (not curto) or regras.escalonado_para_todos
    faixa, incluir, excluir = ZERO, False, False
    for tp_min, tp_max, acrescimo, entra in regras.faixas:
        if tp_min <= tempo_patio and (tp_max is None or tempo_patio <= tp_max):
            faixa += acrescimo
            incluir, excluir = incluir or entra, excluir or not entra
    if incluir:
        escalonavel = True
    if excluir:  # se houver conflito, a exclusão prevalece
        escalonavel = False
    escala = ZERO
    if escalonavel:
        for qtd_minima, acrescimo in sorted(regras.escalas):
            if qtd >= qtd_minima:
                escala = acrescimo
    return Desconto(base, faixa, escala, escalonavel)


def precificar_lote(veiculos, regras):
    veiculos = list(veiculos)
    itens = []
    for v in veiculos:
        d = calcular_desconto(v.tempo_patio, len(veiculos), regras)
        tabela = v.valor_chamada_com_desconto
        final = (tabela * (1 - d.total / 100)).quantize(CENTAVOS, rounding=ROUND_HALF_UP)
        itens.append(ItemLote(v, d, tabela, final))
    return itens


def preco_unitario(veiculo, regras):
    return precificar_lote([veiculo], regras)[0]


def resumo_lote(itens):
    tabela = sum((i.preco_tabela for i in itens), ZERO)
    final = sum((i.preco_final for i in itens), ZERO)
    return {"total_tabela": tabela, "total_final": final, "economia": tabela - final}
