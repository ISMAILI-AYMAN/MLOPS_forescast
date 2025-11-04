"""Forecast endpoints"""
from fastapi import APIRouter, HTTPException, status
from typing import List
import pandas as pd
import joblib
import numpy as np
from pathlib import Path
import logging

from api.models.schemas import ForecastRequest, ForecastResponse, BatchForecastRequest

router = APIRouter()
logger = logging.getLogger(__name__)

# Global model cache
_model_bundle = None


def load_model():
    """Load model bundle from disk"""
    global _model_bundle
    if _model_bundle is None:
        model_path = Path("models/artifacts/hgbr.pkl")
        if not model_path.exists():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Model not available"
            )
        _model_bundle = joblib.load(model_path)
        logger.info("Model loaded successfully")
    return _model_bundle


@router.post("/", response_model=List[ForecastResponse])
async def generate_forecast(request: ForecastRequest):
    """Generate demand forecasts for specified products
    
    Args:
        request: ForecastRequest with product IDs and horizon
        
    Returns:
        List of forecast responses
    """
    try:
        # Load model
        model_bundle = load_model()
        model = model_bundle['model']
        le = model_bundle['label_encoder']
        feature_cols = model_bundle['feature_cols']
        
        # Load latest features
        features_path = Path("data/processed/features.parquet")
        if not features_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Feature data not found"
            )
        
        df = pd.read_parquet(features_path)
        
        # Filter for requested products
        df_filtered = df[df['StockCode'].isin(request.product_ids)].copy()
        
        if len(df_filtered) == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No data found for specified products"
            )
        
        # Encode products
        df_filtered['product_encoded'] = df_filtered['StockCode'].apply(
            lambda x: le.transform([x])[0] if x in le.classes_ else -1
        )
        df_filtered = df_filtered[df_filtered['product_encoded'] != -1]
        
        # Get latest record per product
        latest_records = df_filtered.sort_values('date').groupby('StockCode').tail(1)
        
        # Generate forecasts
        responses = []
        for _, row in latest_records.iterrows():
            product_id = row['StockCode']
            X = row[feature_cols].values.reshape(1, -1)
            
            # Predict
            base_forecast = max(0, model.predict(X)[0])
            
            # Create multi-day forecasts (naive extension)
            forecasts = []
            for h in range(1, request.horizon + 1):
                forecast_date = pd.to_datetime(row['date']) + pd.Timedelta(days=h)
                forecasts.append({
                    "date": forecast_date.strftime("%Y-%m-%d"),
                    "forecast": float(base_forecast)
                })
            
            # Calculate metadata
            metadata = {
                "mean": float(base_forecast),
                "std": float(row.get('demand_rollstd_7', 0)),
                "total": float(base_forecast * request.horizon)
            }
            
            responses.append(ForecastResponse(
                product_id=product_id,
                forecasts=forecasts,
                metadata=metadata
            ))
        
        logger.info(f"Generated forecasts for {len(responses)} products")
        return responses
        
    except Exception as e:
        logger.error(f"Error generating forecast: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/batch")
async def batch_forecast(request: BatchForecastRequest):
    """Generate forecasts for all or multiple products"""
    try:
        # Load features
        features_path = Path("data/processed/features.parquet")
        if not features_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Feature data not found"
            )
        
        df = pd.read_parquet(features_path)
        
        # Get product list
        if request.products:
            product_ids = request.products
        else:
            product_ids = df['StockCode'].unique().tolist()[:100]  # Limit to 100
        
        # Call standard forecast endpoint
        forecast_req = ForecastRequest(
            product_ids=product_ids,
            horizon=request.horizon
        )
        
        return await generate_forecast(forecast_req)
        
    except Exception as e:
        logger.error(f"Error in batch forecast: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/products")
async def list_products():
    """List available products"""
    try:
        features_path = Path("data/processed/features.parquet")
        if not features_path.exists():
            return {"products": [], "count": 0}
        
        df = pd.read_parquet(features_path)
        products = df['StockCode'].unique().tolist()
        
        return {
            "products": products[:1000],  # Limit response size
            "count": len(products)
        }
        
    except Exception as e:
        logger.error(f"Error listing products: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

