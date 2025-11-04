"""Prepare per-product daily demand time series"""
import argparse
import pandas as pd
from pathlib import Path
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def aggregate_daily_demand(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate transactions to daily demand per product
    
    Args:
        df: Cleaned transaction data with InvoiceDate, StockCode, Quantity
        
    Returns:
        DataFrame with date, StockCode, demand columns
    """
    logger.info("Aggregating to daily demand per product")
    
    # Extract date from InvoiceDate
    df['date'] = df['InvoiceDate'].dt.date
    
    # Aggregate daily demand
    daily = df.groupby(['date', 'StockCode']).agg({
        'Quantity': 'sum',
        'Revenue': 'sum'
    }).reset_index()
    
    daily.columns = ['date', 'StockCode', 'demand', 'revenue']
    
    # Convert date to datetime for easier manipulation
    daily['date'] = pd.to_datetime(daily['date'])
    
    logger.info(f"Created {len(daily):,} daily product demand records")
    logger.info(f"Date range: {daily['date'].min()} to {daily['date'].max()}")
    logger.info(f"Unique products: {daily['StockCode'].nunique():,}")
    
    # Get product statistics
    product_stats = daily.groupby('StockCode').agg({
        'demand': ['sum', 'mean', 'std'],
        'date': 'count'
    }).reset_index()
    product_stats.columns = ['StockCode', 'total_demand', 'mean_demand', 'std_demand', 'num_days']
    
    logger.info(f"Average days per product: {product_stats['num_days'].mean():.1f}")
    logger.info(f"Products with >28 days: {(product_stats['num_days'] > 28).sum():,}")
    
    return daily


def main():
    parser = argparse.ArgumentParser(description='Prepare daily demand time series')
    parser.add_argument('--in', dest='input', type=str, required=True, help='Path to input parquet file')
    parser.add_argument('--out', type=str, required=True, help='Path to output parquet file')
    
    args = parser.parse_args()
    
    # Load data
    logger.info(f"Loading data from {args.input}")
    df = pd.read_parquet(args.input)
    
    # Aggregate
    daily = aggregate_daily_demand(df)
    
    # Save
    output_path = Path(args.out)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    daily.to_parquet(args.out, index=False)
    logger.info(f"Saved daily demand data to {args.out}")


if __name__ == '__main__':
    main()

