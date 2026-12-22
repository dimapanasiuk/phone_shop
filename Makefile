export PYTHONPATH := src

.PHONY: sync run lint format typecheck check migrate revision up down test

sync:
	uv sync

run:
	uv run fastapi dev src/main.py

lint:
	uv run ruff check src

format:
	uv run ruff format src
	uv run ruff check --fix src

typecheck:
	uv run ty check

check: lint typecheck

test:
	uv run pytest

migrate:
	uv run alembic upgrade head

revision:
	uv run alembic revision --autogenerate -m "$(m)"

up:
	docker compose up --build

down:
	docker compose down
