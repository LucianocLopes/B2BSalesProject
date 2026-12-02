# Arquitetura proposta (refatoração em módulos)

Este documento descreve a divisão do projeto em apps Django. Ele é a referência para a refatoração
na branch `refactor/modulos`. Nenhum código foi movido ainda: primeiro a divisão é aprovada.

## Apps

| App | Responsabilidade | Modelos principais |
|---|---|---|
| `crm` | Relacionamento com clientes: empresas, decisores, interações, roteiros, análises da IA, cadência de 30 dias e potenciais clientes | Empresa, Decisor, Interacao, Visita, FotoVisita (visita), Roteiro, Pergunta, Atendimento, Resposta, AnaliseIA |
| `estoque` | Veículos e tudo que se sabe sobre eles: dados, fotos e vídeos, avaliação técnica, laudo, nota da IA e importação | Veiculo, EmpresaEstoque, Categoria, Marca, Loja, StatusLaudo, MidiaVeiculo, ItemAvaliacao, AvaliacaoItem, NotaTecnica |
| `precificacao` | Métricas diárias, regras de desconto, formação de lote, cálculo de preço final e margem, negociação e propostas | Metrica, EscalaQuantidade, FaixaTempoPatio, Proposta, ItemProposta, HistoricoNegociacao |
| `configuracoes` | Preferências do usuário (visualização, colunas, tema), descontos adicionais padrão e demais parâmetros do sistema | PreferenciaUsuario, ParametroSistema (a definir) |

## Dependências entre apps (sentido permitido)

    configuracoes  ←  precificacao  ←  crm
          ↑               ↑            ↑
          └────────── estoque ─────────┘

- `estoque` não importa `crm` nem `precificacao` (é a base de dados dos veículos).
- `precificacao` depende de `estoque` (preço e margem dos veículos) e de `crm` (proposta para o cliente).
- `crm` depende de `estoque` e `precificacao` apenas para mostrar propostas e veículos de interesse.
- `configuracoes` não depende de ninguém; os demais leem dela os parâmetros padrão.

Regras de código: regra de negócio fica em `services.py` / funções puras (`regras.py`), não nas views.
Views e formulários só orquestram.

## Pontos em aberto (decisões necessárias)

1. **Propostas:** ficam em `precificacao` (são o resultado da precificação) ou em `crm` (são um
   acompanhamento do cliente)? Proposta de cadastro aqui: `precificacao`, com link para o cliente.
2. **Análise por IA da nota técnica:** fica em `estoque` (nota) e a análise de clientes em `crm`.
   Proposta: um módulo `ia` compartilhado, chamado pelos dois apps, para não repetir a integração.
3. **Configurações:** só preferências por usuário, ou também parâmetros globais (ex.: limite de
   dias sem contato, desconto adicional padrão)? Proposta: os dois, com parâmetros globais
   editáveis só pela coordenação.
4. **Frontend:** Tailwind CSS (proposto) substituindo o tema Admiro. Para desenvolvimento usamos o
   Tailwind via CDN; para produção, compilação com a CLI do Tailwind (um arquivo CSS pequeno).
5. **Interface assíncrona:** AJAX (fetch) para ações, com overlay de carregamento: escurece o fundo,
   mostra um ícone animado com a ação em andamento e remove o overlay ao concluir ou em caso de erro.

## Ordem de execução (cada passo em commit próprio, com testes)

1. Criar os quatro apps vazios, registrados em `INSTALLED_APPS`, sem mover nada.
2. Mover `estoque` (modelos, serviços de importação, avaliação e nota) e atualizar imports e testes.
3. Mover `precificacao` (métrica, regras, lote, propostas) e atualizar imports e testes.
4. Mover `crm` (o que sobrar) e criar `ia` compartilhado.
5. Criar `configuracoes` (preferências e parâmetros).
6. Frontend: sistema de componentes em Tailwind, overlay de carregamento e AJAX nas ações principais.
7. Migrações novas por app (o projeto ainda não tem migrações versionadas, então a base é recriada).

Cada passo: teste escrito antes (vermelho), código (verde), refatoração, commit.

## Status da refatoração (branch refactor/modulos)

Decisões registradas: propostas em `precificacao` (com histórico acessível no cadastro de clientes do `crm`);
`ia` compartilhado e extensível; `configuracoes` com preferências do usuário e parâmetros globais; tema Admiro
removido; frontend em Tailwind (CDN por enquanto).

Feito:
- [x] Tema Admiro removido; layout em Tailwind com cabeçalho, menu lateral, navegação mobile e tema claro/escuro.
- [x] Overlay de processamento (`#overlay-processando`) e camada AJAX em `crm/static/crm/js/app.js`.
- [x] Apps `estoque`, `precificacao`, `ia` e `configuracoes` criados e registrados.
- [x] `ia.services`: ponto único de chamada à API, com fallback.
- [x] `configuracoes`: preferências com cache, parâmetros globais, tela e salvamento por AJAX.

Pendente:
- [ ] Mover os modelos de veículos (estoque) para `estoque`, com imports e testes.
- [ ] Mover métricas, lote, propostas e negociação para `precificacao`.
- [ ] Ajustar `crm` e usar `ia.services` na análise de clientes.
- [ ] Converter as telas restantes para os componentes Tailwind (hoje ainda usam classes Bootstrap e
      podem parecer sem estilo até a conversão).
- [ ] Usar as preferências do usuário nas telas (itens por página, desconto adicional padrão, modo compacto).
- [ ] Gerar as migrações por app e executar a suíte (não executada neste ambiente).
