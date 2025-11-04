"""Tests for feature engineering functions"""
import pytest
import pandas as pd
import numpy as np
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))
from src.features.build_features import (
    create_time_features,
    create_lag_features,
    create_rolling_features,
    create_target
)


@pytest.fixture
def sample_daily_demand():
    """Create sample daily demand data for testing"""
    dates = pd.date_range('2023-01-01', periods=60, freq='D')
    data = {
        'date': dates.tolist() * 2,  # Two products
        'StockCode': ['PROD_A'] * 60 + ['PROD_B'] * 60,
        'demand': np.random.poisson(10, 120),
        'revenue': np.random.uniform(100, 500, 120)
    }
    df = pd.DataFrame(data)
    df = df.sort_values(['StockCode', 'date']).reset_index(drop=True)
    return df


def test_create_time_features(sample_daily_demand):
    """Test time feature creation"""
    df = create_time_features(sample_daily_demand)
    
    # Check that new columns exist
    assert 'day_of_week' in df.columns
    assert 'week_of_year' in df.columns
    assert 'month' in df.columns
    assert 'is_month_start' in df.columns
    assert 'is_month_end' in df.columns
    
    # Check value ranges
    assert df['day_of_week'].min() >= 0
    assert df['day_of_week'].max() <= 6
    assert df['month'].min() >= 1
    assert df['month'].max() <= 12
    assert df['is_month_start'].isin([0, 1]).all()
    assert df['is_month_end'].isin([0, 1]).all()


def test_create_lag_features(sample_daily_demand):
    """Test lag feature creation"""
    lags = [1, 7, 14]
    df = create_lag_features(sample_daily_demand, lags=lags, target_col='demand')
    
    # Check that lag columns exist
    for lag in lags:
        assert f'demand_lag_{lag}' in df.columns
    
    # Check that first lag values are NaN (for first product)
    prod_a = df[df['StockCode'] == 'PROD_A'].reset_index(drop=True)
    assert pd.isna(prod_a.loc[0, 'demand_lag_1'])
    
    # Check that lag values are shifted correctly
    if len(prod_a) > 7:
        assert prod_a.loc[7, 'demand_lag_7'] == prod_a.loc[0, 'demand']


def test_create_rolling_features(sample_daily_demand):
    """Test rolling window feature creation"""
    windows = [7, 14]
    df = create_rolling_features(sample_daily_demand, windows=windows, 
                                 target_col='demand', agg_funcs=['mean', 'std'])
    
    # Check that rolling columns exist
    for window in windows:
        assert f'demand_rollmean_{window}' in df.columns
        assert f'demand_rollstd_{window}' in df.columns
    
    # Check that rolling values are not NaN after sufficient data
    prod_a = df[df['StockCode'] == 'PROD_A'].reset_index(drop=True)
    if len(prod_a) > 14:
        assert not pd.isna(prod_a.loc[14, 'demand_rollmean_7'])


def test_create_target(sample_daily_demand):
    """Test target creation"""
    df = create_target(sample_daily_demand, horizon=1, target_col='demand')
    
    # Check that target column exists
    assert 'target' in df.columns
    
    # Check that target is shifted correctly
    prod_a = df[df['StockCode'] == 'PROD_A'].reset_index(drop=True)
    if len(prod_a) > 1:
        assert prod_a.loc[0, 'target'] == prod_a.loc[1, 'demand']
    
    # Check that last target is NaN
    assert pd.isna(prod_a.loc[len(prod_a)-1, 'target'])


def test_feature_pipeline_integration(sample_daily_demand):
    """Test that full feature pipeline runs without errors"""
    df = sample_daily_demand.copy()
    
    # Apply all transformations
    df = create_time_features(df)
    df = create_lag_features(df, lags=[1, 7], target_col='demand')
    df = create_rolling_features(df, windows=[7], target_col='demand', agg_funcs=['mean'])
    df = create_target(df, horizon=1, target_col='demand')
    
    # Drop NaN
    df_clean = df.dropna()
    
    # Check that we have data
    assert len(df_clean) > 0
    
    # Check that we have both products
    assert df_clean['StockCode'].nunique() == 2


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

