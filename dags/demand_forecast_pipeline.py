"""
Airflow DAG for demand forecasting pipeline

This DAG orchestrates the complete demand forecasting workflow using Python operators
"""
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.utils.dates import days_ago
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, '/opt/airflow')

logger = logging.getLogger(__name__)


# Ensure dependencies are installed (runtime check)
def ensure_dependencies():
    """Ensure required packages are installed"""
    import subprocess
    import sys
    
    required = ['openpyxl', 'mlflow']
    for package in required:
        try:
            __import__(package)
        except ImportError:
            logger.info(f"Installing {package}...")
            subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--user', '--no-cache-dir', package])


# Task functions
def ingest_data(**context):
    """Ingest and clean UCI Online Retail data"""
    ensure_dependencies()
    
    from src.data.ingest_uci import load_and_clean_uci
    import pandas as pd
    from pathlib import Path
    
    logger.info("Starting data ingestion...")
    
    input_path = "/opt/airflow/data/raw/Online Retail.xlsx"
    output_path = "/opt/airflow/data/interim/uci.parquet"
    
    # Load and clean
    df = load_and_clean_uci(input_path)
    
    # Save
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output_path, index=False)
    
    logger.info(f"Data ingestion complete. Saved {len(df):,} records to {output_path}")
    
    # Push metadata to XCom
    context['task_instance'].xcom_push(key='record_count', value=len(df))
    context['task_instance'].xcom_push(key='product_count', value=df['StockCode'].nunique())
    
    return output_path


def prepare_series(**context):
    """Aggregate transactions to daily demand per product"""
    from src.data.prepare_series import aggregate_daily_demand
    import pandas as pd
    from pathlib import Path
    
    logger.info("Starting series preparation...")
    
    # Get input from previous task
    input_path = "/opt/airflow/data/interim/uci.parquet"
    output_path = "/opt/airflow/data/processed/daily_demand.parquet"
    
    # Load data
    df = pd.read_parquet(input_path)
    logger.info(f"Loaded {len(df):,} records")
    
    # Aggregate
    daily = aggregate_daily_demand(df)
    
    # Save
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    daily.to_parquet(output_path, index=False)
    
    logger.info(f"Series preparation complete. Saved {len(daily):,} daily records")
    
    # Push metadata
    context['task_instance'].xcom_push(key='daily_records', value=len(daily))
    
    return output_path


def build_features(**context):
    """Build time-series features for forecasting"""
    from src.features.build_features import build_features
    from src.utils.io import load_config
    import pandas as pd
    from pathlib import Path
    
    logger.info("Starting feature engineering...")
    
    # Load config
    config = load_config('/opt/airflow/configs/params.yaml')
    
    # Load data
    input_path = "/opt/airflow/data/processed/daily_demand.parquet"
    output_path = "/opt/airflow/data/processed/features.parquet"
    
    df = pd.read_parquet(input_path)
    logger.info(f"Loaded {len(df):,} daily records")
    
    # Build features
    df_features = build_features(df, config)
    
    # Save
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    df_features.to_parquet(output_path, index=False)
    
    logger.info(f"Feature engineering complete. {len(df_features):,} rows, {df_features.shape[1]} features")
    
    # Push metadata
    context['task_instance'].xcom_push(key='feature_count', value=df_features.shape[1])
    context['task_instance'].xcom_push(key='product_count', value=df_features['StockCode'].nunique())
    
    return output_path


def train_model(**context):
    """Train demand forecasting model with MLflow tracking"""
    import pandas as pd
    import joblib
    from pathlib import Path
    import os
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.preprocessing import LabelEncoder
    from src.utils.io import load_config
    from src.evaluation.metrics import evaluate_forecast, print_metrics
    import mlflow
    import mlflow.sklearn
    from mlflow.models.signature import infer_signature
    
    logger.info("Starting model training...")
    
    # Set MLflow tracking
    mlflow.set_tracking_uri(os.getenv('MLFLOW_TRACKING_URI', 'http://mlflow:5000'))
    mlflow.set_experiment("demand_forecasting")
    
    # Load config
    config = load_config('/opt/airflow/configs/params.yaml')
    
    # Load data
    input_path = "/opt/airflow/data/processed/features.parquet"
    df = pd.read_parquet(input_path)
    logger.info(f"Loaded {len(df):,} rows")
    
    # Prepare data
    from src.models.train import prepare_data
    X_train, y_train, X_val, y_val, feature_cols, le, train_products, val_products = prepare_data(df, config)
    
    # Train with MLflow
    with mlflow.start_run(run_name=f"airflow_run_{context['ds']}"):
        
        # Log parameters
        mlflow.log_params({
            "loss": config['model']['loss'],
            "learning_rate": config['model']['learning_rate'],
            "max_depth": config['model']['max_depth'],
            "max_iter": config['model']['max_iter'],
            "n_features": len(feature_cols),
            "n_products": len(le.classes_),
            "train_size": len(X_train),
            "val_size": len(X_val)
        })
        
        # Train model
        model = HistGradientBoostingRegressor(
            loss=config['model']['loss'],
            learning_rate=config['model']['learning_rate'],
            max_depth=config['model']['max_depth'],
            max_iter=config['model']['max_iter'],
            random_state=42,
            verbose=0
        )
        
        logger.info("Training model...")
        model.fit(X_train, y_train)
        
        # Evaluate
        y_train_pred = model.predict(X_train)
        y_val_pred = model.predict(X_val)
        
        train_metrics = evaluate_forecast(y_train, y_train_pred, train_products)
        val_metrics = evaluate_forecast(y_val, y_val_pred, val_products)
        
        # Log metrics
        mlflow.log_metrics({
            "train_mae": train_metrics['mae'],
            "train_rmse": train_metrics['rmse'],
            "val_mae": val_metrics['mae'],
            "val_rmse": val_metrics['rmse']
        })
        
        logger.info(f"Validation MAE: {val_metrics['mae']:.3f}")
        
        # Save model locally
        output_path = Path("/opt/airflow/models/artifacts/hgbr.pkl")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        model_bundle = {
            'model': model,
            'label_encoder': le,
            'feature_cols': feature_cols,
            'train_metrics': train_metrics,
            'val_metrics': val_metrics,
            'config': config
        }
        
        joblib.dump(model_bundle, output_path)
        logger.info(f"Model saved to {output_path}")
    
    # Push metrics to XCom
    context['task_instance'].xcom_push(key='val_mae', value=val_metrics['mae'])
    context['task_instance'].xcom_push(key='val_rmse', value=val_metrics['rmse'])
    
    return str(output_path)


def generate_forecasts(**context):
    """Generate demand forecasts"""
    from src.models.predict import generate_forecasts as gen_forecast
    from src.models.predict import create_multi_day_forecasts
    import pandas as pd
    import joblib
    from pathlib import Path
    
    logger.info("Generating forecasts...")
    
    # Load model
    model_path = "/opt/airflow/models/artifacts/hgbr.pkl"
    model_bundle = joblib.load(model_path)
    
    # Load features
    features_path = "/opt/airflow/data/processed/features.parquet"
    df = pd.read_parquet(features_path)
    
    # Generate forecasts
    forecast_df = gen_forecast(df, model_bundle)
    
    # Create 7-day forecasts
    multi_day_df = create_multi_day_forecasts(forecast_df, horizon=7)
    
    # Save
    output_path = Path("/opt/airflow/data/processed/forecast.parquet")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    multi_day_df.to_parquet(output_path, index=False)
    
    logger.info(f"Forecasts generated: {len(multi_day_df):,} records")
    
    # Push metadata
    context['task_instance'].xcom_push(key='forecast_count', value=len(multi_day_df))
    context['task_instance'].xcom_push(key='product_count', value=multi_day_df['StockCode'].nunique())
    
    return str(output_path)


def optimize_inventory(**context):
    """Compute inventory recommendations"""
    from src.inventory.optimizer import optimize_inventory as opt_inv
    from src.utils.io import load_config
    import pandas as pd
    from pathlib import Path
    
    logger.info("Optimizing inventory...")
    
    # Load config
    config = load_config('/opt/airflow/configs/params.yaml')
    
    # Load forecasts
    forecast_path = "/opt/airflow/data/processed/forecast.parquet"
    forecast_df = pd.read_parquet(forecast_path)
    
    # Optimize
    inventory_df = opt_inv(forecast_df, config)
    
    # Save
    output_path = Path("/opt/airflow/data/processed/inventory.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    inventory_df.to_csv(output_path, index=False)
    
    logger.info(f"Inventory optimization complete: {len(inventory_df):,} products")
    
    # Push summary stats
    context['task_instance'].xcom_push(key='total_reorder_point', value=float(inventory_df['reorder_point'].sum()))
    context['task_instance'].xcom_push(key='avg_safety_stock', value=float(inventory_df['safety_stock'].mean()))
    
    return str(output_path)


def validate_outputs(**context):
    """Validate pipeline outputs"""
    import pandas as pd
    from pathlib import Path
    
    logger.info("Validating pipeline outputs...")
    
    # Check files exist
    required_files = [
        '/opt/airflow/data/interim/uci.parquet',
        '/opt/airflow/data/processed/daily_demand.parquet',
        '/opt/airflow/data/processed/features.parquet',
        '/opt/airflow/models/artifacts/hgbr.pkl',
        '/opt/airflow/data/processed/forecast.parquet',
        '/opt/airflow/data/processed/inventory.csv',
    ]
    
    for file_path in required_files:
        if not Path(file_path).exists():
            raise FileNotFoundError(f"Required file not found: {file_path}")
        logger.info(f"✓ {file_path} exists")
    
    # Load and validate forecast
    forecast = pd.read_parquet('/opt/airflow/data/processed/forecast.parquet')
    assert not forecast['forecast'].isna().any(), "Forecast contains NaN values"
    assert (forecast['forecast'] >= 0).all(), "Forecast contains negative values"
    
    # Load and validate inventory
    inventory = pd.read_csv('/opt/airflow/data/processed/inventory.csv')
    assert len(inventory) > 0, "Inventory file is empty"
    
    # Get metrics from previous tasks
    val_mae = context['task_instance'].xcom_pull(task_ids='train_model', key='val_mae')
    val_rmse = context['task_instance'].xcom_pull(task_ids='train_model', key='val_rmse')
    
    logger.info(f"✓ All validations passed")
    logger.info(f"Model Performance: MAE={val_mae:.3f}, RMSE={val_rmse:.3f}")
    logger.info(f"Forecasts: {len(forecast):,} records")
    logger.info(f"Inventory recommendations: {len(inventory):,} products")
    
    return True


def send_notification(**context):
    """Send success notification"""
    execution_date = context['execution_date']
    
    # Get metrics from XCom
    val_mae = context['task_instance'].xcom_pull(task_ids='train_model', key='val_mae')
    forecast_count = context['task_instance'].xcom_pull(task_ids='generate_forecasts', key='forecast_count')
    product_count = context['task_instance'].xcom_pull(task_ids='generate_forecasts', key='product_count')
    
    message = f"""
    ✅ Demand Forecasting Pipeline Completed Successfully
    
    Execution Date: {execution_date}
    Model Performance: MAE = {val_mae:.3f}
    Forecasts Generated: {forecast_count:,} records
    Products Covered: {product_count:,}
    
    Next Steps:
    - View experiments: http://mlflow:5000
    - Check API: http://api:8000/docs
    - Dashboard: http://dashboard:8501
    """
    
    logger.info(message)
    
    # In production, send to Slack/email
    # slack_webhook = Variable.get("slack_webhook")
    # requests.post(slack_webhook, json={"text": message})
    
    return True


# Default arguments
default_args = {
    'owner': 'mlops',
    'depends_on_past': False,
    'email': ['alerts@example.com'],
    'email_on_failure': True,
    'email_on_retry': False,
    'retries': 2,
    'retry_delay': timedelta(minutes=5),
    'execution_timeout': timedelta(hours=1),
}

# Define DAG
dag = DAG(
    'demand_forecast_pipeline',
    default_args=default_args,
    description='End-to-end demand forecasting with Python operators',
    schedule_interval='0 2 * * *',  # Daily at 2 AM
    start_date=days_ago(1),
    catchup=False,
    tags=['ml', 'forecasting', 'production', 'python'],
    max_active_runs=1,
)

# Define tasks using PythonOperator
ingest_task = PythonOperator(
    task_id='ingest_data',
    python_callable=ingest_data,
    provide_context=True,
    dag=dag,
)

prepare_task = PythonOperator(
    task_id='prepare_series',
    python_callable=prepare_series,
    provide_context=True,
    dag=dag,
)

features_task = PythonOperator(
    task_id='build_features',
    python_callable=build_features,
    provide_context=True,
    dag=dag,
)

train_task = PythonOperator(
    task_id='train_model',
    python_callable=train_model,
    provide_context=True,
    dag=dag,
)

forecast_task = PythonOperator(
    task_id='generate_forecasts',
    python_callable=generate_forecasts,
    provide_context=True,
    dag=dag,
)

inventory_task = PythonOperator(
    task_id='optimize_inventory',
    python_callable=optimize_inventory,
    provide_context=True,
    dag=dag,
)

validate_task = PythonOperator(
    task_id='validate_outputs',
    python_callable=validate_outputs,
    provide_context=True,
    dag=dag,
)

notify_task = PythonOperator(
    task_id='send_notification',
    python_callable=send_notification,
    provide_context=True,
    dag=dag,
)

# Define task dependencies
ingest_task >> prepare_task >> features_task >> train_task >> forecast_task >> inventory_task >> validate_task >> notify_task
