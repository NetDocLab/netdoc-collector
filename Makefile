# Makefile
.PHONY: install uninstall check coverage doc fmt lint tests update

install:
	poetry install --no-interaction --no-ansi
	poetry run pre-commit install
	poetry run pre-commit install --hook-type commit-msg

uninstall:
	poetry run pre-commit uninstall
	poetry run pre-commit uninstall --hook-type commit-msg

check: ## Run all pre-commit tests
	poetry run pre-commit run --all-files

coverage: ## Run tests and show coverage report (TODO: increase to 80)
	poetry run pytest tests --cov=src --cov-report=term-missing --cov-fail-under=50

doc:  ## build the documentation into site/
	poetry run mkdocs build --strict

fmt: ## Code formatting
	poetry run ruff format .
	poetry run ruff check --fix

lint: ## Code linting (check only)
	poetry run ruff check . --output-format=full
	poetry run mypy src/

tests: ## Run tests (pytest only)
	poetry run pytest tests/ -v --tb=short

update: ## Update poetry, SBOM, SDK
	poetry add netdoc-sdk@latest
	poetry lock
	python -m venv .venv-sbom
	.venv-sbom/bin/pip install .
	poetry run cyclonedx-py environment .venv-sbom/bin/python -o sbom-cyclonedx.json
	rm -rf .venv-sbom
	poetry run cyclonedx-py poetry -o sbom-cyclonedx-dev.json
	rm -rf ../ntc-templates
	git clone https://github.com/networktocode/ntc-templates ../ntc-templates
	mv ../ntc-templates/ntc_templates/templates src/netdoc_collector/ntc-templates
	rm -rf ../ntc-templates
	$(MAKE) fmt
	$(MAKE) check
