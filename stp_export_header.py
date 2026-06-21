#!/usr/bin/env python3
"""STP Data Export Service."""
import http.server, base64, urllib.request, urllib.parse
from datetime import datetime, timezone

# InfluxDB credentials
TOKEN_B64='cEhKdjZ1M1J6X3Z2Z0xJNHJ0Rng4aks5dnF5N2tZNFZlVXpLamhIdTNiVWlGNjctcHYwRFhfTUdZd0hnMGFsWWc0QWNuanBmejhVZEgtLV92Mk9Ub2c9PQ=='
INFLUX_TOKEN=base64...e()
INFLUX_URL = "http://localhost:8086/api/v2/query?org=iot"
BUCKET = "sensor_data"
