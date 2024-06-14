.PHONY: install dev test lint type-check fmt clean

install:
	pip install .

dev:
	pip install -e ".[dev]"

test:
	pytest tests/ -v --tb=short

coverage:
	pytest tests/ --cov=pr_risk_engine --cov-report=term-missing

lint:
	ruff check pr_risk_engine/ tests/

fmt:
	ruff format pr_risk_engine/ tests/

type-check:
	mypy pr_risk_engine/ --strict

validate:
	pr-risk validate --config rules.yaml

clean:
	rm -rf build/ dist/ *.egg-info __pycache__ .pytest_cache .mypy_cache .coverage htmlcov
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
