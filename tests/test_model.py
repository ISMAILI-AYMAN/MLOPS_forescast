"""Tests for model training and prediction"""
import pytest
import pandas as pd
import numpy as np
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))
from sklearn.ensemble import HistGradientBoostingRegressor
from src.evaluation.metrics import (
    mean_absolute_error,
    symmetric_mean_absolute_percentage_error,
    evaluate_forecast
)


@pytest.fixture
def sample_predictions():
    """Create sample predictions for testing"""
    np.random.seed(42)
    y_true = np.random.poisson(10, 100)
    y_pred = y_true + np.random.normal(0, 2, 100)  # Add some noise
    y_pred = np.maximum(y_pred, 0)  # No negative predictions
    return y_true, y_pred


def test_mean_absolute_error(sample_predictions):
    """Test MAE calculation"""
    y_true, y_pred = sample_predictions
    mae = mean_absolute_error(y_true, y_pred)
    
    assert isinstance(mae, float)
    assert mae >= 0
    assert mae < 100  # Reasonable for this data


def test_symmetric_mape(sample_predictions):
    """Test sMAPE calculation"""
    y_true, y_pred = sample_predictions
    smape = symmetric_mean_absolute_percentage_error(y_true, y_pred)
    
    assert isinstance(smape, float)
    assert smape >= 0
    assert smape <= 200  # sMAPE is bounded by 200%


def test_evaluate_forecast(sample_predictions):
    """Test full forecast evaluation"""
    y_true, y_pred = sample_predictions
    metrics = evaluate_forecast(y_true, y_pred)
    
    # Check that all metrics are present
    assert 'mae' in metrics
    assert 'smape' in metrics
    assert 'rmse' in metrics
    assert 'mape' in metrics
    
    # Check that metrics are valid
    assert metrics['mae'] >= 0
    assert metrics['rmse'] >= 0
    assert metrics['smape'] >= 0


def test_evaluate_forecast_with_products(sample_predictions):
    """Test forecast evaluation with product grouping"""
    y_true, y_pred = sample_predictions
    product_ids = np.array(['A'] * 50 + ['B'] * 50)
    
    metrics = evaluate_forecast(y_true, y_pred, product_ids)
    
    # Check that per-product metrics are present
    assert 'mae_deciles' in metrics
    assert isinstance(metrics['mae_deciles'], dict)


def test_model_smoke_test():
    """Smoke test for model training"""
    # Create synthetic dataset
    np.random.seed(42)
    n_samples = 1000
    n_features = 10
    
    X_train = np.random.randn(n_samples, n_features)
    y_train = np.random.poisson(10, n_samples)
    
    # Train model
    model = HistGradientBoostingRegressor(
        loss='poisson',
        max_iter=50,
        random_state=42
    )
    model.fit(X_train, y_train)
    
    # Make predictions
    y_pred = model.predict(X_train)
    
    # Check predictions
    assert len(y_pred) == len(y_train)
    assert all(y_pred >= 0)  # Poisson loss should give non-negative predictions
    
    # Check that model learned something
    mae = mean_absolute_error(y_train, y_pred)
    baseline_mae = np.mean(np.abs(y_train - np.mean(y_train)))
    assert mae < baseline_mae  # Model should beat mean baseline


def test_zero_predictions():
    """Test metrics with edge cases"""
    y_true = np.array([0, 0, 1, 2, 3])
    y_pred = np.array([0, 0, 1, 2, 3])
    
    mae = mean_absolute_error(y_true, y_pred)
    assert mae == 0  # Perfect predictions
    
    y_pred2 = np.array([1, 1, 2, 3, 4])
    mae2 = mean_absolute_error(y_true, y_pred2)
    assert mae2 == 1  # Off by 1 on average


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

