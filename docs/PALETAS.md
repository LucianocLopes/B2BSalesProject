# Paletas de cores

O usuário escolhe a paleta em **Minha conta → Meus dados**. A troca aparece na hora e é salva no perfil.

| Código | Nome | Ideia |
|---|---|---|
| `indigo` (padrão) | Índigo | Aparência atual do sistema (tema escuro) |
| `azul_marinho` | Editorial clássico (marinho, marfim e ouro antigo) | Autoridade e sofisticação |
| `menta` | Moderno e fresco (menta, azul meia-noite e coral salmão) | Leveza e energia |
| `creme` | Orgânico e acolhedor (creme, oliva e laranja tijolo) | Acolhimento |

As proporções 60 / 30 / 10 orientam o uso: 60% fundo (canvas, superfícies e campos), 30% estrutura (cabeçalhos,
abas inativas, rótulos e bordas) e 10% destaque (botão principal, aba ativa, foco e indicadores).

## Tokens (fonte única: `tools/gerar_paletas.py`)
Cada paleta define os tokens de página e formulário: fundos (`--bg-canvas`, `--bg-surface`, `--bg-field`,
`--bg-muted`), textos (`--text-primary`, `--text-secondary`, `--text-muted`), bordas (`--border-default`,
`--border-focus`), botões (`--btn-primary-bg`, `--btn-primary-text`, `--btn-primary-hover`, `--btn-secondary-bg`),
abas (`--tab-active-bg`), destaque (`--accent`, `--accent-hover`) e feedbacks (`--status-error`,
`--status-success`, `--status-warning`, com os respectivos `-bg`).

## Como os tokens chegam às telas
- A escala de cores do Tailwind (índigo) é mapeada para os tokens: fundo da página, superfícies, campos, textos,
  bordas e botões. Assim, as telas existentes trocam de cor sem reescrever os templates.
- As paletas são claras, então a escala é invertida: o tom mais claro vira o texto principal.
- Textos brancos sobre botões coloridos continuam brancos (`--btn-primary-text`); os demais textos brancos
  passam a usar a cor de texto principal da paleta.
- O atributo `data-paleta` do `<html>` vem do perfil do usuário (`PerfilUsuario.paleta`).

## Ajustar uma cor
Altere o valor em `PALETAS` no gerador e rode `python tools/gerar_paletas.py`. O arquivo
`static/css/paletas.css` é regenerado; não edite esse arquivo à mão.

## Não mudam com a paleta
Cores de estado mantêm o significado: verde (sucesso), vermelho (erro) e âmbar (atenção). Ícones e
badges com cores fixas do Tailwind (ex.: verde, vermelho) também não são alterados pela paleta.

## Testes
`accounts/tests/test_paletas.py` cobre a escolha, a aplicação em todas as telas, os tokens de cada paleta, a
escala e a igualdade entre o CSS gerado e o gerador.
