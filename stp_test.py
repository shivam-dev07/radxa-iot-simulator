#!/usr/bin/env python3
"""STP Data Export Service."""
import http.server, base64, urllib.request, urllib.parse
from datetime import datetime, timezone

# InfluxDB credentials
INFLUX_TOKEN=base64..."
INFLUX_URL = "http://localhost:8086/api/v2/query?org=iot"
BUCKET = "sensor_data"
