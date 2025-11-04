"""Evaluation metrics for demand forecasting"""
import numpy as np
import pandas as pd
from typing import Tuple


def mean_absolute_error(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Calculate Mean Absolute Error
    
    Args:
        y_true: True values
        y_pred: Predicted values
        
    Returns:
        MAE value
    """
    return np.mean(np.abs(y_true - y_pred))


def symmetric_mean_absolute_percentage_error(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Calculate Symmetric Mean Absolute Percentage Error (sMAPE)
    
    Args:
        y_true: True values
        y_pred: Predicted values
        
    Returns:
        sMAPE value (as percentage)
    """
    denominator = (np.abs(y_true) + np.abs(y_pred)) / 2
    # Avoid division by zero
    mask = denominator != 0
    smape = np.mean(np.abs(y_true[mask] - y_pred[mask]) / denominator[mask]) * 100
    return smape


def evaluate_forecast(y_true: np.ndarray, y_pred: np.ndarray, 
                     product_ids: np.ndarray = None) -> dict:
    """Evaluate forecast with multiple metrics
    
    Args:
        y_true: True values
        y_pred: Predicted values
        product_ids: Optional product identifiers for per-product metrics
        
    Returns:
        Dictionary of metrics
    """
    metrics = {
        'mae': mean_absolute_error(y_true, y_pred),
        'smape': symmetric_mean_absolute_percentage_error(y_true, y_pred),
        'rmse': np.sqrt(np.mean((y_true - y_pred) ** 2)),
        'mape': np.mean(np.abs((y_true - y_pred) / (y_true + 1e-8))) * 100  # Add small epsilon
    }
    
    # Per-product metrics if product_ids provided
    if product_ids is not None:
        df = pd.DataFrame({
            'product': product_ids,
            'y_true': y_true,
            'y_pred': y_pred
        })
        
        # Calculate per-product MAE
        product_mae = df.groupby('product').apply(
            lambda x: mean_absolute_error(x['y_true'].values, x['y_pred'].values)
        )
        
        # Get deciles
        deciles = product_mae.quantile([0.1, 0.25, 0.5, 0.75, 0.9])
        metrics['mae_deciles'] = deciles.to_dict()
    
    return metrics


def print_metrics(metrics: dict, prefix: str = ""):
    """Pretty print metrics
    
    Args:
        metrics: Dictionary of metrics
        prefix: Optional prefix for printing (e.g., "Train" or "Val")
    """
    print(f"\n{prefix} Metrics:")
    print(f"  MAE:   {metrics['mae']:.3f}")
    print(f"  RMSE:  {metrics['rmse']:.3f}")
    print(f"  sMAPE: {metrics['smape']:.2f}%")
    print(f"  MAPE:  {metrics['mape']:.2f}%")
    
    if 'mae_deciles' in metrics:
        print(f"\n  MAE Deciles:")
        for q, val in metrics['mae_deciles'].items():
            print(f"    {q}: {val:.3f}")

