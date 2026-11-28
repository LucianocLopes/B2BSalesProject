#!/bin/sh
# Executado sempre que o container sobe, antes do comando principal (CMD).
set -e

if [ "${RUN_MIGRATIONS:-1}" = "1" ]; then
    echo ">> Aplicando migrations..."
    python manage.py migrate --noinput
fi

# Entrega o controle ao comando principal (gunicorn / runserver / test ...)
exec "$@"
