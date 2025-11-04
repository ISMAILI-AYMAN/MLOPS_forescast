"""Build time-series features for demand forecasting"""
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


def create_time_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create time-based features
    
    Args:
        df: DataFrame with 'date' column
        
    Returns:
        DataFrame with additional time features
    """
    df = df.copy()
    df['day_of_week'] = df['date'].dt.dayofweek
    df['week_of_year'] = df['date'].dt.isocalendar().week
    df['month'] = df['date'].dt.month
    df['is_month_start'] = df['date'].dt.is_month_start.astype(int)
    df['is_month_end'] = df['date'].dt.is_month_end.astype(int)
    
    return df


def create_lag_features(df: pd.DataFrame, lags: list, target_col: str = 'demand') -> pd.DataFrame:
    """Create lag features for demand
    
    Args:
        df: DataFrame with StockCode and target column
        lags: List of lag values to create
        target_col: Name of target column
        
    Returns:
        DataFrame with lag features
    """
    df = df.copy()
    
    for lag in lags:
        df[f'{target_col}_lag_{lag}'] = df.groupby('StockCode')[target_col].shift(lag)
    
    return df


def create_rolling_features(df: pd.DataFrame, windows: list, target_col: str = 'demand',
                           agg_funcs: list = ['mean', 'std']) -> pd.DataFrame:
    """Create rolling window features
    
    Args:
        df: DataFrame with StockCode and target column
        windows: List of window sizes
        target_col: Name of target column
        agg_funcs: List of aggregation functions
        
    Returns:
        DataFrame with rolling features
    """
    df = df.copy()
    
    for window in windows:
        for func in agg_funcs:
            col_name = f'{target_col}_roll{func}_{window}'
            df[col_name] = df.groupby('StockCode')[target_col].transform(
                lambda x: x.shift(1).rolling(window=window, min_periods=1).agg(func)
            )
    
    return df


def create_target(df: pd.DataFrame, horizon: int = 1, target_col: str = 'demand') -> pd.DataFrame:
    """Create target variable (future demand)
    
    Args:
        df: DataFrame with StockCode and target column
        horizon: Forecast horizon (days ahead)
        target_col: Name of column to forecast
        
    Returns:
        DataFrame with target column
    """
    df = df.copy()
    df['target'] = df.groupby('StockCode')[target_col].shift(-horizon)
    return df


def filter_minimum_history(df: pd.DataFrame, min_days: int) -> pd.DataFrame:
    """Filter products with insufficient history
    
    Args:
        df: DataFrame with StockCode and date
        min_days: Minimum number of days required
        
    Returns:
        Filtered DataFrame
    """
    # Count days per product
    product_days = df.groupby('StockCode')['date'].nunique()
    valid_products = product_days[product_days >= min_days].index
    
    logger.info(f"Products with >={min_days} days: {len(valid_products):,} / {len(product_days):,}")
    
    df_filtered = df[df['StockCode'].isin(valid_products)].copy()
    return df_filtered


def build_features(df: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Build all features for demand forecasting
    
    Args:
        df: Daily demand DataFrame
        config: Configuration dictionary
        
    Returns:
        DataFrame with all features
    """
    logger.info("Building features...")
    
    # Sort by product and date
    df = df.sort_values(['StockCode', 'date']).reset_index(drop=True)
    
    # Create time features
    df = create_time_features(df)
    logger.info("Created time features")
    
    # Create lag features
    lags = config['features']['lags']
    df = create_lag_features(df, lags=lags, target_col='demand')
    logger.info(f"Created lag features: {lags}")
    
    # Create rolling features
    roll_mean = config['features']['roll_mean']
    roll_std = config['features']['roll_std']
    df = create_rolling_features(df, windows=roll_mean, target_col='demand', agg_funcs=['mean'])
    logger.info(f"Created rolling mean features: {roll_mean}")
    df = create_rolling_features(df, windows=roll_std, target_col='demand', agg_funcs=['std'])
    logger.info(f"Created rolling std features: {roll_std}")
    
    # Create target
    df = create_target(df, horizon=1, target_col='demand')
    logger.info("Created target variable (h=1)")
    
    # Filter products with minimum history
    min_days = config['data']['min_history_days']
    df = filter_minimum_history(df, min_days=min_days)
    
    # Drop rows with missing features or target
    initial_len = len(df)
    df = df.dropna()
    logger.info(f"Dropped {initial_len - len(df):,} rows with missing values")
    logger.info(f"Final dataset: {len(df):,} rows, {df['StockCode'].nunique():,} products")
    
    return df


def main():
    parser = argparse.ArgumentParser(description='Build features for demand forecasting')
    parser.add_argument('--in', dest='input', type=str, required=True, help='Path to input parquet file')
    parser.add_argument('--out', type=str, required=True, help='Path to output parquet file')
    parser.add_argument('--config', type=str, default='configs/params.yaml', help='Path to config file')
    
    args = parser.parse_args()
    
    # Load config
    config = load_config(args.config)
    
    # Load data
    logger.info(f"Loading data from {args.input}")
    df = pd.read_parquet(args.input)
    
    # Build features
    df_features = build_features(df, config)
    
    # Save
    output_path = Path(args.out)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df_features.to_parquet(args.out, index=False)
    logger.info(f"Saved features to {args.out}")
    
    # Log feature columns
    feature_cols = [col for col in df_features.columns if col not in ['date', 'StockCode', 'demand', 'revenue', 'target']]
    logger.info(f"Feature columns ({len(feature_cols)}): {feature_cols}")


if __name__ == '__main__':
    main()

