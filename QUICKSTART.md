# Quick Start Guide

Get the platform running in 10 minutes!

## 📋 Prerequisites

- Docker Desktop (6GB RAM minimum)
- Internet connection

## 🚀 Step-by-Step

### 1. Download Dataset

```bash
# Create data directory
mkdir -p data/raw

# Download UCI dataset
wget -O "data/raw/Online Retail.xlsx" \
  "http://archive.ics.uci.edu/ml/machine-learning-databases/00352/Online%20Retail.xlsx"

# Or Windows PowerShell:
New-Item -ItemType Directory -Force -Path data\raw
Invoke-WebRequest -Uri "http://archive.ics.uci.edu/ml/machine-learning-databases/00352/Online%20Retail.xlsx" -OutFile "data\raw\Online Retail.xlsx"
```

### 2. Start Services

```bash
# Start all 7 microservices
docker-compose up -d

# Wait 2-3 minutes for initialization
# Monitor startup
docker-compose logs -f
```

Press Ctrl+C to stop viewing logs (services keep running).

### 3. Access Services

Open these URLs in your browser:

- **Airflow**: http://localhost:8080
  - Username: `admin`
  - Password: `admin`
  
- **MLflow**: http://localhost:5000

- **API Documentation**: http://localhost:8000/docs

- **Dashboard**: http://localhost:8501

### 4. Run the Pipeline

**In Airflow UI** (http://localhost:8080):
1. Find `demand_forecast_pipeline` DAG
2. Toggle the switch to **Enable** it
3. Click the ▶️ **Play button** to trigger
4. Watch the 8 tasks execute in sequence

**Expected runtime**: 10-15 minutes for first run

### 5. View Results

**MLflow** (http://localhost:5000):
- Click "Experiments" → "demand_forecasting"
- View training metrics (MAE ~20.5)
- See parameters logged

**Dashboard** (http://localhost:8501):
- Select a product from dropdown
- View historical demand + 7-day forecast
- Check inventory recommendations

**API** (http://localhost:8000/docs):
- Try the `/api/v1/forecast/` endpoint
- Click "Try it out"
- Enter product IDs, click Execute

## 📊 What You'll Get

After pipeline completes:
- ✅ ~2,100 products with forecasts
- ✅ 15,000+ forecast records (7 days per product)
- ✅ Model trained (MAE ~20.5)
- ✅ Inventory recommendations computed
- ✅ All data in MLflow experiments

## 🛠️ Common Commands

```bash
# Check status
docker-compose ps

# View logs
docker-compose logs SERVICE_NAME

# Restart a service
docker-compose restart SERVICE_NAME

# Stop everything
docker-compose down

# Stop and remove data
docker-compose down -v
```

## 🐛 Troubleshooting

**Airflow not loading?**
- Wait 3-5 minutes after `docker-compose up`
- Check: `docker-compose logs airflow-webserver`

**"Dataset not found" in pipeline?**
- Ensure `data/raw/Online Retail.xlsx` exists
- Check file size is ~20MB

**Dashboard shows "Data file not found"?**
- Run the Airflow pipeline first
- Check files in `data/processed/`

**Out of memory?**
- Docker Desktop → Settings → Resources → Memory → 6GB

## 📖 Next Steps

- Read [E2E_SETUP.md](E2E_SETUP.md) for Kubernetes deployment
- Check [API_DOCUMENTATION.md](API_DOCUMENTATION.md) for API details
- See [DEPLOYMENT.md](DEPLOYMENT.md) for production deployment
- Use `Makefile` for convenient commands

## 🎓 What This Demonstrates

✅ End-to-end ML pipeline  
✅ Microservices architecture  
✅ Container orchestration  
✅ Experiment tracking  
✅ API development  
✅ Dashboard visualization  
✅ Production-ready MLOps  

---

**Total setup time: ~10-15 minutes** (mostly waiting for Docker)

For detailed documentation, see [README.md](README.md)
