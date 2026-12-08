FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY Pipfile Pipfile.lock ./
RUN python -m pip install pipenv==2026.12.1 \
    && pipenv install --deploy --system \
    && python -m pip check

COPY . .
RUN useradd --uid 10001 --no-create-home shop \
    && install -d -o shop -g shop /app/var /app/media /app/staticfiles \
    && chmod 0755 /app/entrypoint.sh
USER shop
ENTRYPOINT ["/app/entrypoint.sh"]
