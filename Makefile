.PHONY: run dev install test lint docker-up docker-down

install:
	pip install -r requirements.txt

run:
	uvicorn app.main:app --host 0.0.0.0 --port 8000

dev:
	uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

test:
	pytest tests/ -v

lint:
	ruff check app/ tests/

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down

init-db:
	python -m app.database
