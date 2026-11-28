# Docker – B2B Sales

Ambiente com **Django + PostgreSQL** em containers. Funciona igual em qualquer máquina.

## Pré-requisitos
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows/Mac) ou Docker Engine + Compose v2 (Linux)
- Conferir: `docker --version` e `docker compose version`

## Arquivos

| Arquivo | Para quê |
|---|---|
| `Dockerfile` | Receita da imagem do Django (Python slim, usuário não-root, Gunicorn) |
| `docker/entrypoint.sh` | Roda `migrate` ao subir e depois inicia o servidor |
| `docker-compose.yml` | Base: serviços `web` (Django) e `db` (PostgreSQL 17) |
| `docker-compose.override.yml` | **Desenvolvimento**: aplicado automaticamente (runserver + código local montado) |
| `requirements-docker.txt` | Extras da imagem: gunicorn, whitenoise, psycopg |
| `.dockerignore` | Impede `.env`, `.venv`, `.git` etc. de entrarem na imagem |
| `.gitattributes` | Força fim de linha LF em `.sh` (evita erro no Linux/Docker) |

## 1. Configurar o `.env`

```bash
cp env.example .env          # se ainda não tiver
```

Edite o `.env` e confira:

```env
DJANGO_SECRET_KEY=<gere uma chave>     # python -c "import secrets; print(secrets.token_urlsafe(50))"
DJANGO_DEBUG=1
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost

POSTGRES_DB=b2bsalesbd
POSTGRES_USER=b2bsalesuser
POSTGRES_PASSWORD=uma-senha-forte-sem-@-:-/-#
```

> O `DATABASE_URL` **não precisa** ser definido: o compose monta sozinho.
> Se a senha tiver `@ : / #`, use URL-encode (`@` → `%40`).

## 2. Subir em desenvolvimento

```bash
docker compose up --build
```

Acesse **http://localhost:8000** (admin em `/admin/`). Em outro terminal, crie o administrador:

```bash
docker compose exec web python manage.py createsuperuser
```

Em dev o código local é montado no container: salvou o arquivo, o servidor recarrega.

## 3. Comandos do dia a dia

| Ação | Comando |
|---|---|
| Subir em segundo plano | `docker compose up -d` |
| Ver logs | `docker compose logs -f web` |
| Parar | `docker compose down` |
| Parar **e apagar o banco** | `docker compose down -v` ⚠️ |
| Reconstruir após mudar dependências | `docker compose up --build` |
| Shell Django | `docker compose exec web python manage.py shell` |
| Criar migrations | `docker compose exec web python manage.py makemigrations` |
| Aplicar migrations | `docker compose exec web python manage.py migrate` |
| Shell do PostgreSQL | `docker compose exec db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'` |

## 4. Rodar os testes no container

```bash
docker compose run --rm web python manage.py test --verbosity 2
```

(Usa o PostgreSQL real; o Django cria e apaga um banco `test_...` sozinho.)

Com cobertura:

```bash
docker compose run --rm web sh -c "python -m coverage run manage.py test && python -m coverage report"
```

## 5. Modo produção-like (Gunicorn, sem montar o código)

```bash
docker compose -f docker-compose.yml up -d --build
```

O `-f docker-compose.yml` faz o Compose **ignorar** o override de desenvolvimento. No `.env` de produção:

```env
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=<chave longa e única>
DJANGO_ALLOWED_HOSTS=app.seudominio.com.br
DJANGO_CSRF_TRUSTED_ORIGINS=https://app.seudominio.com.br
TRUST_PROXY=1        # somente se estiver atrás de Nginx/Traefik com HTTPS
```

Com `TRUST_PROXY=1` os cookies passam a ser `Secure` (só funcionam em HTTPS). Para testar o modo produção em
`http://localhost`, deixe `TRUST_PROXY=0` e use `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1`.

Os estáticos são servidos pelo WhiteNoise; o HTTPS/domínio fica a cargo do seu proxy reverso.

## 6. Backup e restauração do banco

```bash
# backup
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > backup.sql

# restaurar
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"' < backup.sql
```

## 7. Problemas comuns

| Sintoma | Causa / solução |
|---|---|
| `variable is not set: POSTGRES_PASSWORD` | Faltam as variáveis `POSTGRES_*` no `.env` |
| `exec /app/docker/entrypoint.sh: no such file` ou `\r` | Arquivo com fim de linha Windows (CRLF). Rode `git add --renormalize .` e reconstrua |
| `port is already allocated` | Porta 8000 ocupada: defina `WEB_PORT=8080` no `.env` |
| Erro 400 *DisallowedHost* | Falta o domínio em `DJANGO_ALLOWED_HOSTS` (com `DEBUG=0`) |
| Erro 403 CSRF atrás de proxy | Defina `DJANGO_CSRF_TRUSTED_ORIGINS=https://seu-dominio` e `TRUST_PROXY=1` |
| Mudei o `.env` e nada mudou | `docker compose up -d --force-recreate` |
| Banco com dados antigos/inconsistentes | `docker compose down -v` (apaga o volume) e suba de novo |
