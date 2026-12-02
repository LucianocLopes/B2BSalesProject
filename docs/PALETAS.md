# Paletas de cores

O usuário escolhe a paleta em **Minha conta → Meus dados**. A troca aparece na hora e é salva no perfil,
valendo em todas as telas.

## Paletas
| Código | Nome | Principal (60%) | Secundária (30%) | Destaque (10%) |
|---|---|---|---|---|
| `indigo` (padrão) | Índigo | `#4f46e5` (escala do Tailwind) | — | — |
| `azul_marinho` | Azul marinho, marfim e ouro antigo | `#0B1F3A` | `#F5F0E1` | `#C9A227` |
| `menta` | Menta pálida, azul meia-noite e coral salmão | `#CFF2E3` | `#191970` | `#FA8072` |
| `creme` | Creme quente, oliva profundo e laranja tijolo | `#F6E2BF` | `#556B2F` | `#B5532F` |

Os valores de cada paleta são **aproximações** das cores descritas (os nomes foram informados sem hexadecimal).
Para ajustar, altere `PALETAS` em `tools/gerar_paletas.py` e rode `python tools/gerar_paletas.py`.

## Como funciona
- A cor principal vira o fundo; a secundária, o texto e as superfícies de contraste; o destaque, os botões e os itens ativos.
- Os tons de 50 a 950 são interpolados pelo gerador e gravados em `static/css/paletas.css`.
- Cada paleta redefine as variáveis `--color-indigo-*` do Tailwind dentro de `html[data-paleta=...]`. Assim
  todas as classes de índigo mudam sem alterar os templates.
- O atributo `data-paleta` do `<html>` vem do perfil do usuário (`PerfilUsuario.paleta`).

## Não mudam com a paleta
Cores de estado (verde, vermelho e âmbar) mantêm o significado: aprovado, erro e atenção. A paleta muda a
identidade visual, não o sinal de status.

## Testes
`accounts/tests/test_paletas.py` cobre a escolha, a aplicação em todas as telas, a presença da escala completa
no CSS e a igualdade entre o CSS gerado e o gerador.
