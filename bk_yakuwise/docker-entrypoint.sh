#!/bin/sh
# Antes de arrancar: aplica migraciones y junta los estáticos del admin.
set -e
python manage.py migrate --noinput
python manage.py collectstatic --noinput
exec "$@"
