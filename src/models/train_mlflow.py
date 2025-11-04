"""Train demand forecasting model with MLflow tracking"""
import argparse
import pandas as pd
import numpy as np
from pathlib import Path
import logging
import joblib
import sys
import os
sys.path.append(str(Path(__file__).parent.parent.parent))

from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.preprocessing import LabelEncoder
from src.utils.io import load_config
from src.evaluation.metrics import evaluate_forecast, print_metrics

# MLflow imports
import mlflow
import mlflow.sklearn
from mlflow.models.signature import infer_signature

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def prepare_data(df: pd.DataFrame, config: dict):
    """Prepare data for training with rolling holdout validation"""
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


def train_model_with_mlflow(X_train: np.ndarray, y_train: np.ndarray, 
                            X_val: np.ndarray, y_val: np.ndarray,
                            train_products: np.ndarray, val_products: np.ndarray,
                            config: dict, feature_cols: list, le: LabelEncoder):
    """Train model with MLflow tracking
    
    Args:
        X_train, y_train: Training data
        X_val, y_val: Validation data
        train_products, val_products: Product identifiers
        config: Configuration dictionary
        feature_cols: List of feature column names
        le: Label encoder
        
    Returns:
        Trained model
    """
    model_config = config['model']
    
    # Set MLflow experiment
    mlflow.set_experiment("demand_forecasting")
    
    with mlflow.start_run(run_name="hgbr_training") as run:
        logger.info(f"MLflow run ID: {run.info.run_id}")
        
        # Log parameters
        mlflow.log_params({
            "loss": model_config['loss'],
            "learning_rate": model_config['learning_rate'],
            "max_depth": model_config['max_depth'],
            "max_iter": model_config['max_iter'],
            "validation_holdout_days": model_config['validation_holdout_days'],
            "n_features": len(feature_cols),
            "n_products": len(le.classes_)
        })
        
        # Log dataset info
        mlflow.log_params({
            "train_size": len(X_train),
            "val_size": len(X_val),
        })
        
        # Train model
        logger.info("Training HistGradientBoostingRegressor...")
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
        
        # Evaluate on training set
        y_train_pred = model.predict(X_train)
        train_metrics = evaluate_forecast(y_train, y_train_pred, train_products)
        print_metrics(train_metrics, prefix="Train")
        
        # Log training metrics
        mlflow.log_metrics({
            "train_mae": train_metrics['mae'],
            "train_rmse": train_metrics['rmse'],
            "train_smape": train_metrics['smape'],
            "train_mape": train_metrics['mape']
        })
        
        # Evaluate on validation set
        y_val_pred = model.predict(X_val)
        val_metrics = evaluate_forecast(y_val, y_val_pred, val_products)
        print_metrics(val_metrics, prefix="Validation")
        
        # Log validation metrics
        mlflow.log_metrics({
            "val_mae": val_metrics['mae'],
            "val_rmse": val_metrics['rmse'],
            "val_smape": val_metrics['smape'],
            "val_mape": val_metrics['mape']
        })
        
        # Infer model signature
        signature = infer_signature(X_train, y_train_pred)
        
        # Log model (with fallback for version compatibility)
        try:
            mlflow.sklearn.log_model(
                model,
                "model",
                signature=signature
            )
            logger.info("Model logged to MLflow successfully")
        except Exception as e:
            logger.warning(f"Model logging failed (version mismatch): {e}")
            logger.info("Metrics and parameters were logged successfully")
            logger.info("To log models, downgrade local MLflow: pip install mlflow==2.9.2")
        
        # Log feature importance if available
        if hasattr(model, 'feature_importances_'):
            feature_importance = pd.DataFrame({
                'feature': feature_cols,
                'importance': model.feature_importances_
            }).sort_values('importance', ascending=False)
            
            # Save as artifact
            importance_path = "feature_importance.csv"
            feature_importance.to_csv(importance_path, index=False)
            mlflow.log_artifact(importance_path)
            os.remove(importance_path)
        
        # Log config file
        mlflow.log_artifact("configs/params.yaml")
        
        # Log tags
        mlflow.set_tags({
            "model_type": "HistGradientBoostingRegressor",
            "framework": "scikit-learn",
            "dataset": "UCI_Online_Retail",
            "stage": "production"
        })
        
        logger.info(f"Model logged to MLflow with run ID: {run.info.run_id}")
        
        return model, train_metrics, val_metrics


def main():
    parser = argparse.ArgumentParser(description='Train demand forecasting model with MLflow')
    parser.add_argument('--in', dest='input', type=str, required=True, help='Path to input features parquet')
    parser.add_argument('--artifact', type=str, required=True, help='Path to save model artifact')
    parser.add_argument('--config', type=str, default='configs/params.yaml', help='Path to config file')
    parser.add_argument('--mlflow-uri', type=str, default=None, help='MLflow tracking URI')
    
    args = parser.parse_args()
    
    # Set MLflow tracking URI
    if args.mlflow_uri:
        mlflow.set_tracking_uri(args.mlflow_uri)
    elif os.getenv('MLFLOW_TRACKING_URI'):
        mlflow.set_tracking_uri(os.getenv('MLFLOW_TRACKING_URI'))
    else:
        mlflow.set_tracking_uri("file:./mlruns")
    
    logger.info(f"MLflow tracking URI: {mlflow.get_tracking_uri()}")
    
    # Load config
    config = load_config(args.config)
    
    # Load data
    logger.info(f"Loading data from {args.input}")
    df = pd.read_parquet(args.input)
    logger.info(f"Loaded {len(df):,} rows, {df['StockCode'].nunique():,} products")
    
    # Prepare data
    X_train, y_train, X_val, y_val, feature_cols, le, train_products, val_products = prepare_data(df, config)
    
    # Train model with MLflow tracking
    model, train_metrics, val_metrics = train_model_with_mlflow(
        X_train, y_train, X_val, y_val,
        train_products, val_products,
        config, feature_cols, le
    )
    
    # Save model bundle locally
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

