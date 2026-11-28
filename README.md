# B2B Sales

Plataforma web de vendas B2B desenvolvida em **Django**.

> 🚧 **Status:** em desenvolvimento. Hoje o projeto possui a estrutura base (configurações, app `core`,
> página inicial), a suíte de testes unitários, o ambiente Docker e a integração contínua.

[![CI](https://github.com/SEU_USUARIO/B2B_Project/actions/workflows/ci.yml/badge.svg)](https://github.com/SEU_USUARIO/B2B_Project/actions/workflows/ci.yml)

---

## Sumário

- [Tecnologias](#tecnologias)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Executando localmente (sem Docker)](#executando-localmente-sem-docker)
- [Executando com Docker](#executando-com-docker)
- [Variáveis de ambiente](#variáveis-de-ambiente)
- [Testes](#testes)
- [Visual Studio Code](#visual-studio-code)
- [Integração contínua (CI)](#integração-contínua-ci)
- [Fluxo de trabalho com Git/GitHub](#fluxo-de-trabalho-com-gitgithub)
- [Problemas comuns](#problemas-comuns)

---

## Tecnologias

| Camada | Tecnologia |
|---|---|
| Linguagem | Python 3.12 ou superior |
| Framework | Django 6.1 |
| Banco de dados | SQLite (desenvolvimento local) · PostgreSQL 17 (Docker/produção) |
| Servidor de produção | Gunicorn + WhiteNoise (estáticos) |
| Testes | `django.test` (unittest) · coverage |
| Contêineres | Docker + Docker Compose |
| CI | GitHub Actions |

## Estrutura do projeto

```
B2B_Project/
├── B2BSales/                    # Configuração do projeto Django
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py / asgi.py
│   └── tests/                   # Testes de configuração, URLs, WSGI/ASGI, manage.py, Docker
├── core/                        # App principal
│   ├── templates/core/index.html
│   ├── views.py / urls.py / models.py / admin.py
│   └── tests/                   # Testes de views, URLs, templates, admin e app
├── templates/base.html          # Template base do projeto
├── static/                      # Arquivos estáticos (css, js, img, fonts)
├── docker/entrypoint.sh         # Script de inicialização do container
├── docs/
│   ├── DOCKER.md                # Guia completo do Docker
│   └── GITHUB.md                # Passo a passo do GitHub
├── .github/workflows/ci.yml     # Pipeline de CI
├── .vscode/                     # Tarefas, debug e configurações do VS Code
├── Dockerfile
├── docker-compose.yml           # Base (web + PostgreSQL)
├── docker-compose.override.yml  # Desenvolvimento (aplicado automaticamente)
├── requirements.txt             # Dependências
├── requirements-dev.txt         # Ferramentas de desenvolvimento/teste
├── requirements-docker.txt      # Extras para a imagem Docker
├── env.example                  # Modelo de variáveis de ambiente
├── .coveragerc / pytest.ini     # Cobertura e Test Explorer do VS Code
└── manage.py
```

---

## Executando localmente (sem Docker)

### Pré-requisitos
- Python 3.12 ou superior
- Git

### Passo a passo

**1. Clonar o repositório**
```bash
git clone https://github.com/SEU_USUARIO/B2B_Project.git
cd B2B_Project
```

**2. Criar e ativar o ambiente virtual**
```bash
python -m venv .venv

# Linux / macOS
source .venv/bin/activate

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
```

**3. Instalar as dependências**
```bash
pip install -r requirements.txt
pip install -r requirements-dev.txt   # opcional: ferramentas de teste/VS Code
```

**4. Configurar as variáveis de ambiente**
```bash
cp env.example .env        # Windows: copy env.example .env
```
Edite o `.env` e defina uma chave secreta:
```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```
Cole o resultado em `DJANGO_SECRET_KEY`. Sem `DATABASE_URL`, o projeto usa SQLite automaticamente.

> O Django **não** lê o `.env` sozinho. No VS Code o terminal já carrega o arquivo
> (`python.terminal.useEnvFile`). Em outros terminais, exporte as variáveis ou use Docker.

**5. Criar o banco e o administrador**
```bash
python manage.py migrate
python manage.py createsuperuser
```

**6. Iniciar o servidor**
```bash
python manage.py runserver
```

Acesse: http://127.0.0.1:8000 · Admin: http://127.0.0.1:8000/admin/

---

## Executando com Docker

Sobe o Django e o PostgreSQL com um único comando. Guia completo em **[docs/DOCKER.md](docs/DOCKER.md)**.

### Pré-requisitos
- Docker Desktop (Windows/macOS) ou Docker Engine + Compose v2 (Linux)

### Passo a passo

```bash
# 1. Variáveis de ambiente
cp env.example .env
#    edite o .env: DJANGO_SECRET_KEY e POSTGRES_PASSWORD (obrigatórios)

# 2. Subir (modo desenvolvimento)
docker compose up --build

# 3. Em outro terminal: criar o administrador
docker compose exec web python manage.py createsuperuser
```

Acesse: http://localhost:8000

| Ação | Comando |
|---|---|
| Subir em segundo plano | `docker compose up -d` |
| Ver logs | `docker compose logs -f web` |
| Parar | `docker compose down` |
| Parar e apagar o banco ⚠️ | `docker compose down -v` |
| Shell Django | `docker compose exec web python manage.py shell` |
| Migrations | `docker compose exec web python manage.py makemigrations` / `migrate` |
| Testes | `docker compose run --rm web python manage.py test` |
| Modo produção-like | `docker compose -f docker-compose.yml up -d --build` |

---

## Variáveis de ambiente

Definidas no arquivo `.env` (modelo em `env.example`). O `.env` **nunca** deve ser commitado.

| Variável | Descrição | Padrão |
|---|---|---|
| `DJANGO_SECRET_KEY` | Chave secreta do Django. **Obrigatória em produção.** | `dev-insegura` |
| `DJANGO_DEBUG` | `1` liga o modo debug; qualquer outro valor desliga. | `1` |
| `DJANGO_ALLOWED_HOSTS` | Hosts permitidos, separados por vírgula (usada com `DEBUG=0`). | vazio |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Origens confiáveis para CSRF (ex.: `https://app.seudominio.com.br`). | vazio |
| `DATABASE_URL` | URL do banco (`postgres://usuario:senha@host:5432/banco`). Sem ela, usa SQLite. | SQLite |
| `TRUST_PROXY` | `1` apenas se estiver atrás de proxy reverso com HTTPS (Nginx/Traefik). | `0` |
| `POSTGRES_DB` · `POSTGRES_USER` · `POSTGRES_PASSWORD` | Credenciais do PostgreSQL usadas pelo Docker Compose. | — |
| `WEB_PORT` | Porta publicada no seu computador pelo Docker. | `8000` |
| `ANTHROPIC_API_KEY` · `ANTHROPIC_MODEL` | Reservadas para a futura análise por IA (opcional). | vazio |

---

## Testes

Os testes usam o `django.test` (unittest). Cobrem configuração, URLs, views, templates, admin, WSGI/ASGI,
`manage.py` e a consistência dos arquivos de Docker/CI.

```bash
# todos os testes
python manage.py test --verbosity 2

# um app, módulo, classe ou método
python manage.py test core
python manage.py test core.tests.test_views
python manage.py test core.tests.test_views.IndexViewTests.test_get_retorna_200

# em paralelo
python manage.py test --parallel
```

### Cobertura

```bash
python -m coverage run manage.py test
python -m coverage report -m      # relatório no terminal
python -m coverage html           # gera htmlcov/index.html
```

### Convenções para novos testes
- Um arquivo `test_*.py` por assunto, dentro da pasta `tests/` do app.
- Use `SimpleTestCase` quando não precisar de banco e `TestCase` quando precisar.
- Nome dos métodos descreve o comportamento esperado (`test_anonimo_e_redirecionado_para_login`).
- Todo bug corrigido ganha um teste de regressão.

---

## Visual Studio Code

A pasta `.vscode/` já vem configurada. Instale as extensões recomendadas quando o VS Code sugerir.

| Recurso | Como usar |
|---|---|
| Rodar todos os testes | `Ctrl+Shift+P` → *Tasks: Run Test Task* |
| Rodar um alvo específico | *Tasks: Run Task* → **Django: Rodar testes de um módulo/classe/método** |
| Cobertura | *Tasks: Run Task* → **Cobertura: testes + relatório + HTML** |
| Debug com breakpoints | Aba *Run and Debug* → **Django: Testes (todos)** ou **Django: Runserver** |
| Test Explorer (ícone de frasco) | Requer `pip install -r requirements-dev.txt` (usa pytest-django apenas como ponte) |

---

## Integração contínua (CI)

O workflow `.github/workflows/ci.yml` roda a cada *push* na `main` e em todo *pull request*:

1. `python manage.py check`
2. Testes com cobertura
3. Build da imagem Docker (sem publicar)

Um pull request só deve ser mesclado com o CI ✅ verde.

---

## Fluxo de trabalho com Git/GitHub

Passo a passo completo (primeiro envio, autenticação, branches, pull requests e proteção da `main`)
em **[docs/GITHUB.md](docs/GITHUB.md)**. Resumo do dia a dia:

```bash
git switch main && git pull
git switch -c feat/nome-da-tarefa

# programar + testar
python manage.py test

git add .
git commit -m "FEAT - descrição curta"
git push -u origin feat/nome-da-tarefa
# abrir o Pull Request no GitHub e aguardar o CI
```

Padrão de mensagens de commit: `FEAT -` (funcionalidade), `FIX -` (correção), `TEST -` (testes),
`DOCS -` (documentação), `REFACTOR -` (refatoração).

---

## Problemas comuns

| Sintoma | Solução |
|---|---|
| `ModuleNotFoundError: No module named 'django'` | Ative o ambiente virtual e rode `pip install -r requirements.txt` |
| *DisallowedHost* (erro 400) | Com `DEBUG=0`, inclua o domínio em `DJANGO_ALLOWED_HOSTS` |
| Erro 403 de CSRF atrás de proxy | Defina `DJANGO_CSRF_TRUSTED_ORIGINS` e `TRUST_PROXY=1` |
| `port is already allocated` (Docker) | Defina `WEB_PORT=8080` no `.env` |
| `variable is not set: POSTGRES_PASSWORD` | Faltam as variáveis `POSTGRES_*` no `.env` |
| Erro com `\r` no `entrypoint.sh` | Fim de linha do Windows: `git add --renormalize .` e reconstrua |
| Mais problemas e soluções | [docs/DOCKER.md](docs/DOCKER.md) · [docs/GITHUB.md](docs/GITHUB.md) |

---

## Licença

Defina aqui a licença do projeto (ex.: MIT) ou indique que o código é proprietário.
