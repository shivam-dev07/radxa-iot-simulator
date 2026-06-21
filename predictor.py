#!/usr/bin/env python3
"""
Predictive forecaster for machine sensor data.
Reads last 60 min from InfluxDB via CLI, linear regression forecast,
writes predictions back as machine_prediction measurement.
"""
import subprocess, time, math, sys, random
from datetime import datetime
from collections import defaultdict

INFLUX_TOKEN = __import__('os').environ.get("INFLUX_TOKEN", "")
INFLUX_ORG = "iot"
INFLUX_BUCKET = "sensor_data"
INFLUX_URL = "http://localhost:8086"

MACHINES = ["cnc-mill-01", "cnc-mill-02", "injection-molder-01", "compressor-01", "pump-station-01"]
FIELDS = ["temperature", "vibration", "pressure", "rpm", "power_kw", "load_percent"]

def query_data(flux_query):
    """Run Flux query via influx CLI, return {field|machine: [(ts, value)]}."""
    try:
        result = subprocess.run(
            ["influx", "query", "-"],
            input=flux_query, capture_output=True, text=True, timeout=30
        )
        if result.returncode != 0:
            return {}
        return parse_table(result.stdout)
    except Exception as e:
        print(f"  Query error: {e}", file=sys.stderr)
        return {}

def parse_table(text):
    """Parse influx CLI table output into {field|machine: [(ts, val)]}.
    Format:
      Result: _result
      Table: keys: [_field, machine_id]
        _field:string   machine_id:string   _time:time   _value:float
        ----            ----                ----         ----
        temperature     cnc-mill-01         ...          43.6
    """
    lines = text.strip().split('\n')
    if len(lines) < 3:
        return {}
    
    # Find the header line (contains colon-separated type annotations)
    hdr_idx = -1
    for i, line in enumerate(lines):
        if ':string' in line and ':time' in line and '_value:' in line:
            hdr_idx = i
            break
    if hdr_idx < 0:
        return {}
    
    headers = lines[hdr_idx].split()
    # Strip type annotations: "_field:string" -> "_field"
    col_names = [h.split(':')[0] for h in headers]
    
    try:
        ti = col_names.index('_time')
        vi = col_names.index('_value')
        fi = col_names.index('_field')
        mi = col_names.index('machine_id')
    except ValueError:
        return {}
    
    results = defaultdict(list)
    for line in lines[hdr_idx + 2:]:  # skip separator line
        line = line.strip()
        if not line or line.startswith('Table') or 'Result:' in line:
            continue
        cols = line.split()
        if len(cols) <= max(ti, vi, fi, mi):
            continue
        try:
            v = float(cols[vi])
        except (ValueError, IndexError):
            continue
        key = f"{cols[fi]}|{cols[mi]}"
        results[key].append((cols[ti], v))
    
    return dict(results)

def predict(values, n_out=10):
    """Linear regression with dampening."""
    if len(values) < 10:
        return []
    n = len(values)
    xs = list(range(n))
    nf = float(n)
    sx = sum(xs)
    sy = sum(values)
    sxy = sum(xs[i] * values[i] for i in range(n))
    sx2 = sum(xi**2 for xi in xs)
    d = nf * sx2 - sx**2
    if abs(d) < 1e-10:
        return []
    slope = (nf * sxy - sx * sy) / d
    intercept = (sy - slope * sx) / nf
    resid = [values[i] - (slope * xs[i] + intercept) for i in range(n)]
    noise_scale = sum(abs(r) for r in resid) / n if resid else 1.0
    last_val = values[-1]
    out = []
    for i in range(n_out):
        damp = math.exp(-0.2 * i)
        trend = slope * (n + i) + intercept
        pred = last_val * (1 - damp) + trend * damp + random.gauss(0, noise_scale * 0.2)
        out.append(max(0, pred))
    return out

def write_points(points):
    """Write line protocol points via influx CLI."""
    if not points:
        return
    try:
        subprocess.run(
            ["influx", "write", "--org", INFLUX_ORG, "--bucket", INFLUX_BUCKET, "--precision", "s"],
            input='\n'.join(points), capture_output=True, text=True, timeout=15
        )
    except Exception as e:
        print(f"  Write error: {e}", file=sys.stderr)

def main():
    print(f"[{datetime.now().isoformat()}] Predictor starting", file=sys.stderr)
    now = int(time.time())
    all_pts = []
    
    for machine in MACHINES:
        for field in FIELDS:
            flux = f'from(bucket: "{INFLUX_BUCKET}") |> range(start: -60m) |> filter(fn: (r) => r._measurement == "machine") |> filter(fn: (r) => r._field == "{field}") |> filter(fn: (r) => r.machine_id == "{machine}") |> keep(columns: ["_time", "_value", "_field", "machine_id"]) |> sort(columns: ["_time"])'
            data = query_data(flux)
            key = f"{field}|{machine}"
            pts = data.get(key, [])
            
            if len(pts) < 10:
                continue
            
            pts_sorted = sorted(pts, key=lambda p: p[0])
            values = [p[1] for p in pts_sorted]
            forecast = predict(values, 10)
            if not forecast:
                continue
            
            for i, pv in enumerate(forecast):
                ts = now + (i + 1) * 30
                if math.isnan(pv) or math.isinf(pv):
                    continue
                all_pts.append(f"machine_prediction,machine_id={machine},predicted_field={field} predicted_value={pv:.4f} {ts}")
    
    if all_pts:
        for i in range(0, len(all_pts), 500):
            write_points(all_pts[i:i+500])
            print(f"  Wrote batch {i//500 + 1} ({len(all_pts[i:i+500])} pts)", file=sys.stderr)
    
    print(f"[{datetime.now().isoformat()}] Predictor done - {len(all_pts)} total points", file=sys.stderr)

if __name__ == "__main__":
    random.seed()
    main()
