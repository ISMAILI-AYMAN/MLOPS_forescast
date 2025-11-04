"""Ingest and clean UCI Online Retail dataset"""
import argparse
import pandas as pd
from pathlib import Path
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def load_and_clean_uci(input_path: str) -> pd.DataFrame:
    """Load and clean UCI Online Retail Excel file
    
    Cleaning steps:
    - Remove cancellations (InvoiceNo starts with 'C')
    - Remove negative or zero Quantity
    - Remove negative or zero UnitPrice
    - Drop missing CustomerID
    - Normalize StockCode to uppercase
    - Parse InvoiceDate as datetime
    
    Args:
        input_path: Path to Excel file
        
    Returns:
        Cleaned DataFrame
    """
    logger.info(f"Loading data from {input_path}")
    df = pd.read_excel(input_path, engine='openpyxl')
    
    initial_count = len(df)
    logger.info(f"Initial record count: {initial_count:,}")
    
    # Remove cancellations
    df = df[~df['InvoiceNo'].astype(str).str.startswith('C')]
    logger.info(f"After removing cancellations: {len(df):,} records")
    
    # Remove invalid quantities
    df = df[df['Quantity'] > 0]
    logger.info(f"After removing non-positive quantities: {len(df):,} records")
    
    # Remove invalid prices
    df = df[df['UnitPrice'] > 0]
    logger.info(f"After removing non-positive prices: {len(df):,} records")
    
    # Drop missing CustomerID
    df = df.dropna(subset=['CustomerID'])
    logger.info(f"After dropping missing CustomerID: {len(df):,} records")
    
    # Normalize StockCode
    df['StockCode'] = df['StockCode'].astype(str).str.strip().str.upper()
    
    # Parse InvoiceDate
    df['InvoiceDate'] = pd.to_datetime(df['InvoiceDate'])
    
    # Add Revenue column
    df['Revenue'] = df['Quantity'] * df['UnitPrice']
    
    logger.info(f"Final record count: {len(df):,} ({100*len(df)/initial_count:.1f}% retained)")
    logger.info(f"Date range: {df['InvoiceDate'].min()} to {df['InvoiceDate'].max()}")
    logger.info(f"Unique products: {df['StockCode'].nunique():,}")
    logger.info(f"Unique customers: {df['CustomerID'].nunique():,}")
    
    return df


def main():
    parser = argparse.ArgumentParser(description='Ingest and clean UCI Online Retail dataset')
    parser.add_argument('--input', type=str, required=True, help='Path to input Excel file')
    parser.add_argument('--out', type=str, required=True, help='Path to output parquet file')
    
    args = parser.parse_args()
    
    # Load and clean
    df = load_and_clean_uci(args.input)
    
    # Save to parquet
    output_path = Path(args.out)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(args.out, index=False)
    logger.info(f"Saved cleaned data to {args.out}")


if __name__ == '__main__':
    main()

