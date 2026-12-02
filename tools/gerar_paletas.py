"""Gera static/css/paletas.css a partir das paletas do sistema.

Cada paleta define três cores: principal (60%, fundo), secundária (30%, texto e contraste) e destaque (10%,
botões e itens ativos). Os tons 50 a 950 da escala do Tailwind são interpolados entre elas. Para trocar uma
cor, altere PALETAS abaixo e rode: python tools/gerar_paletas.py
"""
from pathlib import Path

# Índigo: escala oficial do Tailwind (padrão, sem alteração de aparência).
INDIGO = {50: "#eef2ff", 100: "#e0e7ff", 200: "#c7d2fe", 300: "#a5b4fc", 400: "#818cf8", 500: "#6366f1",
          600: "#4f46e5", 700: "#4338ca", 800: "#3730a3", 900: "#312e81", 950: "#1e1b4b"}

# Valores aproximados das cores descritas pelo usuário. Ajuste os hexadecimais aqui se necessário.
PALETAS = {
    "azul_marinho": {"nome": "Azul marinho, marfim e ouro antigo",
                     "principal": "#0B1F3A", "secundaria": "#F5F0E1", "destaque": "#C9A227"},
    "menta": {"nome": "Menta pálida, azul meia-noite e coral salmão",
              "principal": "#CFF2E3", "secundaria": "#191970", "destaque": "#FA8072"},
    "creme": {"nome": "Creme quente, oliva profundo e laranja tijolo",
              "principal": "#F6E2BF", "secundaria": "#556B2F", "destaque": "#B5532F"},
}

PESOS = {950: ("principal", 0.0), 900: ("principal", 0.08), 800: ("principal", 0.15), 700: ("principal", 0.25),
         400: ("principal", 0.45), 300: ("principal", 0.60), 200: ("principal", 0.75), 100: ("principal", 0.90),
         50: ("principal", 1.0)}


def _rgb(hexa):
    h = hexa.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hex(rgb):
    return "#" + "".join(f"{round(c):02x}" for c in rgb)


def _mix(a, b, t):
    ra, rb = _rgb(a), _rgb(b)
    return _hex(tuple(ra[i] + (rb[i] - ra[i]) * t for i in range(3)))


def escala(paleta):
    p, s, d = paleta["principal"], paleta["secundaria"], paleta["destaque"]
    tons = {600: d, 500: _mix(d, s, 0.2)}
    for tom, (_, t) in PESOS.items():
        tons[tom] = _mix(p, s, t)
    tons[950] = p
    tons[50] = s
    return tons


def _bloco(seletor, tons):
    """Define a escala com a variável própria (--pal-*) e a variável que o Tailwind usa (--color-indigo-*).
    O seletor html[data-paleta] tem mais especificidade que :root, então vale mesmo com o Tailwind carregado depois."""
    linhas = [f"{seletor} {{"]
    linhas += [f"  --pal-{tom}: {cor};" for tom, cor in sorted(tons.items())]
    linhas += [f"  --color-indigo-{tom}: var(--pal-{tom});" for tom in sorted(tons)]
    linhas.append("}")
    return linhas


def gerar():
    linhas = ["/* Gerado por tools/gerar_paletas.py. Não edite à mão. */"]
    linhas += _bloco(":root", INDIGO)
    for codigo, paleta in [("indigo", None)] + list(PALETAS.items()):
        tons = INDIGO if paleta is None else escala(paleta)
        linhas += _bloco(f'html[data-paleta="{codigo}"]', tons)
    return "\n".join(linhas) + "\n"


if __name__ == "__main__":
    destino = Path(__file__).resolve().parent.parent / "static" / "css" / "paletas.css"
    destino.write_text(gerar(), encoding="utf-8")
    print(f"gerado: {destino}")
