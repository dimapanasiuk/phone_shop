# Phone shop

Бэкенд магазина телефонов. Основа — FastAPI-бойлерплейт: слои `api → services → models`.

## Слои

```text
src/
  api/v1/          HTTP: роуты и схемы версии API
  auth/            JWT, пароли, current user
  db/              engine, session
  models/          SQLAlchemy
  services/        бизнес-логика
  utils/           logging, исключения
  config.py
  main.py
```

Поток запроса: `api → services → models`. Роут не ходит в SQL напрямую.

Импорты идут от корня `src`, поэтому локальные команды используют `PYTHONPATH=src`.

В сервисе есть регистрация, логин, `/auth/me` с ролью, публичный каталог, корзина, checkout и админские маршруты каталога и заказов.

## API

Базовый префикс: `/api/v1`. Ошибки возвращаются как `{ "error": { "code", "message" } }`.

Публичные маршруты:
- `POST /auth/register`, `POST /auth/login`, `GET /auth/me`
- `GET /catalog/products`, `GET /catalog/products/{product_id}`
- `GET /health`, `GET /health/ready`

Корзина и заказы требуют вход:
- `GET /cart`, `POST /cart/items`, `PATCH /cart/items/{variant_id}`, `DELETE /cart/items/{variant_id}`
- `POST /orders` с заголовком `Idempotency-Key`
- `GET /orders`, `GET /orders/{order_id}`
- `POST /orders/{order_id}/pay` с `Idempotency-Key`
- `POST /orders/{order_id}/cancel`

Админские маршруты требуют роль `admin`:
- `POST/GET /admin/brands`
- `POST/GET /admin/products`, `GET/PATCH /admin/products/{product_id}`
- `POST /admin/products/{product_id}/variants`, `PATCH /admin/variants/{variant_id}`
- `POST /admin/products/{product_id}/unpublish`, `POST /admin/variants/{variant_id}/unpublish`
- `GET /admin/orders`, `GET /admin/orders/{order_id}`, `POST /admin/orders/{order_id}/status`

Публичная регистрация всегда создаёт `customer`. Первого администратора назначает оператор, например обновив `users.role` в Postgres.

## Запуск

```bash
cp .env.example .env
uv sync
docker compose up -d postgres
# Если порт 5432 занят: HOST_POSTGRES_PORT=5435 docker compose up -d postgres
# и в .env выставить POSTGRES_PORT=5435
PYTHONPATH=src uv run alembic upgrade head
PYTHONPATH=src uv run fastapi dev src/main.py
```

Для Docker:

```bash
docker compose up --build
```

`docker compose up` сам дождётся Postgres, применит миграции и только потом запустит backend.

Документация: http://localhost:8000/docs

## Команды

```bash
make lint
make typecheck
make test
make migrate
make up
make revision m="describe change"
```
