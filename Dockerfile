# syntax=docker/dockerfile:1
ARG PYTHON_VERSION=3.14
FROM python:${PYTHON_VERSION}-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    WEB_CONCURRENCY=3

WORKDIR /app

# Usuário sem privilégios (não rodar como root dentro do container)
RUN groupadd --system --gid 1000 app \
    && useradd --system --uid 1000 --gid app --create-home app

# Dependências primeiro: aproveita o cache do Docker quando só o código muda
COPY requirements.txt requirements-docker.txt ./
RUN pip install -r requirements-docker.txt

COPY --chown=app:app . .
RUN mkdir -p /app/staticfiles /app/media \
    && chown -R app:app /app/staticfiles /app/media

USER app

# Junta os arquivos estáticos (admin + static/) em /app/staticfiles
RUN python manage.py collectstatic --noinput

EXPOSE 8000

ENTRYPOINT ["sh", "/app/docker/entrypoint.sh"]
# Número de workers vem de WEB_CONCURRENCY (lido pelo próprio Gunicorn)
CMD ["gunicorn", "B2BSales.wsgi:application", "--bind", "0.0.0.0:8000", "--access-logfile", "-"]
