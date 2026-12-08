#!/bin/sh
set -eu

python manage.py migrate --noinput
python manage.py collectstatic --noinput
if [ "${DJANGO_SEED_DEMO:-0}" = 1 ]; then
    python manage.py seed_catalog
fi

exec gunicorn mysite.wsgi:application --bind 0.0.0.0:8000 --workers 2 --access-logfile -
