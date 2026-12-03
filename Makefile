.PHONY: install test lint types format check sample run clean

install:
	uv sync

test:
	uv run pytest

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff check --fix .
	uv run ruff format .

types:
	uv run mypy

check: lint types test

sample:
	uv run python examples/make_sample_db.py

run: sample
	uv run modular-data-ci run -c examples/modular-data-ci.yml

clean:
	rm -rf dist build .pytest_cache .ruff_cache .coverage htmlcov examples/data/*.duckdb
