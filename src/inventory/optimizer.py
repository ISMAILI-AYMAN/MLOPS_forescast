"""Inventory optimization: compute reorder points and safety stock"""
import argparse
import pandas as pd
import numpy as np
from pathlib import Path
import logging
import sys
sys.path.append(str(Path(__file__).parent.parent.parent))
from src.utils.io import load_config

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def compute_safety_stock(demand_std: float, lead_time: int, service_level: float, 
                        z_scores: dict) -> float:
    """Compute safety stock based on demand variability
    
    Safety Stock = z * demand_std * sqrt(lead_time)
    
    Args:
        demand_std: Standard deviation of demand
        lead_time: Lead time in days
        service_level: Target service level (e.g., 0.95)
        z_scores: Dictionary mapping service levels to z-scores
        
    Returns:
        Safety stock quantity
    """
    z = z_scores.get(service_level, 1.65)  # Default to 0.95
    safety_stock = z * demand_std * np.sqrt(lead_time)
    return safety_stock


def compute_reorder_point(mean_demand: float, demand_std: float, lead_time: int, 
                         service_level: float, z_scores: dict) -> float:
    """Compute reorder point
    
    Reorder Point = (mean_demand * lead_time) + safety_stock
    
    Args:
        mean_demand: Mean daily demand
        demand_std: Standard deviation of demand
        lead_time: Lead time in days
        service_level: Target service level
        z_scores: Dictionary mapping service levels to z-scores
        
    Returns:
        Reorder point quantity
    """
    demand_during_lead_time = mean_demand * lead_time
    safety_stock = compute_safety_stock(demand_std, lead_time, service_level, z_scores)
    reorder_point = demand_during_lead_time + safety_stock
    return reorder_point


def optimize_inventory(forecast_df: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Optimize inventory levels for all products
    
    Args:
        forecast_df: DataFrame with forecasts
        config: Configuration dictionary
        
    Returns:
        DataFrame with inventory recommendations
    """
    logger.info("Computing inventory optimization recommendations...")
    
    inventory_config = config['inventory']
    lead_time = inventory_config['lead_time_days']
    service_level = inventory_config['service_level']
    on_hand_default = inventory_config['on_hand_default']
    z_scores = inventory_config['z_scores']
    
    logger.info(f"Lead time: {lead_time} days")
    logger.info(f"Service level: {service_level}")
    
    # Aggregate forecasts by product
    product_forecasts = forecast_df.groupby('StockCode').agg({
        'forecast': ['mean', 'std', 'sum', 'count']
    }).reset_index()
    
    product_forecasts.columns = ['StockCode', 'mean_forecast', 'std_forecast', 'total_forecast', 'num_forecasts']
    
    # Compute inventory metrics
    product_forecasts['safety_stock'] = product_forecasts.apply(
        lambda row: compute_safety_stock(
            row['std_forecast'], lead_time, service_level, z_scores
        ), axis=1
    )
    
    product_forecasts['reorder_point'] = product_forecasts.apply(
        lambda row: compute_reorder_point(
            row['mean_forecast'], row['std_forecast'], lead_time, service_level, z_scores
        ), axis=1
    )
    
    # Compute order quantity (assuming on_hand = 0 for simplicity in MVP)
    product_forecasts['on_hand'] = on_hand_default
    product_forecasts['suggested_order_qty'] = (
        product_forecasts['reorder_point'] - product_forecasts['on_hand']
    ).clip(lower=0)
    
    # Add next N-day expected demand
    product_forecasts['expected_demand_7d'] = product_forecasts['mean_forecast'] * 7
    product_forecasts['expected_demand_14d'] = product_forecasts['mean_forecast'] * 14
    product_forecasts['expected_demand_30d'] = product_forecasts['mean_forecast'] * 30
    
    logger.info(f"Computed inventory recommendations for {len(product_forecasts):,} products")
    logger.info(f"Average reorder point: {product_forecasts['reorder_point'].mean():.2f}")
    logger.info(f"Average safety stock: {product_forecasts['safety_stock'].mean():.2f}")
    
    return product_forecasts


def main():
    parser = argparse.ArgumentParser(description='Optimize inventory levels')
    parser.add_argument('--forecast', type=str, required=True, help='Path to forecast parquet file')
    parser.add_argument('--out', type=str, required=True, help='Path to output inventory CSV')
    parser.add_argument('--config', type=str, default='configs/params.yaml', help='Path to config file')
    
    args = parser.parse_args()
    
    # Load config
    config = load_config(args.config)
    
    # Load forecasts
    logger.info(f"Loading forecasts from {args.forecast}")
    forecast_df = pd.read_parquet(args.forecast)
    logger.info(f"Loaded {len(forecast_df):,} forecast records")
    
    # Optimize inventory
    inventory_df = optimize_inventory(forecast_df, config)
    
    # Save
    output_path = Path(args.out)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    inventory_df.to_csv(args.out, index=False)
    logger.info(f"Saved inventory recommendations to {args.out}")
    
    # Display top 10 products by expected demand
    top_products = inventory_df.nlargest(10, 'expected_demand_7d')
    print("\nTop 10 Products by 7-day Expected Demand:")
    print(top_products[['StockCode', 'mean_forecast', 'reorder_point', 'safety_stock', 'expected_demand_7d']])


if __name__ == '__main__':
    main()

