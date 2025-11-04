"""Generate demand forecasts using trained model"""
import argparse
import pandas as pd
import numpy as np
from pathlib import Path
import logging
import joblib
import sys
sys.path.append(str(Path(__file__).parent.parent.parent))

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def generate_forecasts(df: pd.DataFrame, model_bundle: dict) -> pd.DataFrame:
    """Generate forecasts for all products
    
    Args:
        df: DataFrame with features
        model_bundle: Dictionary with model, encoder, and feature columns
        
    Returns:
        DataFrame with forecasts
    """
    model = model_bundle['model']
    le = model_bundle['label_encoder']
    feature_cols = model_bundle['feature_cols']
    
    logger.info("Generating forecasts...")
    
    # Encode products
    df = df.copy()
    df['product_encoded'] = df['StockCode'].apply(
        lambda x: le.transform([x])[0] if x in le.classes_ else -1
    )
    
    # Filter known products only
    df_known = df[df['product_encoded'] != -1].copy()
    logger.info(f"Generating forecasts for {len(df_known):,} rows, {df_known['StockCode'].nunique():,} products")
    
    # Prepare features
    X = df_known[feature_cols].values
    
    # Predict
    predictions = model.predict(X)
    
    # Clip negative predictions
    predictions = np.maximum(predictions, 0)
    
    # Create output dataframe
    forecast_df = df_known[['date', 'StockCode', 'demand']].copy()
    forecast_df['forecast'] = predictions
    forecast_df['forecast_date'] = forecast_df['date'] + pd.Timedelta(days=1)  # h=1 forecast
    
    logger.info(f"Generated {len(forecast_df):,} forecasts")
    logger.info(f"Forecast range: {forecast_df['forecast'].min():.2f} to {forecast_df['forecast'].max():.2f}")
    logger.info(f"Mean forecast: {forecast_df['forecast'].mean():.2f}")
    
    return forecast_df


def create_multi_day_forecasts(forecast_df: pd.DataFrame, horizon: int = 7) -> pd.DataFrame:
    """Create multi-day forecasts by replicating last forecast
    
    This is a simple approach for MVP. In production, would use proper multi-step forecasting.
    
    Args:
        forecast_df: DataFrame with single-step forecasts
        horizon: Number of days to forecast
        
    Returns:
        DataFrame with multi-day forecasts
    """
    logger.info(f"Extending forecasts to {horizon}-day horizon...")
    
    # Get latest forecast per product
    latest_forecasts = forecast_df.sort_values('date').groupby('StockCode').tail(1)
    
    # Create horizon-day forecasts
    multi_day = []
    for _, row in latest_forecasts.iterrows():
        for h in range(1, horizon + 1):
            multi_day.append({
                'StockCode': row['StockCode'],
                'forecast_date': row['forecast_date'] + pd.Timedelta(days=h-1),
                'forecast': row['forecast'],
                'horizon': h
            })
    
    multi_day_df = pd.DataFrame(multi_day)
    logger.info(f"Created {len(multi_day_df):,} multi-day forecasts for {multi_day_df['StockCode'].nunique():,} products")
    
    return multi_day_df


def main():
    parser = argparse.ArgumentParser(description='Generate demand forecasts')
    parser.add_argument('--artifact', type=str, required=True, help='Path to model artifact')
    parser.add_argument('--in', dest='input', type=str, required=True, help='Path to input features parquet')
    parser.add_argument('--out', type=str, required=True, help='Path to output forecast parquet')
    parser.add_argument('--horizon', type=int, default=7, help='Forecast horizon in days')
    
    args = parser.parse_args()
    
    # Load model
    logger.info(f"Loading model from {args.artifact}")
    model_bundle = joblib.load(args.artifact)
    logger.info(f"Model loaded. Features: {len(model_bundle['feature_cols'])}")
    
    # Load data
    logger.info(f"Loading data from {args.input}")
    df = pd.read_parquet(args.input)
    logger.info(f"Loaded {len(df):,} rows")
    
    # Generate forecasts
    forecast_df = generate_forecasts(df, model_bundle)
    
    # Create multi-day forecasts
    multi_day_df = create_multi_day_forecasts(forecast_df, horizon=args.horizon)
    
    # Save
    output_path = Path(args.out)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    multi_day_df.to_parquet(args.out, index=False)
    logger.info(f"Saved forecasts to {args.out}")


if __name__ == '__main__':
    main()

