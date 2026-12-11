.PHONY: lint format test check
lint:
	ruff check .
format:
	ruff check --fix . && black .
test:
	pytest -q
check: lint
	black --check .
	pytest -q
