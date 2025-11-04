"""Health check endpoints"""
from fastapi import APIRouter
from datetime import datetime
import os
from pathlib import Path

from api.models.schemas import HealthResponse

router = APIRouter()


@router.get("/", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    model_path = Path("models/artifacts/hgbr.pkl")
    model_loaded = model_path.exists()
    
    # Check MLflow connection
    mlflow_uri = os.getenv("MLFLOW_TRACKING_URI", "")
    mlflow_connected = bool(mlflow_uri)
    
    return HealthResponse(
        status="healthy" if model_loaded else "degraded",
        timestamp=datetime.utcnow(),
        version="1.0.0",
        model_loaded=model_loaded,
        mlflow_connected=mlflow_connected
    )


@router.get("/ready")
async def readiness_check():
    """Kubernetes readiness probe"""
    model_path = Path("models/artifacts/hgbr.pkl")
    if not model_path.exists():
        return {"ready": False, "reason": "Model not loaded"}
    return {"ready": True}


@router.get("/live")
async def liveness_check():
    """Kubernetes liveness probe"""
    return {"alive": True}

