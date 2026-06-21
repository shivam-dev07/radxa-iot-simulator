#!/usr/bin/env python3
import urllib.request, json

token_hex = "70484a76367533527a5f7676674c493472744678386a4b39767179376b59345665557a4b6a684875336255694636372d70763044585f4d475977486730616c59673441636e6a70667a385564482d2d5f76324f546f673d3d"
token = bytes.fromhex(token_hex).decode()

# Check what data exists for machine measurement
q = 'from(bucket:"sensor_data")|>range(start:-7d)|>filter(fn:(r)=>r._measurement=="machine")|>group(columns:["_field"])|>last()|>limit(n:30)'
data = json.dumps({"query": q, "dialect": {"annotations": ["datatype", "group", "default"]}}).encode()
req = urllib.request.Request(
    'http://localhost:8086/api/v2/query?org=iot',
    data=data,
    headers={'Authorization': f'Token {token}', 'Content-Type': 'application/json', 'Accept': 'application/csv'}
)
with urllib.request.urlopen(req) as r:
    print("=== Machine measurement fields ===")
    print(r.read().decode()[:1000])
