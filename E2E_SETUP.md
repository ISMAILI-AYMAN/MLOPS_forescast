# End-to-End MLOps Setup Guide

Complete guide for deploying the demand forecasting platform with full MLOps infrastructure.

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                      GitHub Actions CI/CD                        │
│  ├─ Lint & Test    ├─ Build Docker    ├─ Deploy K8s            │
└─────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Kubernetes Cluster                            │
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │   FastAPI    │  │  Streamlit   │  │   MLflow     │         │
│  │   Service    │  │  Dashboard   │  │   Tracking   │         │
│  │  (3 pods)    │  │  (2 pods)    │  │  (1 pod)     │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
│                                                                  │
│  ┌──────────────────────────────────────────────────────┐      │
│  │            Airflow (Scheduler + Webserver)            │      │
│  │         Daily Pipeline Orchestration                  │      │
│  └──────────────────────────────────────────────────────┘      │
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │ PostgreSQL   │  │    Redis     │  │  Persistent  │         │
│  │  Database    │  │    Cache     │  │   Storage    │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└─────────────────────────────────────────────────────────────────┘
```

## 📋 Prerequisites

### Required Tools
- Docker Desktop or Docker Engine (v20+)
- docker-compose (v2+)
- kubectl (v1.27+)
- Kubernetes cluster (EKS, GKE, AKS, or local Minikube)
- Helm (v3+)
- GitHub account
- Git

### Optional Tools
- k9s (Kubernetes CLI management)
- kubectx/kubens (context switching)
- Terraform (infrastructure as code)

## 🚀 Quick Start (Local Development)

### 1. Clone Repository

```bash
git clone https://github.com/YOUR_ORG/demand-forecasting.git
cd demand-forecasting
```

### 2. Setup Environment Variables

```bash
cp .env.example .env
# Edit .env with your configuration
```

### 3. Start Services with Docker Compose

```bash
# Pull/build all images
docker-compose build

# Start all services
docker-compose up -d

# Check status
docker-compose ps
```

### 4. Access Services

- **Airflow UI**: http://localhost:8080 (admin/admin)
- **MLflow UI**: http://localhost:5000
- **FastAPI Docs**: http://localhost:8000/docs
- **Streamlit Dashboard**: http://localhost:8501

### 5. Run Initial Pipeline

```bash
# Trigger Airflow DAG
docker-compose exec airflow-webserver airflow dags trigger demand_forecast_pipeline

# Or use the UI at http://localhost:8080
```

## 🐳 Docker Deployment

### Build Images

```bash
# Build API
docker build --target api -t demand-forecast-api:latest .

# Build Dashboard
docker build --target dashboard -t demand-forecast-dashboard:latest .

# Build Airflow worker
docker build --target airflow -t demand-forecast-airflow:latest .
```

### Run Containers

```bash
# Start full stack
docker-compose up -d

# View logs
docker-compose logs -f api
docker-compose logs -f dashboard

# Stop services
docker-compose down
```

## ☸️ Kubernetes Deployment

### Prerequisites

1. **Kubernetes Cluster**: Running EKS, GKE, AKS, or Minikube
2. **kubectl**: Configured to access your cluster
3. **Container Registry**: GitHub Container Registry (GHCR), ECR, GCR, or Docker Hub

### Step 1: Setup Namespace

```bash
# Create namespaces
kubectl create namespace staging
kubectl create namespace production
```

### Step 2: Configure Secrets

```bash
# Create secrets for container registry
kubectl create secret docker-registry ghcr-secret \
  --docker-server=ghcr.io \
  --docker-username=YOUR_GITHUB_USERNAME \
  --docker-password=YOUR_GITHUB_TOKEN \
  -n staging

kubectl create secret docker-registry ghcr-secret \
  --docker-server=ghcr.io \
  --docker-username=YOUR_GITHUB_USERNAME \
  --docker-password=YOUR_GITHUB_TOKEN \
  -n production
```

### Step 3: Deploy to Staging

```bash
# Apply staging configuration
kubectl apply -k k8s/staging/

# Check deployment status
kubectl get pods -n staging
kubectl get services -n staging

# View logs
kubectl logs -f deployment/forecast-api -n staging
```

### Step 4: Deploy to Production

```bash
# Apply production configuration
kubectl apply -k k8s/production/

# Check deployment
kubectl get pods -n production
kubectl get ingress -n production
```

### Step 5: Verify Deployment

```bash
# Check API health
kubectl port-forward -n production service/forecast-api-service 8000:80
curl http://localhost:8000/health

# Check dashboard
kubectl port-forward -n production service/forecast-dashboard-service 8501:80
```

## 🔄 CI/CD Pipeline

### GitHub Actions Workflows

The project includes 4 automated workflows:

#### 1. **CI Pipeline** (`.github/workflows/ci.yml`)
- Triggers on: Push to main/develop, PRs
- Actions:
  - Lint code with flake8
  - Format check with Black
  - Run pytest suite
  - Upload coverage to Codecov
  - Build Docker images
  - Security scan with Trivy

#### 2. **CD Pipeline** (`.github/workflows/cd.yml`)
- Triggers on: Push to main, version tags
- Actions:
  - Build and push Docker images to GHCR
  - Deploy to staging (on main push)
  - Deploy to production (on version tag)
  - Run smoke tests
  - Create GitHub release

#### 3. **Model Training** (`.github/workflows/model-training.yml`)
- Triggers on: Weekly schedule, manual dispatch
- Actions:
  - Download dataset
  - Run full data pipeline
  - Train model with MLflow tracking
  - Upload model artifact
  - Generate forecasts and inventory recommendations

#### 4. **Data Validation** (`.github/workflows/data-validation.yml`)
- Triggers on: Daily schedule, manual dispatch
- Actions:
  - Run data quality checks
  - Upload validation report

### Setup GitHub Secrets

Required secrets in GitHub repository settings:

```
GHCR_TOKEN                    # GitHub token for container registry
KUBE_CONFIG_STAGING           # Kubeconfig for staging cluster
KUBE_CONFIG_PROD              # Kubeconfig for production cluster
MLFLOW_TRACKING_URI           # MLflow tracking server URL
MLFLOW_USERNAME               # MLflow username
MLFLOW_PASSWORD               # MLflow password
CODECOV_TOKEN                 # Codecov upload token (optional)
```

### Trigger Workflows

```bash
# Manual trigger for model training
gh workflow run model-training.yml

# Manual trigger for data validation
gh workflow run data-validation.yml

# View workflow status
gh run list

# View logs
gh run view <RUN_ID> --log
```

## 📊 MLflow Integration

### Setup MLflow Tracking

```bash
# Set tracking URI
export MLFLOW_TRACKING_URI=http://localhost:5000

# Run training with MLflow
python -m src.models.train_mlflow \
  --in data/processed/features.parquet \
  --artifact models/artifacts/hgbr.pkl
```

### View Experiments

1. Open MLflow UI: http://localhost:5000
2. Navigate to "demand_forecasting" experiment
3. Compare runs, view metrics, download artifacts

### Register Models

```python
import mlflow

# Register model
mlflow.register_model(
    model_uri="runs:/RUN_ID/model",
    name="demand_forecasting_model"
)

# Transition to production
client = mlflow.tracking.MlflowClient()
client.transition_model_version_stage(
    name="demand_forecasting_model",
    version=1,
    stage="Production"
)
```

## 🌊 Airflow Orchestration

### Access Airflow

- **Local**: http://localhost:8080
- **K8s**: `kubectl port-forward -n production service/airflow-webserver 8080:8080`

### Available DAGs

1. **demand_forecast_pipeline**: Daily full pipeline
   - Schedule: Daily at 2 AM
   - Steps: Ingest → Features → Train → Forecast → Inventory

2. **retrain_model_weekly**: Weekly model retraining
   - Schedule: Sunday at 3 AM
   - Steps: Features → Train → Forecast

### Trigger DAG Manually

```bash
# Via CLI
airflow dags trigger demand_forecast_pipeline

# Via API
curl -X POST http://localhost:8080/api/v1/dags/demand_forecast_pipeline/dagRuns \
  -H "Content-Type: application/json" \
  -d '{"conf":{}}'
```

## 🔍 Monitoring & Logging

### Prometheus Metrics

The API exposes Prometheus metrics at `/metrics`:

```bash
curl http://localhost:8000/metrics
```

Metrics include:
- Request count by endpoint
- Request latency histograms
- Error rates
- Model prediction distribution

### Structured Logging

All services use JSON structured logging:

```python
from src.monitoring.logger import setup_logging

logger = setup_logging(log_level=logging.INFO)
logger.info("Message", extra={"request_id": "123", "user_id": "456"})
```

### Model Monitoring

```python
from src.monitoring.model_monitor import ModelMonitor

# Initialize monitor
monitor = ModelMonitor(reference_data=train_df)

# Detect drift
drift_report = monitor.detect_data_drift(current_data=prod_df)

# Monitor predictions
metrics = monitor.monitor_predictions(predictions, actuals)

# Check health
is_healthy, message = monitor.check_model_health(
    metrics,
    thresholds={'max_mae': 20, 'max_mape': 50}
)
```

## 🧪 Testing

### Run Tests Locally

```bash
# All tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=src --cov-report=html

# Specific test file
pytest tests/test_features.py -v

# Integration tests only
pytest tests/ -v -m integration
```

### Run Tests in Docker

```bash
docker-compose exec api pytest tests/ -v
```

## 📈 Scaling

### Horizontal Pod Autoscaling

```bash
# Check HPA status
kubectl get hpa -n production

# View autoscaling events
kubectl describe hpa forecast-api-hpa -n production
```

### Manual Scaling

```bash
# Scale API
kubectl scale deployment forecast-api --replicas=5 -n production

# Scale Dashboard
kubectl scale deployment forecast-dashboard --replicas=3 -n production
```

## 🔒 Security

### HTTPS/TLS

TLS is configured via Ingress with Let's Encrypt:

```yaml
# k8s/base/ingress.yaml
annotations:
  cert-manager.io/cluster-issuer: letsencrypt-prod
```

### Network Policies

```bash
# Apply network policies
kubectl apply -f k8s/base/network-policies.yaml
```

### Secrets Management

Use Kubernetes secrets or external secret managers (AWS Secrets Manager, HashiCorp Vault):

```bash
# Create secret
kubectl create secret generic db-credentials \
  --from-literal=username=admin \
  --from-literal=password=secret \
  -n production
```

## 🐛 Troubleshooting

### Common Issues

**1. Pods not starting**
```bash
kubectl describe pod POD_NAME -n NAMESPACE
kubectl logs POD_NAME -n NAMESPACE
```

**2. Service not accessible**
```bash
kubectl get svc -n NAMESPACE
kubectl get endpoints -n NAMESPACE
```

**3. Image pull errors**
```bash
kubectl get events -n NAMESPACE
# Check imagePullSecrets configuration
```

**4. MLflow connection issues**
```bash
# Check MLflow service
kubectl get svc mlflow-service -n NAMESPACE

# Test connectivity
kubectl run -it --rm debug --image=curlimages/curl --restart=Never -- \
  curl http://mlflow-service:5000
```

### Debug Commands

```bash
# Get all resources
kubectl get all -n production

# Check logs from all API pods
kubectl logs -l app=forecast-api -n production --tail=100

# Execute command in pod
kubectl exec -it POD_NAME -n production -- /bin/bash

# Port forward for debugging
kubectl port-forward POD_NAME 8000:8000 -n production
```

## 📚 Additional Resources

- [Kubernetes Documentation](https://kubernetes.io/docs/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [MLflow Documentation](https://mlflow.org/docs/latest/index.html)
- [Airflow Documentation](https://airflow.apache.org/docs/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)

## 🎓 Next Steps

1. **Configure CI/CD**: Setup GitHub secrets and workflows
2. **Deploy to Cloud**: Choose EKS, GKE, or AKS
3. **Setup Monitoring**: Integrate Prometheus + Grafana
4. **Configure Alerts**: Setup PagerDuty/Slack notifications
5. **Implement A/B Testing**: Deploy shadow models
6. **Add Authentication**: Implement OAuth2/JWT

---

**Production Checklist**:
- [ ] SSL/TLS certificates configured
- [ ] Database backups automated
- [ ] Monitoring dashboards created
- [ ] Alerting rules defined
- [ ] Disaster recovery plan documented
- [ ] Load testing completed
- [ ] Security audit performed
- [ ] Documentation reviewed

For questions or issues, please open a GitHub issue or contact the MLOps team.

