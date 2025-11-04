"""
Weekly model retraining DAG using Python operators

Retrain the forecasting model weekly with updated data
"""
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.utils.dates import days_ago
import logging
import sys

sys.path.insert(0, '/opt/airflow')

logger = logging.getLogger(__name__)


def build_features_for_retraining(**context):
    """Build features from existing daily demand data"""
    from src.features.build_features import build_features
    from src.utils.io import load_config
    import pandas as pd
    from pathlib import Path
    
    logger.info("Building features for weekly retraining...")
    
    config = load_config('/opt/airflow/configs/params.yaml')
    
    # Load daily demand
    df = pd.read_parquet('/opt/airflow/data/processed/daily_demand.parquet')
    logger.info(f"Loaded {len(df):,} daily records")
    
    # Build features
    df_features = build_features(df, config)
    
    # Save
    output_path = Path('/opt/airflow/data/processed/features.parquet')
    df_features.to_parquet(output_path, index=False)
    
    logger.info(f"Features rebuilt: {len(df_features):,} rows")
    
    context['task_instance'].xcom_push(key='feature_count', value=len(df_features))
    
    return str(output_path)


def retrain_model(**context):
    """Retrain model with MLflow tracking"""
    import pandas as pd
    import joblib
    from pathlib import Path
    import os
    from sklearn.ensemble import HistGradientBoostingRegressor
    from src.utils.io import load_config
    from src.models.train import prepare_data
    from src.evaluation.metrics import evaluate_forecast
    import mlflow
    import mlflow.sklearn
    
    logger.info("Retraining model...")
    
    # MLflow setup
    mlflow.set_tracking_uri(os.getenv('MLFLOW_TRACKING_URI', 'http://mlflow:5000'))
    mlflow.set_experiment("demand_forecasting")
    
    # Load config and data
    config = load_config('/opt/airflow/configs/params.yaml')
    df = pd.read_parquet('/opt/airflow/data/processed/features.parquet')
    
    # Prepare data
    X_train, y_train, X_val, y_val, feature_cols, le, train_products, val_products = prepare_data(df, config)
    
    # Train with MLflow
    with mlflow.start_run(run_name=f"weekly_retrain_{context['ds']}"):
        
        # Log parameters
        mlflow.log_params({
            "loss": config['model']['loss'],
            "learning_rate": config['model']['learning_rate'],
            "max_depth": config['model']['max_depth'],
            "max_iter": config['model']['max_iter'],
            "trigger": "weekly_schedule"
        })
        
        # Train
        model = HistGradientBoostingRegressor(
            loss=config['model']['loss'],
            learning_rate=config['model']['learning_rate'],
            max_depth=config['model']['max_depth'],
            max_iter=config['model']['max_iter'],
            random_state=42,
            verbose=0
        )
        
        model.fit(X_train, y_train)
        
        # Evaluate
        y_val_pred = model.predict(X_val)
        val_metrics = evaluate_forecast(y_val, y_val_pred, val_products)
        
        # Log metrics
        mlflow.log_metrics({
            "val_mae": val_metrics['mae'],
            "val_rmse": val_metrics['rmse'],
            "val_smape": val_metrics['smape']
        })
        
        # Log tags
        mlflow.set_tags({
            "model_type": "HistGradientBoostingRegressor",
            "training_type": "weekly_retrain",
            "data_date": context['ds']
        })
        
        logger.info(f"Retraining complete. MAE: {val_metrics['mae']:.3f}")
        
        # Save model
        model_bundle = {
            'model': model,
            'label_encoder': le,
            'feature_cols': feature_cols,
            'val_metrics': val_metrics,
            'config': config
        }
        
        output_path = Path('/opt/airflow/models/artifacts/hgbr.pkl')
        joblib.dump(model_bundle, output_path)
    
    # Push metrics
    context['task_instance'].xcom_push(key='val_mae', value=val_metrics['mae'])
    
    return str(output_path)


def update_forecasts(**context):
    """Generate updated forecasts with new model"""
    from src.models.predict import generate_forecasts, create_multi_day_forecasts
    import pandas as pd
    import joblib
    from pathlib import Path
    
    logger.info("Updating forecasts...")
    
    # Load new model
    model_bundle = joblib.load('/opt/airflow/models/artifacts/hgbr.pkl')
    
    # Load features
    df = pd.read_parquet('/opt/airflow/data/processed/features.parquet')
    
    # Generate forecasts
    forecast_df = generate_forecasts(df, model_bundle)
    multi_day_df = create_multi_day_forecasts(forecast_df, horizon=7)
    
    # Save
    output_path = Path('/opt/airflow/data/processed/forecast.parquet')
    multi_day_df.to_parquet(output_path, index=False)
    
    logger.info(f"Forecasts updated: {len(multi_day_df):,} records")
    
    # Push metadata
    context['task_instance'].xcom_push(key='forecast_count', value=len(multi_day_df))
    
    return str(output_path)


def update_inventory(**context):
    """Update inventory recommendations"""
    from src.inventory.optimizer import optimize_inventory
    from src.utils.io import load_config
    import pandas as pd
    from pathlib import Path
    
    logger.info("Updating inventory recommendations...")
    
    config = load_config('/opt/airflow/configs/params.yaml')
    forecast_df = pd.read_parquet('/opt/airflow/data/processed/forecast.parquet')
    
    # Optimize
    inventory_df = optimize_inventory(forecast_df, config)
    
    # Save
    output_path = Path('/opt/airflow/data/processed/inventory.csv')
    inventory_df.to_csv(output_path, index=False)
    
    logger.info(f"Inventory updated: {len(inventory_df):,} products")
    
    return str(output_path)


def send_retrain_notification(**context):
    """Send retraining completion notification"""
    val_mae = context['task_instance'].xcom_pull(task_ids='retrain_model', key='val_mae')
    forecast_count = context['task_instance'].xcom_push(task_ids='update_forecasts', key='forecast_count')
    
    message = f"""
    ✅ Weekly Model Retraining Complete
    
    Date: {context['ds']}
    New Model MAE: {val_mae:.3f}
    Status: Deployed
    
    Updated forecasts available in API and Dashboard
    """
    
    logger.info(message)
    return True


# Default arguments
default_args = {
    'owner': 'mlops',
    'depends_on_past': False,
    'email': ['alerts@example.com'],
    'email_on_failure': True,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=10),
    'execution_timeout': timedelta(hours=2),
}

# Define DAG
dag = DAG(
    'retrain_model_weekly',
    default_args=default_args,
    description='Weekly model retraining with Python operators',
    schedule_interval='0 3 * * 0',  # Sunday at 3 AM
    start_date=days_ago(1),
    catchup=False,
    tags=['ml', 'training', 'weekly', 'python'],
    max_active_runs=1,
)

# Define tasks
build_features_task = PythonOperator(
    task_id='build_features',
    python_callable=build_features_for_retraining,
    provide_context=True,
    dag=dag,
)

retrain_task = PythonOperator(
    task_id='retrain_model',
    python_callable=retrain_model,
    provide_context=True,
    dag=dag,
)

update_forecasts_task = PythonOperator(
    task_id='update_forecasts',
    python_callable=update_forecasts,
    provide_context=True,
    dag=dag,
)

update_inventory_task = PythonOperator(
    task_id='update_inventory',
    python_callable=update_inventory,
    provide_context=True,
    dag=dag,
)

notify_task = PythonOperator(
    task_id='send_notification',
    python_callable=send_retrain_notification,
    provide_context=True,
    dag=dag,
)

# Define dependencies
build_features_task >> retrain_task >> update_forecasts_task >> update_inventory_task >> notify_task
