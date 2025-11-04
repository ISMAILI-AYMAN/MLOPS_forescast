"""Model monitoring for drift detection and performance tracking"""
import pandas as pd
import numpy as np
from typing import Dict, Tuple
import logging
from datetime import datetime, timedelta
import json

logger = logging.getLogger(__name__)


class ModelMonitor:
    """Monitor model performance and data drift"""
    
    def __init__(self, reference_data: pd.DataFrame = None):
        """Initialize monitor with reference data
        
        Args:
            reference_data: Training/validation data to use as reference
        """
        self.reference_data = reference_data
        self.reference_stats = self._calculate_stats(reference_data) if reference_data is not None else None
        
    def _calculate_stats(self, data: pd.DataFrame) -> Dict:
        """Calculate statistical properties of data"""
        numeric_cols = data.select_dtypes(include=[np.number]).columns
        
        stats = {}
        for col in numeric_cols:
            stats[col] = {
                'mean': float(data[col].mean()),
                'std': float(data[col].std()),
                'min': float(data[col].min()),
                'max': float(data[col].max()),
                'q25': float(data[col].quantile(0.25)),
                'q50': float(data[col].quantile(0.50)),
                'q75': float(data[col].quantile(0.75))
            }
        
        return stats
    
    def detect_data_drift(self, current_data: pd.DataFrame, threshold: float = 0.1) -> Dict:
        """Detect data drift using statistical tests
        
        Args:
            current_data: Current production data
            threshold: Drift detection threshold
            
        Returns:
            Dictionary with drift metrics
        """
        if self.reference_stats is None:
            logger.warning("No reference data available for drift detection")
            return {}
        
        current_stats = self._calculate_stats(current_data)
        
        drift_report = {
            'timestamp': datetime.now().isoformat(),
            'drifted_features': [],
            'feature_drift_scores': {}
        }
        
        for col in current_stats.keys():
            if col not in self.reference_stats:
                continue
            
            # Calculate drift score (normalized difference in means and stds)
            ref_mean = self.reference_stats[col]['mean']
            ref_std = self.reference_stats[col]['std']
            curr_mean = current_stats[col]['mean']
            curr_std = current_stats[col]['std']
            
            # Avoid division by zero
            if ref_std > 0:
                mean_drift = abs(curr_mean - ref_mean) / ref_std
                std_drift = abs(curr_std - ref_std) / ref_std if ref_std > 0 else 0
                drift_score = (mean_drift + std_drift) / 2
            else:
                drift_score = 0
            
            drift_report['feature_drift_scores'][col] = float(drift_score)
            
            if drift_score > threshold:
                drift_report['drifted_features'].append(col)
                logger.warning(f"Drift detected in feature '{col}': score={drift_score:.3f}")
        
        return drift_report
    
    def monitor_predictions(self, predictions: np.ndarray, actuals: np.ndarray = None) -> Dict:
        """Monitor prediction quality
        
        Args:
            predictions: Model predictions
            actuals: Actual values (if available)
            
        Returns:
            Monitoring metrics
        """
        metrics = {
            'timestamp': datetime.now().isoformat(),
            'n_predictions': len(predictions),
            'prediction_stats': {
                'mean': float(np.mean(predictions)),
                'std': float(np.std(predictions)),
                'min': float(np.min(predictions)),
                'max': float(np.max(predictions)),
                'negative_preds': int(np.sum(predictions < 0)),
                'zero_preds': int(np.sum(predictions == 0))
            }
        }
        
        # Calculate errors if actuals provided
        if actuals is not None:
            errors = predictions - actuals
            metrics['error_stats'] = {
                'mae': float(np.mean(np.abs(errors))),
                'rmse': float(np.sqrt(np.mean(errors ** 2))),
                'mape': float(np.mean(np.abs(errors / (actuals + 1e-8))) * 100),
                'bias': float(np.mean(errors))
            }
        
        return metrics
    
    def check_model_health(self, metrics: Dict, thresholds: Dict) -> Tuple[bool, str]:
        """Check if model health is within acceptable bounds
        
        Args:
            metrics: Current model metrics
            thresholds: Acceptable threshold dict
            
        Returns:
            (is_healthy, message)
        """
        issues = []
        
        # Check error metrics
        if 'error_stats' in metrics:
            if metrics['error_stats']['mae'] > thresholds.get('max_mae', float('inf')):
                issues.append(f"MAE too high: {metrics['error_stats']['mae']:.2f}")
            
            if metrics['error_stats']['mape'] > thresholds.get('max_mape', float('inf')):
                issues.append(f"MAPE too high: {metrics['error_stats']['mape']:.2f}%")
        
        # Check prediction distribution
        if 'prediction_stats' in metrics:
            negative_ratio = metrics['prediction_stats']['negative_preds'] / metrics['n_predictions']
            if negative_ratio > thresholds.get('max_negative_ratio', 0.01):
                issues.append(f"Too many negative predictions: {negative_ratio:.2%}")
        
        is_healthy = len(issues) == 0
        message = "; ".join(issues) if issues else "Model is healthy"
        
        return is_healthy, message
    
    def save_monitoring_report(self, report: Dict, output_path: str):
        """Save monitoring report to file"""
        with open(output_path, 'w') as f:
            json.dump(report, f, indent=2)
        logger.info(f"Monitoring report saved to {output_path}")

