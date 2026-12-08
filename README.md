# Django-магазин

Самостоятельный магазин для практической 20.7. В каталоге есть страницы товаров,
фотографии, фильтрация через API и выгрузка JSON. Управление ассортиментом
доступно сотрудникам с разрешениями Django. Пользователь видит свои заказы.
Сотрудник с разрешением на просмотр заказов видит все заказы.

## Запуск

Нужны Docker Engine и Docker Compose. В каталоге проекта выполните:

```sh
cp .env.example .env
sed -i "s/^DJANGO_SECRET_KEY=.*/DJANGO_SECRET_KEY=$(openssl rand -hex 32)/" .env
docker compose up -d --build --wait
```

Локальный каталог открывается по адресу [http://localhost:8000/shop/](http://localhost:8000/shop/).
Для ВМ укажите в `.env` публичный IP в `DJANGO_ALLOWED_HOSTS` рядом с
`localhost,127.0.0.1`. Установите `DJANGO_WEB_PORT=80`, если этот порт
свободен и доступен извне. Для проверки используйте URL магазина с IP ВМ.
Адреса управления и API — `/admin/` и `/shop/api/products/`.

Сборка устанавливает пакеты из `Pipfile.lock` через Pipenv в системный Python
образа. При старте Django применяет миграции и собирает статику. Если
`DJANGO_SEED_DEMO=1`, пустой каталог заполняется демонстрационными товарами.
Nginx обслуживает статику и фотографии товаров при `DJANGO_DEBUG=0`.
SQLite и загруженные фотографии хранятся в томах Compose.
Оба сервиса используют `restart: always`.

## Проверка

```sh
docker compose exec shop python manage.py test
docker compose exec shop python manage.py makemigrations --check --dry-run
docker compose exec shop python -m pip check
docker compose ps
```

Для работы с админкой создайте пользователя командой
`docker compose exec shop python manage.py createsuperuser`.
На публичном учебном HTTP-стенде используйте демонстрационные данные.
