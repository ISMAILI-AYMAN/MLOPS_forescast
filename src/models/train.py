"""Train demand forecasting model"""
import argparse
import pandas as pd
import numpy as np
from pathlib import Path
import logging
import joblib
import sys
sys.path.append(str(Path(__file__).parent.parent.parent))

from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.preprocessing import LabelEncoder
from src.utils.io import load_config
from src.evaluation.metrics import evaluate_forecast, print_metrics

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def prepare_data(df: pd.DataFrame, config: dict):
    """Prepare data for training with rolling holdout validation
    
    Args:
        df: DataFrame with features and target
        config: Configuration dictionary
        
    Returns:
        Tuple of (X_train, y_train, X_val, y_val, feature_cols, label_encoder, train_products, val_products)
    """
    # Sort by date
    df = df.sort_values('date').reset_index(drop=True)
    
    # Define holdout period
    holdout_days = config['model']['validation_holdout_days']
    max_date = df['date'].max()
    split_date = max_date - pd.Timedelta(days=holdout_days)
    
    logger.info(f"Max date: {max_date}")
    logger.info(f"Split date: {split_date}")
    logger.info(f"Holdout period: {holdout_days} days")
    
    # Split
    train_df = df[df['date'] <= split_date].copy()
    val_df = df[df['date'] > split_date].copy()
    
    logger.info(f"Train size: {len(train_df):,} rows")
    logger.info(f"Val size: {len(val_df):,} rows")
    
    # Encode product IDs
    le = LabelEncoder()
    train_df['product_encoded'] = le.fit_transform(train_df['StockCode'])
    
    # For validation, handle unseen products
    val_df['product_encoded'] = val_df['StockCode'].apply(
        lambda x: le.transform([x])[0] if x in le.classes_ else -1
    )
    
    # Remove unseen products from validation
    val_df = val_df[val_df['product_encoded'] != -1].copy()
    logger.info(f"Val size after removing unseen products: {len(val_df):,} rows")
    
    # Define feature columns
    exclude_cols = ['date', 'StockCode', 'demand', 'revenue', 'target']
    feature_cols = [col for col in train_df.columns if col not in exclude_cols]
    
    logger.info(f"Feature columns ({len(feature_cols)}): {feature_cols}")
    
    # Prepare X and y
    X_train = train_df[feature_cols].values
    y_train = train_df['target'].values
    X_val = val_df[feature_cols].values
    y_val = val_df['target'].values
    
    train_products = train_df['StockCode'].values
    val_products = val_df['StockCode'].values
    
    return X_train, y_train, X_val, y_val, feature_cols, le, train_products, val_products


def train_model(X_train: np.ndarray, y_train: np.ndarray, config: dict):
    """Train HistGradientBoostingRegressor
    
    Args:
        X_train: Training features
        y_train: Training target
        config: Configuration dictionary
        
    Returns:
        Trained model
    """
    model_config = config['model']
    
    logger.info("Training HistGradientBoostingRegressor...")
    logger.info(f"Config: {model_config}")
    
    model = HistGradientBoostingRegressor(
        loss=model_config['loss'],
        learning_rate=model_config['learning_rate'],
        max_depth=model_config['max_depth'],
        max_iter=model_config['max_iter'],
        random_state=42,
        verbose=1
    )
    
    model.fit(X_train, y_train)
    logger.info("Training complete")
    
    return model


def main():
    parser = argparse.ArgumentParser(description='Train demand forecasting model')
    parser.add_argument('--in', dest='input', type=str, required=True, help='Path to input features parquet')
    parser.add_argument('--artifact', type=str, required=True, help='Path to save model artifact')
    parser.add_argument('--config', type=str, default='configs/params.yaml', help='Path to config file')
    
    args = parser.parse_args()
    
    # Load config
    config = load_config(args.config)
    
    # Load data
    logger.info(f"Loading data from {args.input}")
    df = pd.read_parquet(args.input)
    logger.info(f"Loaded {len(df):,} rows, {df['StockCode'].nunique():,} products")
    
    # Prepare data
    X_train, y_train, X_val, y_val, feature_cols, le, train_products, val_products = prepare_data(df, config)
    
    # Train model
    model = train_model(X_train, y_train, config)
    
    # Evaluate on training set
    y_train_pred = model.predict(X_train)
    train_metrics = evaluate_forecast(y_train, y_train_pred, train_products)
    print_metrics(train_metrics, prefix="Train")
    
    # Evaluate on validation set
    y_val_pred = model.predict(X_val)
    val_metrics = evaluate_forecast(y_val, y_val_pred, val_products)
    print_metrics(val_metrics, prefix="Validation")
    
    # Save model and metadata
    output_path = Path(args.artifact)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    model_bundle = {
        'model': model,
        'label_encoder': le,
        'feature_cols': feature_cols,
        'train_metrics': train_metrics,
        'val_metrics': val_metrics,
        'config': config
    }
    
    joblib.dump(model_bundle, args.artifact)
    logger.info(f"Saved model bundle to {args.artifact}")


if __name__ == '__main__':
    main()

