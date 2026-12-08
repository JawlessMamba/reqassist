# ReqAssist tasks. On Windows without make, use: ./scripts/dev.ps1 <target>
.PHONY: help dev api web install testdb test lint typecheck migrate openapi eval

help:
	@echo "make install      install backend (uv) and frontend (npm) dependencies"
	@echo "make dev          how to run the API and the web app locally"
	@echo "make api          run the API on :8000 (reload)"
	@echo "make web          run the web app on :3000"
	@echo "make migrate      apply database/migrations to DATABASE_URL"
	@echo "make testdb       start the throwaway test Postgres (Docker, :54329)"
	@echo "make lint         ruff + eslint + prettier"
	@echo "make typecheck    mypy (strict) + tsc"
	@echo "make test         backend, RLS and frontend tests (needs testdb)"
	@echo "make openapi      regenerate the frontend API types from the backend"
	@echo "make eval         run the pipeline smoke eval against Groq"

dev:
	@echo "1. Fill in backend/.env and frontend/.env.local (see README.md)."
	@echo "2. Terminal 1:  make api    -> http://localhost:8000/docs"
	@echo "3. Terminal 2:  make web    -> http://localhost:3000"

install:
	cd backend && uv sync
	cd frontend && npm install

api:
	cd backend && uv run uvicorn app.main:app --reload --port 8000

web:
	cd frontend && npm run dev

migrate:
	cd backend && uv run python -m scripts.migrate

testdb:
	docker compose up -d testdb

lint:
	cd backend && uv run ruff check . && uv run ruff format --check .
	cd frontend && npm run lint && npm run format:check

typecheck:
	cd backend && uv run mypy app
	cd frontend && npm run typecheck

test: testdb
	cd backend && uv run pytest -q && uv run pytest ../database/tests -q
	cd frontend && npm test

openapi:
	cd frontend && npm run gen:api

eval:
	cd backend && uv run python -m eval.smoke_pipeline
