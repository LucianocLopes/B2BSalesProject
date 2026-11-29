"""Nota técnica do veículo e limites de negociação. Funções puras (sem banco)."""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal("0")
PESO_ESTADO = {"bom": Decimal("1"), "regular": Decimal("0.5"), "ruim": Decimal("0")}
DOIS = Decimal("0.1")


@dataclass(frozen=True)
class AvaliacaoPonto:
    estado: str          # bom | regular | ruim
    gasto_previsto: Decimal
    peso: Decimal = Decimal("1")  # itens mais críticos (motor, freio...) pesam mais


def calcular_nota(avaliacoes, valor_referencia):
    """Nota de 0 a 10. Dois componentes, cada um valendo 5 pontos:
    - aspecto: média ponderada do estado (bom = 1, regular = 0,5, ruim = 0);
    - gastos: quanto menor o gasto previsto em relação ao valor de referência, maior a nota.
    Retorna (nota, gasto_total, justificativa)."""
    avaliacoes = list(avaliacoes)
    if not avaliacoes:
        return Decimal("0.0"), ZERO, "Sem avaliação técnica registrada."
    peso_total = sum((a.peso for a in avaliacoes), ZERO) or Decimal("1")
    aspecto = sum((PESO_ESTADO[a.estado] * a.peso for a in avaliacoes), ZERO) / peso_total
    gasto = sum((a.gasto_previsto for a in avaliacoes), ZERO)
    if valor_referencia and valor_referencia > 0:
        proporcao = min(gasto / valor_referencia, Decimal("1"))
    else:
        proporcao = Decimal("1") if gasto > 0 else ZERO
    nota_aspecto = aspecto * 5
    nota_gastos = (1 - proporcao) * 5
    nota = (nota_aspecto + nota_gastos).quantize(DOIS, rounding=ROUND_HALF_UP)
    ruins = sum(1 for a in avaliacoes if a.estado == "ruim")
    texto = (f"Aspecto: {aspecto * 100:.0f}% do ideal ({ruins} item(ns) ruim(ns)). "
             f"Gastos previstos: R$ {gasto:.2f}, equivalentes a {proporcao * 100:.1f}% do valor de referência.")
    return nota, gasto, texto


@dataclass(frozen=True)
class LimiteNegociacao:
    maximo: Decimal          # desconto máximo permitido pela métrica para este modelo (%)
    minimo: Decimal = ZERO   # desconto mínimo (sem desconto)

    def validar(self, percentual):
        p = Decimal(percentual)
        if p < self.minimo or p > self.maximo:
            raise ValueError(f"O desconto deve ficar entre {self.minimo:.2f}% e {self.maximo:.2f}%.")
        return p


def preco_com_desconto(valor_tabela, percentual):
    """Preço final = valor com DT × (1 − percentual/100), arredondado a centavos."""
    return (Decimal(valor_tabela) * (1 - Decimal(percentual) / 100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
