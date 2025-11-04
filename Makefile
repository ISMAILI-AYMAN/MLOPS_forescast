.PHONY: help install test lint format docker-build docker-up docker-down k8s-deploy clean

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Available targets:'
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install dependencies
	pip install -r requirements-full.txt

install-dev: ## Install development dependencies
	pip install -r requirements-full.txt
	pip install black flake8 pylint mypy

test: ## Run tests
	pytest tests/ -v --cov=src --cov-report=html

lint: ## Run linters
	flake8 src/ api/ tests/
	pylint src/ api/

format: ## Format code with black
	black src/ api/ tests/

format-check: ## Check code formatting
	black --check src/ api/ tests/

# Docker targets
docker-build: ## Build all Docker images
	docker-compose build

docker-up: ## Start all services
	docker-compose up -d

docker-down: ## Stop all services
	docker-compose down

docker-logs: ## View logs
	docker-compose logs -f

docker-clean: ## Clean Docker resources
	docker-compose down -v
	docker system prune -f

# Pipeline targets
pipeline-run: ## Run full pipeline locally
	python -m src.data.ingest_uci --input "data/raw/Online Retail.xlsx" --out data/interim/uci.parquet
	python -m src.data.prepare_series --in data/interim/uci.parquet --out data/processed/daily_demand.parquet
	python -m src.features.build_features --in data/processed/daily_demand.parquet --out data/processed/features.parquet
	python -m src.models.train_mlflow --in data/processed/features.parquet --artifact models/artifacts/hgbr.pkl
	python -m src.models.predict --artifact models/artifacts/hgbr.pkl --in data/processed/features.parquet --out data/processed/forecast.parquet
	python -m src.inventory.optimizer --forecast data/processed/forecast.parquet --out data/processed/inventory.csv

# API targets
api-dev: ## Run API in development mode
	uvicorn api.main:app --reload --host 0.0.0.0 --port 8000

dashboard-dev: ## Run dashboard in development mode
	streamlit run app/streamlit_app.py

# Kubernetes targets
k8s-deploy-staging: ## Deploy to Kubernetes staging
	kubectl apply -k k8s/staging/

k8s-deploy-prod: ## Deploy to Kubernetes production
	kubectl apply -k k8s/production/

k8s-delete-staging: ## Delete staging deployment
	kubectl delete -k k8s/staging/

k8s-delete-prod: ## Delete production deployment
	kubectl delete -k k8s/production/

k8s-status: ## Check Kubernetes deployment status
	kubectl get all -n staging
	kubectl get all -n production

# MLflow targets
mlflow-ui: ## Start MLflow UI locally
	mlflow ui --backend-store-uri ./mlruns --port 5000

# Airflow targets
airflow-init: ## Initialize Airflow database
	airflow db init
	airflow users create --username admin --password admin --firstname Admin --lastname User --role Admin --email admin@example.com

airflow-webserver: ## Start Airflow webserver
	airflow webserver --port 8080

airflow-scheduler: ## Start Airflow scheduler
	airflow scheduler

# Cleanup targets
clean: ## Clean generated files
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf .pytest_cache
	rm -rf htmlcov
	rm -rf .coverage
	rm -rf dist build

clean-data: ## Clean generated data files
	rm -rf data/interim/*
	rm -rf data/processed/*
	rm -rf models/artifacts/*

# Documentation targets
docs: ## Generate documentation
	@echo "Documentation is in README.md, E2E_SETUP.md, and API docs at /docs"

# Git targets
git-setup: ## Setup git hooks
	@echo "Setting up pre-commit hooks..."
	pip install pre-commit
	pre-commit install

# All-in-one targets
setup: install git-setup ## Complete setup (install + git hooks)
	@echo "Setup complete!"

dev: docker-up ## Start development environment
	@echo "Services starting..."
	@echo "Airflow: http://localhost:8080"
	@echo "MLflow: http://localhost:5000"
	@echo "API: http://localhost:8000/docs"
	@echo "Dashboard: http://localhost:8501"

