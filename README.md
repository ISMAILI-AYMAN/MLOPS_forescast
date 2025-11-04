# Dynamic Demand Forecasting & Inventory Optimization Platform

[![Docker](https://img.shields.io/badge/Docker-Ready-blue)](https://www.docker.com/)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-Ready-blue)](https://kubernetes.io/)
[![MLflow](https://img.shields.io/badge/MLflow-2.9.2-blue)](https://mlflow.org/)
[![Airflow](https://img.shields.io/badge/Airflow-2.8.1-blue)](https://airflow.apache.org/)

Complete end-to-end MLOps platform for demand forecasting and inventory optimization using machine learning, built with production-grade practices.

## 🎯 Overview

Forecasts product demand and optimizes inventory levels using:
- **Time-series forecasting** with HistGradientBoostingRegressor
- **MLflow** for experiment tracking
- **Airflow** for pipeline orchestration  
- **FastAPI** for prediction serving
- **Streamlit** for visualization
- **Docker** for containerization
- **Kubernetes** for cloud deployment
- **GitHub Actions** for CI/CD

## ⚡ Quick Start

### Prerequisites
- Docker Desktop or Docker Engine (20+)
- docker-compose (2+)
- 6GB RAM minimum

### 1. Clone and Setup

```bash
git clone https://github.com/YOUR_USERNAME/demand-forecasting.git
cd demand-forecasting
```

### 2. Download Dataset

```bash
# Download UCI Online Retail dataset
wget -O "data/raw/Online Retail.xlsx" \
  "http://archive.ics.uci.edu/ml/machine-learning-databases/00352/Online%20Retail.xlsx"
```

### 3. Start All Services

```bash
# Start full E2E stack
docker-compose up -d

# Wait 2-3 minutes for initialization
docker-compose ps

# Check services are healthy
docker-compose logs -f
```

### 4. Access Services

- **Airflow**: http://localhost:8080 (admin/admin)
- **MLflow**: http://localhost:5000
- **API Docs**: http://localhost:8000/docs
- **Dashboard**: http://localhost:8501

### 5. Run Pipeline

**Option A: Via Airflow UI**
1. Go to http://localhost:8080
2. Login: admin/admin
3. Enable "demand_forecast_pipeline"
4. Click ▶️ to trigger

**Option B: Manual (for local testing)**
```bash
# Activate virtual environment
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\Activate.ps1 on Windows

# Install dependencies
pip install -r requirements.txt

# Run pipeline steps
python -m src.data.ingest_uci --input "data/raw/Online Retail.xlsx" --out data/interim/uci.parquet
python -m src.data.prepare_series --in data/interim/uci.parquet --out data/processed/daily_demand.parquet
python -m src.features.build_features --in data/processed/daily_demand.parquet --out data/processed/features.parquet
python -m src.models.train_mlflow --in data/processed/features.parquet --artifact models/artifacts/hgbr.pkl
python -m src.models.predict --artifact models/artifacts/hgbr.pkl --in data/processed/features.parquet --out data/processed/forecast.parquet
python -m src.inventory.optimizer --forecast data/processed/forecast.parquet --out data/processed/inventory.csv
```

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                  E2E MLOps Platform                     │
│                                                         │
│  Airflow (Orchestration) → MLflow (Tracking)           │
│         ↓                        ↓                      │
│  Data Pipeline → Features → Model → Forecasts          │
│         ↓                                               │
│  FastAPI (API) ← → Streamlit (Dashboard)               │
│         ↓                                               │
│  PostgreSQL + Redis (Infrastructure)                    │
└─────────────────────────────────────────────────────────┘
```

## 📊 Tech Stack

| Layer | Technology |
|-------|------------|
| **Orchestration** | Apache Airflow 2.8.1 |
| **Experiment Tracking** | MLflow 2.9.2 |
| **ML Framework** | scikit-learn 1.4.0 |
| **API** | FastAPI 0.109.0 |
| **Dashboard** | Streamlit 1.30.0 |
| **Data** | Pandas 2.2.0, NumPy 1.26.3 |
| **Storage** | PostgreSQL 15, Redis 7 |
| **Containerization** | Docker, docker-compose |
| **Deployment** | Kubernetes, Kustomize |
| **CI/CD** | GitHub Actions |

## 🚀 Features

### ML Pipeline
- **Data Ingestion**: UCI Online Retail dataset (400K+ transactions)
- **Feature Engineering**: Time, lag, and rolling window features
- **Model Training**: HistGradientBoostingRegressor with Poisson loss
- **Forecasting**: 7-day demand predictions
- **Inventory Optimization**: Safety stock and reorder point calculations

### MLOps
- **Experiment Tracking**: Automatic logging to MLflow
- **Pipeline Orchestration**: Daily Airflow DAG with 8 Python tasks
- **Model Versioning**: MLflow model registry
- **Monitoring**: Prometheus metrics, structured logging
- **CI/CD**: Automated testing, building, and deployment

### Services
- **REST API**: 8 endpoints for forecasts and inventory
- **Interactive Dashboard**: Product selection, charts, KPIs
- **Health Checks**: Liveness and readiness probes
- **Auto-scaling**: Kubernetes HPA configuration

## 📁 Project Structure

```
├── api/                      # FastAPI application
├── app/                      # Streamlit dashboard
├── configs/                  # Configuration files
├── dags/                     # Airflow DAGs (Python-based)
├── data/                     # Data storage
├── models/                   # Model artifacts
├── src/                      # Source code
│   ├── data/                # Data processing
│   ├── features/            # Feature engineering
│   ├── models/              # Model training/prediction
│   ├── inventory/           # Inventory optimization
│   ├── evaluation/          # Metrics
│   ├── monitoring/          # Model monitoring
│   └── utils/               # Utilities
├── tests/                    # Pytest test suite
├── k8s/                      # Kubernetes manifests
├── .github/workflows/        # CI/CD pipelines
├── docker-compose.yml        # Docker orchestration
├── Dockerfile               # Multi-stage build
├── Dockerfile.airflow       # Airflow custom image
├── requirements.txt         # Python dependencies
├── Makefile                 # Convenient commands
└── README.md               # This file
```

## 🧪 Testing

```bash
# Run all tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=src --cov-report=html

# Specific test
pytest tests/test_features.py -v
```

## 🔧 Configuration

Edit `configs/params.yaml`:

```yaml
model:
  loss: poisson
  learning_rate: 0.08
  max_depth: 6
  max_iter: 400

inventory:
  lead_time_days: 7
  service_level: 0.95
```

## 🌐 API Usage

```python
import requests

# Generate forecast
response = requests.post(
    "http://localhost:8000/api/v1/forecast/",
    json={"product_ids": ["85123A"], "horizon": 7}
)
forecasts = response.json()

# Get inventory recommendation
response = requests.post(
    "http://localhost:8000/api/v1/inventory/optimize",
    json={"product_ids": ["85123A"]}
)
recommendations = response.json()
```

## 🐳 Docker Commands

```bash
# Start all services
docker-compose up -d

# Stop all services
docker-compose down

# View logs
docker-compose logs -f

# Rebuild services
docker-compose build
docker-compose up -d

# Check status
docker-compose ps
```

## ☸️ Kubernetes Deployment

```bash
# Deploy to staging
kubectl apply -k k8s/staging/

# Deploy to production
kubectl apply -k k8s/production/

# Check status
kubectl get pods -n production
```

## 📈 Performance

**Dataset**: UCI Online Retail (~400K transactions, ~4K products)

**Model**:
- Validation MAE: ~20.5 units
- Validation sMAPE: ~35%
- Products covered: 2,100+
- Training time: ~3-5 minutes

**Pipeline**:
- End-to-end runtime: ~10-15 minutes
- Forecasts generated: 15K+ records
- Inventory recommendations: 2.1K+ products

## 🔄 CI/CD

GitHub Actions workflows:
- **CI**: Lint, test, build, security scan
- **CD**: Deploy to staging/production
- **Model Training**: Weekly automated retraining
- **Data Validation**: Daily quality checks

## 📚 Documentation

- **README.md**: This file - project overview and quickstart
- **QUICKSTART.md**: 5-minute local setup guide
- **E2E_SETUP.md**: Complete deployment guide with K8s
- **API_DOCUMENTATION.md**: REST API reference
- **DEPLOYMENT.md**: Deployment quickstart

## 🐛 Troubleshooting

**Services not starting?**
```bash
docker-compose logs SERVICE_NAME
docker-compose restart SERVICE_NAME
```

**Airflow DB not initialized?**
```bash
docker-compose up airflow-init
docker-compose restart airflow-webserver airflow-scheduler
```

**Pipeline fails?**
- Check data file exists: `data/raw/Online Retail.xlsx`
- View task logs in Airflow UI
- Check MLflow for experiment errors

## 🤝 Contributing

This is a portfolio project. For production use:
- Add authentication/authorization
- Implement proper monitoring
- Setup backup strategies
- Configure alerting
- Add more comprehensive tests

## 📄 License

MIT License - Free for educational and commercial use

Dataset: [UCI Online Retail](https://archive.ics.uci.edu/ml/datasets/online+retail) (CC BY 4.0)

## 👤 Author

Built to demonstrate MLOps and ML Engineering skills for FAANG-level positions.

**Skills Demonstrated**:
- End-to-end ML pipeline development
- Microservices architecture
- Container orchestration
- Experiment tracking
- CI/CD automation
- Cloud-native deployment
- API development
- Dashboard creation
- Software testing
- Technical documentation

---

**🌟 Star this repo if you find it useful!**

For questions or collaboration: [Create an issue](https://github.com/YOUR_USERNAME/demand-forecasting/issues)
