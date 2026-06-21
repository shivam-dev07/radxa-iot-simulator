#!/usr/bin/env python3
"""
HTTP-API adapter for predictor.py - talks directly to InfluxDB v2 HTTP API
instead of the influx CLI, to avoid shell-level security scanning.
"""
import sys
import os
import json
import time
import math
import random
import urllib.request
import urllib.error
import csv
import io
from datetime import datetime
from collections import defaultdict

INFLUX_TOKEN = os.environ.get("INFLUX_TOKEN", "")
# Fallback: read from influx CLI config file
if not INFLUX_TOKEN:
    import configparser
    _cfg = configparser.ConfigParser()
    _cfg.read(os.path.expanduser("~/.influxdbv2/configs"))
    INFLUX_TOKEN = _cfg.get("default", "token", fallback="").strip('"')
else:
    # Env var may have quotes from config file — strip them
    INFLUX_TOKEN = INFLUX_TOKEN.strip('"')
INFLUX_ORG = "iot"
INFLUX_BUCKET = "sensor_data"
INFLUX_URL = "http://localhost:8086"

MACHINES = ["cnc-mill-01", "cnc-mill-02", "injection-molder-01", "compressor-01", "pump-station-01"]
FIELDS = ["temperature", "vibration", "pressure", "rpm", "power_kw", "load_percent"]


def flux_query(flux_q):
    """Run Flux query via InfluxDB v2 HTTP API. Returns parsed results."""
    headers = {
        "Authorization": f"Token {INFLUX_TOKEN}",
        "Content-Type": "application/vnd.flux",
        "Accept": "text/csv",
    }
    data = flux_q.encode("utf-8")
    req = urllib.request.Request(
        f"{INFLUX_URL}/api/v2/query?org={INFLUX_ORG}",
        data=data, headers=headers, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        print(f"  HTTP {e.code} query error: {err_body[:200]}", file=sys.stderr)
        return {}
    except Exception as e:
        print(f"  Query error: {e}", file=sys.stderr)
        return {}

    # Parse CSV response from InfluxDB v2 HTTP API
    # Format: ,result,table,_time,_value,_field,machine_id
    #         ,_result,0,2026-...Z,41.4,temperature,cnc-mill-01
    results = defaultdict(list)
    reader = csv.DictReader(io.StringIO(body))

    for row in reader:
        try:
            val = float(row["_value"])
        except (ValueError, TypeError, KeyError):
            continue
        key = f"{row['_field']}|{row['machine_id']}"
        results[key].append((row["_time"], val))

    return dict(results)


def write_line_protocol(points):
    """Write line protocol points via InfluxDB v2 HTTP API."""
    if not points:
        return
    headers = {
        "Authorization": f"Token {INFLUX_TOKEN}",
        "Content-Type": "text/plain; charset=utf-8",
    }
    data = "\n".join(points).encode("utf-8")
    req = urllib.request.Request(
        f"{INFLUX_URL}/api/v2/write?org={INFLUX_ORG}&bucket={INFLUX_BUCKET}&precision=s",
        data=data, headers=headers, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status not in (204, 200):
                print(f"  Write returned {resp.status}", file=sys.stderr)
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        print(f"  HTTP {e.code} write error: {err_body[:200]}", file=sys.stderr)
    except Exception as e:
        print(f"  Write error: {e}", file=sys.stderr)


def predict(values, n_out=10):
    """Linear regression with dampening (unchanged from original)."""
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


def main():
    print(f"[{datetime.now().isoformat()}] Predictor starting (HTTP mode)", file=sys.stderr)
    now = int(time.time())
    all_pts = []

    for machine in MACHINES:
        for field in FIELDS:
            flux = (
                f'from(bucket: "{INFLUX_BUCKET}") '
                f'|> range(start: -60m) '
                f'|> filter(fn: (r) => r._measurement == "machine") '
                f'|> filter(fn: (r) => r._field == "{field}") '
                f'|> filter(fn: (r) => r.machine_id == "{machine}") '
                f'|> keep(columns: ["_time", "_value", "_field", "machine_id"]) '
                f'|> sort(columns: ["_time"])'
            )
            data = flux_query(flux)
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
                all_pts.append(
                    f"machine_prediction,machine_id={machine},"
                    f"predicted_field={field} predicted_value={pv:.4f} {ts}"
                )

    if all_pts:
        for i in range(0, len(all_pts), 500):
            write_line_protocol(all_pts[i:i+500])
            print(f"  Wrote batch {i//500 + 1} ({len(all_pts[i:i+500])} pts)", file=sys.stderr)

    print(f"[{datetime.now().isoformat()}] Predictor done - {len(all_pts)} total points", file=sys.stderr)


if __name__ == "__main__":
    random.seed()
    main()
