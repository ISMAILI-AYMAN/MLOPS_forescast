"""Streamlit Dashboard for Demand Forecasting & Inventory Optimization"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from pathlib import Path
import sys

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))
from src.utils.io import load_config

# Page config
st.set_page_config(
    page_title="Demand Forecasting Dashboard",
    page_icon="📊",
    layout="wide"
)

# Title
st.title("📊 Dynamic Demand Forecasting & Inventory Optimization")
st.markdown("---")


@st.cache_data
def load_data():
    """Load all required data files"""
    try:
        daily_demand = pd.read_parquet('data/processed/daily_demand.parquet')
        daily_demand['date'] = pd.to_datetime(daily_demand['date'])
        
        forecast = pd.read_parquet('data/processed/forecast.parquet')
        forecast['forecast_date'] = pd.to_datetime(forecast['forecast_date'])
        
        inventory = pd.read_csv('data/processed/inventory.csv')
        
        return daily_demand, forecast, inventory
    except FileNotFoundError as e:
        st.error(f"Data file not found: {e}")
        st.info("Please run the pipeline first to generate the required data files.")
        return None, None, None


@st.cache_data
def load_configuration():
    """Load configuration file"""
    try:
        config = load_config('configs/params.yaml')
        return config
    except FileNotFoundError:
        st.warning("Configuration file not found. Using defaults.")
        return {
            'inventory': {
                'lead_time_days': 7,
                'service_level': 0.95
            }
        }


def create_demand_forecast_plot(product_id, daily_demand, forecast):
    """Create interactive plot with historical demand and forecast"""
    # Filter data for product
    hist_data = daily_demand[daily_demand['StockCode'] == product_id].sort_values('date')
    forecast_data = forecast[forecast['StockCode'] == product_id].sort_values('forecast_date')
    
    # Create figure
    fig = go.Figure()
    
    # Historical demand
    fig.add_trace(go.Scatter(
        x=hist_data['date'],
        y=hist_data['demand'],
        mode='lines+markers',
        name='Historical Demand',
        line=dict(color='#1f77b4', width=2),
        marker=dict(size=4)
    ))
    
    # Forecast
    if len(forecast_data) > 0:
        fig.add_trace(go.Scatter(
            x=forecast_data['forecast_date'],
            y=forecast_data['forecast'],
            mode='lines+markers',
            name='Forecast',
            line=dict(color='#ff7f0e', width=2, dash='dash'),
            marker=dict(size=6)
        ))
    
    fig.update_layout(
        title=f'Demand History & Forecast - {product_id}',
        xaxis_title='Date',
        yaxis_title='Demand',
        hovermode='x unified',
        height=400,
        showlegend=True,
        legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01)
    )
    
    return fig


def main():
    # Load data
    daily_demand, forecast, inventory = load_data()
    config = load_configuration()
    
    if daily_demand is None or forecast is None or inventory is None:
        st.stop()
    
    # Sidebar
    st.sidebar.header("📋 Configuration")
    
    # Show config
    lead_time = config['inventory']['lead_time_days']
    service_level = config['inventory']['service_level']
    
    st.sidebar.metric("Lead Time", f"{lead_time} days")
    st.sidebar.metric("Service Level", f"{service_level*100:.0f}%")
    
    st.sidebar.markdown("---")
    st.sidebar.header("🔍 Product Selection")
    
    # Get top products by total demand
    top_n = st.sidebar.slider("Number of top products to show", 10, 100, 50)
    top_products = inventory.nlargest(top_n, 'total_forecast')['StockCode'].tolist()
    
    # Product selector
    selected_product = st.sidebar.selectbox(
        "Select Product",
        options=top_products,
        index=0
    )
    
    # Main content
    col1, col2, col3, col4 = st.columns(4)
    
    # Get product metrics
    product_inv = inventory[inventory['StockCode'] == selected_product].iloc[0]
    
    with col1:
        st.metric(
            "Mean Daily Demand",
            f"{product_inv['mean_forecast']:.2f}",
            help="Average forecasted daily demand"
        )
    
    with col2:
        st.metric(
            "7-Day Forecast",
            f"{product_inv['expected_demand_7d']:.1f}",
            help="Expected demand over next 7 days"
        )
    
    with col3:
        st.metric(
            "Reorder Point",
            f"{product_inv['reorder_point']:.1f}",
            help="Recommended reorder point"
        )
    
    with col4:
        st.metric(
            "Safety Stock",
            f"{product_inv['safety_stock']:.1f}",
            help="Recommended safety stock level"
        )
    
    # Demand & Forecast Plot
    st.markdown("### 📈 Demand History & Forecast")
    fig = create_demand_forecast_plot(selected_product, daily_demand, forecast)
    st.plotly_chart(fig, use_container_width=True)
    
    # Additional metrics
    st.markdown("### 📊 Additional Metrics")
    col1, col2 = st.columns(2)
    
    with col1:
        st.metric("14-Day Expected Demand", f"{product_inv['expected_demand_14d']:.1f}")
        st.metric("30-Day Expected Demand", f"{product_inv['expected_demand_30d']:.1f}")
    
    with col2:
        st.metric("Suggested Order Quantity", f"{product_inv['suggested_order_qty']:.1f}")
        st.metric("Forecast Std Dev", f"{product_inv['std_forecast']:.2f}")
    
    # Top Products Table
    st.markdown("---")
    st.markdown(f"### 🏆 Top {top_n} Products by Expected Demand")
    
    display_cols = [
        'StockCode', 'mean_forecast', 'expected_demand_7d', 
        'reorder_point', 'safety_stock', 'suggested_order_qty'
    ]
    
    display_df = top_products_df = inventory.nlargest(top_n, 'expected_demand_7d')[display_cols].copy()
    display_df.columns = [
        'Product', 'Mean Daily', '7-Day Expected', 
        'Reorder Point', 'Safety Stock', 'Order Qty'
    ]
    
    # Format numbers
    for col in display_df.columns[1:]:
        display_df[col] = display_df[col].round(1)
    
    st.dataframe(display_df, use_container_width=True, height=400)
    
    # Summary Statistics
    st.markdown("---")
    st.markdown("### 📊 Portfolio Summary")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Total Products", f"{len(inventory):,}")
        st.metric("Total 7-Day Demand", f"{inventory['expected_demand_7d'].sum():,.0f}")
    
    with col2:
        st.metric("Avg Reorder Point", f"{inventory['reorder_point'].mean():.1f}")
        st.metric("Total Safety Stock", f"{inventory['safety_stock'].sum():,.0f}")
    
    with col3:
        st.metric("Avg Daily Demand", f"{inventory['mean_forecast'].mean():.2f}")
        st.metric("Total Order Qty", f"{inventory['suggested_order_qty'].sum():,.0f}")
    
    # Footer
    st.markdown("---")
    st.caption("Dynamic Demand Forecasting & Inventory Optimization Platform | MVP v0.1.0")


if __name__ == '__main__':
    main()

