# API Documentation

REST API documentation for the Demand Forecasting Service.

## Base URL

- **Local**: `http://localhost:8000`
- **Staging**: `https://api-staging.example.com`
- **Production**: `https://api.example.com`

## Interactive Documentation

- **Swagger UI**: `/docs`
- **ReDoc**: `/redoc`

## Authentication

Currently, the API is open. In production, add Bearer token authentication:

```bash
curl -H "Authorization: Bearer YOUR_TOKEN" https://api.example.com/api/v1/forecast/
```

## Endpoints

### Health Check

#### GET `/health`

Check API health status.

**Response 200**:
```json
{
  "status": "healthy",
  "timestamp": "2025-11-01T12:00:00",
  "version": "1.0.0",
  "model_loaded": true,
  "mlflow_connected": true
}
```

### Forecasting

#### POST `/api/v1/forecast/`

Generate demand forecasts for specific products.

**Request Body**:
```json
{
  "product_ids": ["85123A", "71053", "84406B"],
  "horizon": 7
}
```

**Response 200**:
```json
[
  {
    "product_id": "85123A",
    "forecasts": [
      {"date": "2025-11-02", "forecast": 12.5},
      {"date": "2025-11-03", "forecast": 12.5},
      ...
    ],
    "metadata": {
      "mean": 12.5,
      "std": 3.2,
      "total": 87.5
    }
  },
  ...
]
```

**Example**:
```bash
curl -X POST http://localhost:8000/api/v1/forecast/ \
  -H "Content-Type: application/json" \
  -d '{
    "product_ids": ["85123A"],
    "horizon": 7
  }'
```

#### POST `/api/v1/forecast/batch`

Generate forecasts for multiple or all products.

**Request Body**:
```json
{
  "products": null,  // null = all products
  "horizon": 7
}
```

**Response**: Same as `/forecast/`

#### GET `/api/v1/forecast/products`

List available products.

**Response 200**:
```json
{
  "products": ["85123A", "71053", "84406B", ...],
  "count": 1500
}
```

### Inventory Optimization

#### POST `/api/v1/inventory/optimize`

Get inventory recommendations for products.

**Request Body**:
```json
{
  "product_ids": ["85123A", "71053"],
  "lead_time_days": 7,
  "service_level": 0.95,
  "on_hand_inventory": {
    "85123A": 50,
    "71053": 20
  }
}
```

**Response 200**:
```json
[
  {
    "product_id": "85123A",
    "reorder_point": 120.5,
    "safety_stock": 35.2,
    "suggested_order_qty": 70.5,
    "expected_demand_7d": 87.5,
    "expected_demand_30d": 375.0
  },
  ...
]
```

**Example**:
```bash
curl -X POST http://localhost:8000/api/v1/inventory/optimize \
  -H "Content-Type: application/json" \
  -d '{
    "product_ids": ["85123A"],
    "lead_time_days": 7,
    "service_level": 0.95
  }'
```

#### GET `/api/v1/inventory/recommendations/{product_id}`

Get recommendation for a single product.

**Response 200**: Single inventory response object

### Metrics

#### GET `/metrics`

Prometheus metrics endpoint.

**Response**: Prometheus format metrics

## Error Responses

### 400 Bad Request
```json
{
  "detail": "Invalid request parameters"
}
```

### 404 Not Found
```json
{
  "detail": "No data found for specified products"
}
```

### 500 Internal Server Error
```json
{
  "detail": "Internal server error"
}
```

### 503 Service Unavailable
```json
{
  "detail": "Model not available"
}
```

## Rate Limiting

- **Development**: No limits
- **Production**: 100 requests/minute per IP

## Python Client Example

```python
import requests

BASE_URL = "http://localhost:8000"

# Get forecast
response = requests.post(
    f"{BASE_URL}/api/v1/forecast/",
    json={
        "product_ids": ["85123A", "71053"],
        "horizon": 7
    }
)
forecasts = response.json()

# Get inventory recommendations
response = requests.post(
    f"{BASE_URL}/api/v1/inventory/optimize",
    json={
        "product_ids": ["85123A"],
        "lead_time_days": 7,
        "service_level": 0.95
    }
)
recommendations = response.json()
```

## JavaScript Client Example

```javascript
const BASE_URL = "http://localhost:8000";

// Get forecast
const response = await fetch(`${BASE_URL}/api/v1/forecast/`, {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    product_ids: ["85123A", "71053"],
    horizon: 7
  })
});
const forecasts = await response.json();
```

## Testing the API

```bash
# Health check
curl http://localhost:8000/health

# List products
curl http://localhost:8000/api/v1/forecast/products

# Generate forecast
curl -X POST http://localhost:8000/api/v1/forecast/ \
  -H "Content-Type: application/json" \
  -d '{"product_ids": ["85123A"], "horizon": 7}'

# Get inventory recommendation
curl -X POST http://localhost:8000/api/v1/inventory/optimize \
  -H "Content-Type: application/json" \
  -d '{"product_ids": ["85123A"]}'
```

## Webhooks (Future)

Support for webhooks will be added to notify on:
- Model retraining completion
- Data drift detection
- Forecast generation

## SDK (Future)

Official Python SDK coming soon:

```python
from demand_forecast_sdk import ForecastClient

client = ForecastClient(api_key="YOUR_KEY")
forecasts = client.get_forecast(product_ids=["85123A"], horizon=7)
```

---

For detailed schemas, visit `/docs` when the API is running.

