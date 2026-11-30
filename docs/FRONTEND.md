# Front-end: arquivos estáticos

Todo CSS e JavaScript fica em `static/` (nenhum código embutido nos templates).

| Arquivo | Função |
|---|---|
| `static/js/tema.js` | Aplica o tema claro/escuro antes da pintura (carregado no `<head>`). |
| `static/js/app.js` | Núcleo: overlay de processamento, requisições AJAX, modal, avisos, menu lateral e delegação de eventos. |
| `static/js/componentes/abas.js` | Abas (modal da métrica). Ativado por `data-componente="abas"`. |
| `static/js/componentes/calculadora.js` | Calculadora de desconto. Ativado por `data-componente="calculadora"`. |
| `static/js/componentes/selecao-lote.js` | Seleção de veículos entre páginas e filtros (sessionStorage); envia todos os selecionados ao montar lote ou proposta. |
| `static/css/app.css` | Estilos comuns (abas, campos da métrica, avisos, overlay). |

## Como funciona

- **Overlay de processamento:** `App.requisicao(url, opcoes)` mostra o overlay (fundo escurecido, ícone girando) e bloqueia cliques até a resposta chegar. Envios de formulário comuns também mostram o overlay até a nova página carregar.
- **Sem handlers inline:** a ação é declarada com atributos `data-*`:
  - `data-open-modal`: abre o link no modal.
  - `data-fechar-modal`: fecha o modal (ou volta, se não houver modal).
  - `data-add-formset="esc|fx"`: adiciona linha em um formset.
  - `data-submit-on-change`: envia o formulário ao mudar um campo.
  - `data-remover`: remove um aviso.
- **Componentes em fragmentos:** `App.inicializar(raiz)` ativa os componentes de qualquer trecho carregado no modal.
- **Tema:** o servidor define `data-tema` em `<html>`, e `tema.js` aplica a classe `dark` antes da pintura.

## Pendências

- O comportamento do JavaScript ainda precisa ser testado em navegador (Chrome/Firefox e Safari no iPhone). Os testes automatizados verificam a presença dos arquivos e dos atributos, não a execução no navegador.
- O Tailwind é carregado pela CDN; em produção, o ideal é compilar um CSS próprio.
