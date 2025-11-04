"""I/O utility functions for loading and saving data"""
import yaml
from pathlib import Path
from typing import Any, Dict


def load_config(config_path: str = "configs/params.yaml") -> Dict[str, Any]:
    """Load configuration from YAML file
    
    Args:
        config_path: Path to YAML configuration file
        
    Returns:
        Dictionary containing configuration parameters
    """
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    return config


def ensure_dir(path: str) -> Path:
    """Ensure directory exists, create if it doesn't
    
    Args:
        path: Directory path to create
        
    Returns:
        Path object
    """
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p

