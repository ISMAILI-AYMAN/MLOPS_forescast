"""Pydantic schemas for API requests and responses"""
from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict
from datetime import datetime, date


class ForecastRequest(BaseModel):
    """Request schema for forecast endpoint"""
    product_ids: List[str] = Field(..., description="List of product IDs to forecast", min_items=1, max_items=100)
    horizon: int = Field(7, description="Forecast horizon in days", ge=1, le=30)
    
    @validator('product_ids')
    def validate_product_ids(cls, v):
        if not v:
            raise ValueError("At least one product ID is required")
        return v


class ForecastResponse(BaseModel):
    """Response schema for forecast endpoint"""
    product_id: str
    forecasts: List[Dict[str, float]]  # [{date: YYYY-MM-DD, forecast: value}]
    metadata: Dict[str, float]  # mean, std, total


class InventoryRequest(BaseModel):
    """Request schema for inventory optimization"""
    product_ids: List[str] = Field(..., description="List of product IDs")
    lead_time_days: Optional[int] = Field(7, description="Lead time in days", ge=1, le=60)
    service_level: Optional[float] = Field(0.95, description="Target service level", ge=0.5, le=0.99)
    on_hand_inventory: Optional[Dict[str, float]] = Field(None, description="Current on-hand inventory by product")


class InventoryResponse(BaseModel):
    """Response schema for inventory recommendations"""
    product_id: str
    reorder_point: float
    safety_stock: float
    suggested_order_qty: float
    expected_demand_7d: float
    expected_demand_30d: float


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    timestamp: datetime
    version: str
    model_loaded: bool
    mlflow_connected: bool


class BatchForecastRequest(BaseModel):
    """Request for batch forecasting"""
    products: Optional[List[str]] = Field(None, description="Product IDs (None = all)")
    horizon: int = Field(7, ge=1, le=30)
    

class ErrorResponse(BaseModel):
    """Error response schema"""
    detail: str
    timestamp: datetime
    path: Optional[str] = None

