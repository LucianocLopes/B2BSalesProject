"""Gera static/css/paletas.css a partir dos tokens de cada paleta.

Fonte única: PALETAS abaixo. Cada paleta define os tokens semânticos de página e formulário (fundos, textos,
bordas, botões, abas, destaques e feedbacks). A escala de cores do Tailwind (índigo) é mapeada para esses
tokens, para que as telas existentes passem a usar a paleta escolhida sem reescrever os templates.

As três paletas são claras; por isso a escala é invertida: o tom mais claro é o texto e o mais escuro é o fundo.
Para ajustar uma cor, altere o valor aqui e rode: python tools/gerar_paletas.py
"""
from pathlib import Path

# Índigo: escala oficial do Tailwind (padrão, sem alteração de aparência).
INDIGO = {50: "#eef2ff", 100: "#e0e7ff", 200: "#c7d2fe", 300: "#a5b4fc", 400: "#818cf8", 500: "#6366f1",
          600: "#4f46e5", 700: "#4338ca", 800: "#3730a3", 900: "#312e81", 950: "#1e1b4b"}

PALETAS = {
    "azul_marinho": {  # Opção 1 — Editorial clássico
        "bg-canvas": "#F7F4EC", "bg-surface": "#FCFBF7", "bg-field": "#FFFFFF", "bg-muted": "#ECE6D8",
        "text-primary": "#0F1E36", "text-secondary": "#3B4D6B", "text-muted": "#6E7B91",
        "border-default": "#CFC7B6", "border-focus": "#B88A2E",
        "btn-primary-bg": "#0F2342", "btn-primary-text": "#FCFBF7", "btn-primary-hover": "#1A3663",
        "btn-secondary-bg": "#E8E1D1", "tab-active-bg": "#0F2342",
        "accent": "#B88A2E", "accent-hover": "#9A7121",
        "status-error": "#B42318", "status-error-bg": "#FEF3F2",
        "status-success": "#166534", "status-success-bg": "#F0FDF4",
        "status-warning": "#9A6700", "status-warning-bg": "#FFFBEB",
    },
    "menta": {  # Opção 2 — Moderno e fresco
        "bg-canvas": "#EFF7F4", "bg-surface": "#F9FCFB", "bg-field": "#FFFFFF", "bg-muted": "#DFEFE9",
        "text-primary": "#0B172A", "text-secondary": "#243B5A", "text-muted": "#5E738E",
        "border-default": "#BDD6CE", "border-focus": "#E06D53",
        "btn-primary-bg": "#E06D53", "btn-primary-text": "#FFFFFF", "btn-primary-hover": "#C8563D",
        "btn-secondary-bg": "#E4F1EC", "tab-active-bg": "#0B172A",
        "accent": "#E06D53", "accent-hover": "#C8563D",
        "status-error": "#B91C1C", "status-error-bg": "#FEF2F2",
        "status-success": "#0F766E", "status-success-bg": "#F0FDFA",
        "status-warning": "#B45309", "status-warning-bg": "#FFFBEB",
    },
    "creme": {  # Opção 3 — Orgânico e acolhedor
        "bg-canvas": "#FAF4EA", "bg-surface": "#FDFBF7", "bg-field": "#FFFFFF", "bg-muted": "#EFE6D5",
        "text-primary": "#1E2918", "text-secondary": "#394A2E", "text-muted": "#6E7866",
        "border-default": "#D5C9B4", "border-focus": "#C85A32",
        "btn-primary-bg": "#C85A32", "btn-primary-text": "#FFFFFF", "btn-primary-hover": "#A94724",
        "btn-secondary-bg": "#EAE0CE", "tab-active-bg": "#2F3E24",
        "accent": "#C85A32", "accent-hover": "#A94724",
        "status-error": "#A61B1B", "status-error-bg": "#FEF2F2",
        "status-success": "#2D6A3E", "status-success-bg": "#F2FBF5",
        "status-warning": "#B45309", "status-warning-bg": "#FFFBEB",
    },
}

# Escala do Tailwind (índigo) -> tokens semânticos (sentido invertido: paletas claras).
MAPA_ESCALA = {950: "bg-canvas", 900: "bg-surface", 800: "bg-muted", 700: "border-default",
               600: "btn-primary-bg", 500: "btn-primary-hover", 400: "text-muted",
               300: "text-secondary", 200: "text-secondary", 100: "text-primary", 50: "text-primary"}


def _tokens_css(tokens):
    return [f"  --{nome}: {cor};" for nome, cor in tokens.items()]


def _bloco_escala(seletor, escala):
    """Escala --pal-N (usada por app.css) e --color-indigo-N (usada pelo Tailwind)."""
    linhas = [f"{seletor} {{"]
    linhas += [f"  --pal-{tom}: {cor};" for tom, cor in sorted(escala.items())]
    linhas += [f"  --color-indigo-{tom}: var(--pal-{tom});" for tom in sorted(escala)]
    linhas.append("}")
    return linhas


def gerar():
    linhas = ["/* Gerado por tools/gerar_paletas.py. Não edite à mão. */"]
    linhas += _bloco_escala(":root", INDIGO)
    linhas += [":root {", "  --border-focus: #818cf8;", "}"]
    linhas += _bloco_escala('html[data-paleta="indigo"]', INDIGO)
    for codigo, tokens in PALETAS.items():
        seletor = f'html[data-paleta="{codigo}"]'
        escala = {tom: tokens[nome] for tom, nome in MAPA_ESCALA.items()}
        linhas += _bloco_escala(seletor, escala)
        linhas += [f"{seletor} {{"] + _tokens_css(tokens) + ["}"]
        linhas += [
            f"{seletor} body {{ background-color: var(--bg-canvas); color: var(--text-primary); }}",
            f"{seletor} .text-white {{ color: var(--text-primary); }}",
            (f"{seletor} .text-white.bg-indigo-600, {seletor} .text-white.bg-indigo-500, "
             f"{seletor} .text-white.bg-indigo-700 {{ color: var(--btn-primary-text); }}"),
        ]
    # índigo padrão: botões e textos brancos continuam como antes (sem sobrescrita)
    return "\n".join(linhas) + "\n"


if __name__ == "__main__":
    destino = Path(__file__).resolve().parent.parent / "static" / "css" / "paletas.css"
    destino.write_text(gerar(), encoding="utf-8")
    print(f"gerado: {destino}")
