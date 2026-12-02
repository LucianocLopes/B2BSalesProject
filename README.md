# B2B Sales

Plataforma web de vendas B2B em **Django**, para lojistas e operações de veículos: controle de estoque e
precificação, análise de laudos de vistoria, CRM de prospecção e painel de metas.

> **Status:** em desenvolvimento. Os módulos de contas, painel, estoque, CRM e análise de laudo estão
> implementados e cobertos por testes. Pendências estão listadas em [Limitações e próximos passos](#limitações-e-próximos-passos).

---

## Sumário

- [Módulos](#módulos)
- [Fluxos principais](#fluxos-principais)
- [Tecnologias](#tecnologias)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Configuração (variáveis de ambiente)](#configuração-variáveis-de-ambiente)
- [Executando localmente](#executando-localmente)
- [Testes](#testes)
- [Migrações](#migrações)
- [Executando com Docker](#executando-com-docker)
- [Integração contínua (CI)](#integração-contínua-ci)
- [Fluxo de trabalho com Git](#fluxo-de-trabalho-com-git)
- [Problemas comuns](#problemas-comuns)
- [Limitações e próximos passos](#limitações-e-próximos-passos)
- [Documentação detalhada](#documentação-detalhada)

---

## Módulos

| App | Papel | Principais telas |
|---|---|---|
| `accounts` | Contas e acessos | Entrar, sair, solicitar cadastro, confirmar e-mail, esqueci minha senha, painel, minha conta (modal com abas) |
| `stok` | Estoque, precificação e propostas | Estoque (filtros de marcas e lojas), métrica do dia, lote, propostas, ficha do veículo com avaliação técnica, fotos e vídeos, análise do laudo |
| `crm` | Prospecção e relacionamento com clientes | Lista do funil, cadastro do cliente, ficha (sócios, documentos, propostas), cadência de 7 dias, rotina de 1 hora |
| `core` | Página de apresentação antiga | `/core/` (sem uso no fluxo principal) |

### Contas e painel (`accounts`)
- Cadastro com conta inativa até confirmar o e-mail pelo link enviado.
- Login por e-mail, logoff por botão (POST), recuperação de senha por e-mail.
- Cada usuário tem **apps liberados** (`crm`, `stok`). Administradores abrem todos.
- Menu lateral recolhível, com apenas os apps liberados. Cabeçalho com a marca e o nome do usuário, que abre
  **Minha conta** em modal com três abas: meus dados, objetivos diários (só administradores alteram) e objetivo
  mensal de vendas e faturamento.
- **Painel:** clientes na base; ligações e visitas previstas x realizadas do dia, contra o objetivo do dia;
  agendamentos previstos, confirmados e realizados; veículos no estoque e entrantes; métrica válida; vendas e
  faturamento do mês contra o objetivo.

### Estoque e precificação (`stok`)
- Importação de estoque (Excel e CSV), filtros por placa, modelo, **marcas** e **lojas** (seleção múltipla), KM,
  preço e margem, exportação em PDF.
- **Métrica do dia** (somente staff): regras de desconto por tempo de pátio e escalonamento por quantidade, com
  prévia. Modo visualizar e modo editar.
- **Lote e propostas:** seleção entre páginas e filtros, simulação de desconto dentro da métrica, propostas
  com cliente (do CRM), métrica da ocasião e cópia dos valores. Resultado da proposta: situação da venda,
  faturamento realizado e entrega.
- **Ficha do veículo:** dados do cadastro, avaliação técnica por item (aspecto, gasto previsto e nota de 0 a 10),
  fotos e vídeos (câmera no celular), análise do laudo.
- **Análise do laudo (PDF):** baixa o PDF do link cadastrado, extrai o texto e gera o parecer com:
  situação informada no laudo, observação do vistoriador, pontos a verificar, pneus, e o **resultado pelo Manual
  de Vistoria Cautelar da CNVV** (itens que reprovam, itens com restrição, atenções e sugestão de revistoria).
  Não usa IA. Detalhes em [`docs/CRITERIOS_CNVV.md`](docs/CRITERIOS_CNVV.md).

### CRM de prospecção (`crm`)
- **Cliente:** CNPJ, razão social, nome fantasia, inscrição estadual, endereço completo, telefone e e-mail.
- **Sócios e representantes:** CPF, RG, órgão expedidor, endereço, contatos, marcações de **administrador** e
  **decisor de compra**.
- **Documentos:** cartão CNPJ, contrato social, CNH de sócio, autorização para retirada, documento de pessoa
  autorizada e outros (PDF ou imagem até 10 MB).
- **Propostas do cliente** com resultado: êxito, venda sem faturamento, sem êxito ou em aberto.
- **Funil e interações:** etapas (prospectado, lista enviada, follow-up, lead quente, comprador ativo, sem
  interesse), contatos registrados e próxima ação.
- **Cadência de 7 dias** e **rotina de 1 hora**, a partir da planilha de prospecção.

---

## Fluxos principais

1. **Acesso:** solicitar cadastro → confirmar e-mail → entrar → painel. Esqueci minha senha envia o link de
   redefinição por 24 horas.
2. **Venda de veículo:** importar estoque → definir a métrica do dia → montar lote → criar proposta para um
   cliente → registrar o resultado (venda, faturamento e entrega).
3. **Avaliação do veículo:** abrir a ficha → anexar o laudo (link) → analisar laudo → revisar a avaliação técnica
   e as fotos → salvar (a nota é recalculada).
4. **Prospecção:** cadastrar cliente, sócios e documentos → registrar contatos e próxima ação → seguir a cadência
   de 7 dias → converter em proposta.

---

## Tecnologias

| Camada | Tecnologia |
|---|---|
| Linguagem | Python 3.12 ou superior |
| Framework | Django 6.1 |
| Banco de dados | SQLite (desenvolvimento) · PostgreSQL 17 (Docker/produção) |
| Interface | Templates Django + Tailwind (CDN) + JavaScript sem framework (modal, abas, overlay de processamento) |
| Leitura de PDF | pypdf |
| Servidor de produção | Gunicorn + WhiteNoise (estáticos) |
| Testes | `django.test` (unittest) · coverage |
| Contêineres | Docker + Docker Compose |
| CI | GitHub Actions |

---

## Estrutura do projeto

```
B2BSales/              configurações, urls raiz, wsgi/asgi
accounts/              contas, acessos, painel e objetivos
  models.py            PerfilUsuario, MetaMensal, ObjetivoDiario
  views.py, forms.py   autenticação, cadastro, minha conta
  indicadores.py       números do painel
  permissoes.py        decorador acesso_app
  context_processors.py  menu e dados do usuário
core/                  página de apresentação (legado)
crm/                   prospecção: Cliente, Socio, ClienteDocumento, Interacao, Agendamento
  cadencia.py, rotina.py  cadência de 7 dias e rotina de 1 hora (da planilha)
stok/                  estoque, métrica, lote, propostas, avaliação, laudo
  laudo_pdf.py         baixa e lê o PDF do laudo
  laudo_analise.py     situação, observação, pontos e pneus do texto do laudo
  laudo_criterios.py   critérios do Manual CNVV
  services.py          cálculo de métrica, lote e nota técnica
templates/             base.html (layout mínimo com overlay e scripts)
static/                css/app.css, js/app.js, js/componentes/*.js, manifest, ícones
docs/                  documentação detalhada de cada módulo
docker/                configurações de container
```

---

## Configuração (variáveis de ambiente)

| Variável | Padrão | Uso |
|---|---|---|
| `DJANGO_SECRET_KEY` | `dev-insegura` | **Obrigatória em produção.** O padrão é inseguro e só serve para desenvolvimento. |
| `DJANGO_DEBUG` | `1` | `1` liga o modo de depuração. Em produção use `0`. |
| `DJANGO_ALLOWED_HOSTS` | vazio | Lista separada por vírgula (usada quando `DJANGO_DEBUG=0`). |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | vazio | Origens confiáveis para envio de formulários em produção. |
| `DATABASE_URL` | SQLite local | Ex.: `postgres://usuario:senha@host:5432/banco`. |
| `EMAIL_BACKEND` | console | Em produção, configure um backend SMTP. |
| `DEFAULT_FROM_EMAIL` | `B2B Sales <nao-responda@b2bsales.local>` | Remetente dos e-mails de cadastro e senha. |

> A chave `ANTHROPIC_API_KEY` está comentada no `settings.py`. Sem ela, o serviço de nota técnica usa as regras
> locais, e a análise de laudo não depende de IA.

---

## Executando localmente

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser     # administrador (usa e-mail como login)
python manage.py runserver
```

- Painel: `http://127.0.0.1:8000/` (faça login com o e-mail cadastrado).
- Admin: `http://127.0.0.1:8000/admin/`.
- Em desenvolvimento, os e-mails de confirmação e de redefinição de senha aparecem no console do servidor.
- Contas criadas pelo cadastro ficam inativas até clicar no link de confirmação enviado no console.

---

## Testes

```bash
python manage.py test                     # suíte completa (cerca de 330 testes)
python manage.py test stok                # um app
python -m coverage run manage.py test && python -m coverage report
```

Os testes usam banco próprio e executam todas as migrações, inclusive as de cópia de dados.

---

## Migrações

Ordem de aplicação: `python manage.py migrate`.

| App | Migrações | Observação |
|---|---|---|
| `accounts` | 0001 a 0002 | Perfil de usuário, metas mensais e objetivos diários |
| `core` | 0001 a 0002 | 0002 remove o antigo modelo `Cliente` (já copiado para o CRM) |
| `crm` | 0001 a 0006 | 0002 copia clientes do `core`; 0003 renomeia `Empresa` para `Cliente`; 0006 copia o documento para CNPJ |
| `stok` | 0001 a 0008 | 0006 liga propostas ao cliente do CRM; 0008 adiciona resultado da proposta |

> **Antes de migrar um banco com dados reais, faça backup.** As migrações de cópia foram testadas apenas em banco vazio.

---

## Executando com Docker

Veja [`DOCKER.md`](DOCKER.md). O `docker-compose.yml` sobe a aplicação com PostgreSQL 17 e lê as variáveis
`POSTGRES_USER`, `POSTGRES_PASSWORD` e `POSTGRES_DB`.

---

## Integração contínua (CI)

O workflow em `.github/workflows/ci.yml` roda a suíte de testes com coverage a cada alteração. Detalhes em
[`DOCKER.md`](DOCKER.md) e [`GITHUB.md`](GITHUB.md).

---

## Fluxo de trabalho com Git

- Trabalhe em branches por assunto (`feat/...`, `fix/...`, `refactor/...`) e faça commits pequenos com mensagens
  descritivas, em português.
- Escreva o teste antes da implementação quando possível (TDD).
- Atualize a documentação de cada módulo em `docs/` junto com a mudança.
- Veja [`GITHUB.md`](GITHUB.md) para o fluxo completo de publicação.

---

## Problemas comuns

| Sintoma | Causa provável | Solução |
|---|---|---|
| `pypdf não está instalada` ao analisar laudo | Dependência ausente | `pip install -r requirements.txt` |
| `Não foi possível ler o PDF` | Laudo digitalizado (sem texto) | Peça ao vistoriador o laudo com texto |
| `Não encontrei a situação geral no laudo` | O link não é um laudo de vistoria | Confira o link cadastrado no veículo |
| Fotos ou documentos não abrem | Pasta `media/` sem permissão de escrita | Ajuste a permissão da pasta `media/` |
| Confirmação de cadastro não chega | Backend de e-mail em console | Veja o link no console do servidor (desenvolvimento) |
| Menu sem módulos após login | Usuário sem apps liberados | Administrador libera em Minha conta ou no admin (Perfis) |
| Página `403` ao abrir o CRM | App `crm` não liberado para o usuário | Libere o app no perfil |
| Erro de template com `extends` | `{% load %}` antes de `{% extends %}` | Coloque o `extends` na primeira linha |

---

## Limitações e próximos passos

- **Acesso ao estoque:** as telas de estoque, lote e propostas ainda não checam a liberação do app e algumas
  views estão sem `@login_required` (comentado nas views originais). Recomenda-se reativar antes de produção.
- **Dois layouts:** painel e contas usam o menu novo; estoque e CRM ainda usam o menu próprio do estoque.
- **Prospecção ativa:** roteiros de perguntas por perfil, agendamentos automáticos de follow-up e análise
  de IA do cliente ainda não foram implementados.
- **Lote e proposta:** a venda usa a data de criação da proposta aceita, porque o modelo não guarda a data do aceite.
- **Segredo e modo de depuração:** o padrão de `DJANGO_SECRET_KEY` e `DJANGO_DEBUG` é próprio para desenvolvimento.
- **Não validado no navegador:** os fluxos de modal, abas, overlay e menu recolhível foram verificados por testes
  de presença e de contrato, sem navegador. Teste manualmente em Chrome, Firefox e Safari no iPhone.

---

## Documentação detalhada

Veja o índice em [`docs/README.md`](docs/README.md).
