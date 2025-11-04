# Deployment Guide

Quick reference for deploying the demand forecasting platform.

## 🚀 Deployment Options

### 1. Local Development
```bash
# Using Docker Compose
docker-compose up -d

# Using Make
make dev
```

### 2. Kubernetes Staging
```bash
# Deploy to staging
kubectl apply -k k8s/staging/

# Or using Make
make k8s-deploy-staging

# Check status
kubectl get pods -n staging
```

### 3. Kubernetes Production
```bash
# Deploy to production
kubectl apply -k k8s/production/

# Or using Make
make k8s-deploy-prod

# Verify deployment
kubectl rollout status deployment/forecast-api -n production
```

### 4. GitHub Actions CI/CD
```bash
# Tag a release for production deployment
git tag -a v1.0.0 -m "Release v1.0.0"
git push origin v1.0.0

# This triggers:
# - CI tests
# - Docker build
# - Staging deployment
# - Production deployment (for tags)
```

## 📦 Pre-Deployment Checklist

- [ ] All tests passing
- [ ] Docker images built successfully
- [ ] Environment variables configured
- [ ] Secrets created in target environment
- [ ] Database migrations applied
- [ ] Model artifacts available
- [ ] Monitoring configured
- [ ] Backup strategy in place

## 🔐 Required Secrets

### GitHub Secrets
```
GHCR_TOKEN
KUBE_CONFIG_STAGING
KUBE_CONFIG_PROD
MLFLOW_TRACKING_URI
MLFLOW_USERNAME
MLFLOW_PASSWORD
```

### Kubernetes Secrets
```bash
# Container registry
kubectl create secret docker-registry ghcr-secret \
  --docker-server=ghcr.io \
  --docker-username=USER \
  --docker-password=TOKEN \
  -n production

# Database credentials
kubectl create secret generic db-credentials \
  --from-literal=username=USER \
  --from-literal=password=PASS \
  -n production
```

## 🌐 Service Endpoints

### Staging
- API: https://api-staging.example.com
- Dashboard: https://dashboard-staging.example.com
- MLflow: https://mlflow-staging.example.com
- Airflow: https://airflow-staging.example.com

### Production
- API: https://api.example.com
- Dashboard: https://dashboard.example.com
- MLflow: https://mlflow.example.com
- Airflow: https://airflow.example.com

## 🔄 Rolling Updates

```bash
# Update API image
kubectl set image deployment/forecast-api \
  api=ghcr.io/YOUR_ORG/demand-forecast-api:v1.1.0 \
  -n production

# Monitor rollout
kubectl rollout status deployment/forecast-api -n production

# Rollback if needed
kubectl rollout undo deployment/forecast-api -n production
```

## 📊 Health Checks

```bash
# API health
curl https://api.example.com/health

# Dashboard (check HTTP 200)
curl -I https://dashboard.example.com

# MLflow
curl https://mlflow.example.com/health
```

## 🐛 Troubleshooting

### Check Logs
```bash
kubectl logs -f deployment/forecast-api -n production
kubectl logs -f deployment/forecast-dashboard -n production
```

### Check Events
```bash
kubectl get events -n production --sort-by='.lastTimestamp'
```

### Debug Pod
```bash
kubectl exec -it POD_NAME -n production -- /bin/bash
```

## 📈 Monitoring

### Prometheus Metrics
```
http://api.example.com/metrics
```

### Grafana Dashboard
```
https://grafana.example.com/d/forecast
```

## 🔄 Backup & Recovery

### Backup Model Artifacts
```bash
kubectl exec -it POD_NAME -n production -- \
  tar -czf /tmp/models-backup.tar.gz /app/models

kubectl cp POD_NAME:/tmp/models-backup.tar.gz ./models-backup.tar.gz -n production
```

### Restore from Backup
```bash
kubectl cp ./models-backup.tar.gz POD_NAME:/tmp/ -n production

kubectl exec -it POD_NAME -n production -- \
  tar -xzf /tmp/models-backup.tar.gz -C /
```

## 📞 Support

For deployment issues:
1. Check logs using commands above
2. Review E2E_SETUP.md
3. Contact DevOps team
4. Open GitHub issue

---

Last updated: 2025-11-01

