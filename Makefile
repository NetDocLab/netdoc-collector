# Development tasks: install, update, lint, test and documentation.
.PHONY: all install update lint unit-test integration-test test doc

ifeq ($(CI),true)
# Pipeline: check only, never modify files
RUFF_CHECK_ARGS    :=
RUFF_FORMAT_REPAIR :=
else
# Local: fix what can be fixed, but still exit with an error if anything changed
RUFF_CHECK_ARGS    := --fix --exit-non-zero-on-fix
RUFF_FORMAT_REPAIR := || { poetry run ruff format . && exit 1; }
endif

all: install update test doc

install:
	poetry install --no-interaction --no-ansi

update:
	poetry add netdoc-sdk@latest
	poetry update netdoc
	poetry lock
	python -m venv .venv-sbom
	.venv-sbom/bin/pip install .
	poetry run cyclonedx-py environment .venv-sbom/bin/python -o sbom-cyclonedx.json
	rm -rf .venv-sbom
	poetry run cyclonedx-py poetry -o sbom-cyclonedx-dev.json
	rm -rf ../ntc-templates src/netdoc_collector/ntc_templates
	git clone https://github.com/networktocode/ntc-templates ../ntc-templates
	mv ../ntc-templates/ntc_templates/templates src/netdoc_collector/ntc_templates
	rm -rf ../ntc-templates

lint:
	poetry run ruff check $(RUFF_CHECK_ARGS) --output-format=full
	poetry run ruff format . --check --diff $(RUFF_FORMAT_REPAIR)
	poetry run pre-commit run --all-files
	poetry run mypy src/

unit-test:
	# Unit tests need neither Django nor the backend settings.
	poetry run pytest -p no:django tests/unit --tb=short --cov=src --cov-report=term-missing --cov-fail-under=40

integration-test:
	poetry run pytest tests/integration --tb=short --no-cov

test: lint unit-test integration-test

doc:
	poetry run mkdocs build --strict
