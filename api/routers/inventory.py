"""Inventory optimization endpoints"""
from fastapi import APIRouter, HTTPException, status
from typing import List
import pandas as pd
import numpy as np
from pathlib import Path
import logging
import sys
sys.path.append(str(Path(__file__).parent.parent.parent))

from src.utils.io import load_config
from api.models.schemas import InventoryRequest, InventoryResponse

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/optimize", response_model=List[InventoryResponse])
async def optimize_inventory(request: InventoryRequest):
    """Generate inventory optimization recommendations
    
    Args:
        request: InventoryRequest with product IDs and parameters
        
    Returns:
        List of inventory recommendations
    """
    try:
        # Load configuration
        config = load_config()
        
        # Use request params or defaults from config
        lead_time = request.lead_time_days or config['inventory']['lead_time_days']
        service_level = request.service_level or config['inventory']['service_level']
        z_scores = config['inventory']['z_scores']
        z = z_scores.get(service_level, 1.65)
        
        # Load forecast data
        forecast_path = Path("data/processed/forecast.parquet")
        if not forecast_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Forecast data not found. Run pipeline first."
            )
        
        df = pd.read_parquet(forecast_path)
        
        # Filter for requested products
        df_filtered = df[df['StockCode'].isin(request.product_ids)]
        
        if len(df_filtered) == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No forecast data for specified products"
            )
        
        # Calculate inventory metrics per product
        responses = []
        for product_id in request.product_ids:
            product_data = df_filtered[df_filtered['StockCode'] == product_id]
            
            if len(product_data) == 0:
                continue
            
            # Calculate statistics
            mean_forecast = product_data['forecast'].mean()
            std_forecast = product_data['forecast'].std()
            
            # Safety stock: z * σ * √lead_time
            safety_stock = z * std_forecast * np.sqrt(lead_time)
            
            # Reorder point
            reorder_point = (mean_forecast * lead_time) + safety_stock
            
            # On-hand inventory
            on_hand = 0
            if request.on_hand_inventory and product_id in request.on_hand_inventory:
                on_hand = request.on_hand_inventory[product_id]
            
            # Suggested order quantity
            suggested_order_qty = max(0, reorder_point - on_hand)
            
            # Expected demand
            expected_7d = mean_forecast * 7
            expected_30d = mean_forecast * 30
            
            responses.append(InventoryResponse(
                product_id=product_id,
                reorder_point=float(reorder_point),
                safety_stock=float(safety_stock),
                suggested_order_qty=float(suggested_order_qty),
                expected_demand_7d=float(expected_7d),
                expected_demand_30d=float(expected_30d)
            ))
        
        logger.info(f"Generated inventory recommendations for {len(responses)} products")
        return responses
        
    except Exception as e:
        logger.error(f"Error optimizing inventory: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/recommendations/{product_id}")
async def get_product_recommendation(product_id: str):
    """Get inventory recommendation for a single product"""
    request = InventoryRequest(product_ids=[product_id])
    results = await optimize_inventory(request)
    
    if not results:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No recommendation found for product {product_id}"
        )
    
    return results[0]

