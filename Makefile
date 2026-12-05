.PHONY: setup check lint fmt types test eval schemas tasks tasks-check security local

setup:            ## install dependencies from the lockfile
	uv sync --locked

check: lint types test schemas-check tasks-check security   ## the Python checks CI runs

lint:
	uv run ruff check src tests scripts
	uv run ruff format --check src tests scripts

fmt:
	uv run ruff check --fix src tests scripts
	uv run ruff format src tests scripts

types:
	uv run mypy

test:
	uv run pytest --cov --cov-report=term-missing

eval:             ## public evaluation, offline: no key, no private data (eval/README.md)
	uv run python scripts/eval_public.py

schemas:          ## regenerate schemas/ and docs/capabilities.md after a contract change
	uv run python scripts/export_schemas.py

schemas-check:
	uv run python scripts/export_schemas.py --check

security:         ## Bandit security lint (also run in CI; gitleaks runs in CI only)
	uv run bandit -r src scripts -c pyproject.toml

tasks:            ## show open tasks; WHO=tatiana|christophe|joey for one person
	uv run python scripts/tasks.py $(if $(WHO),--who $(WHO),)

tasks-check:
	uv run python scripts/tasks.py --check

local:            ## run the whole app in Docker (same image as the VM, dev sign-in) at http://127.0.0.1:8080
	docker compose up --build
