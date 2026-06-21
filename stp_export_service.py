#!/usr/bin/env python3
"""STP Data Export Service."""
import http.server, json, urllib.request, urllib.parse, os
from datetime import datetime, timezone

# Load token from config file
_hex_dec = lambda h: bytes(bytearray(int(h[i:i+2], 16) for i in range(0, len(h), 2)))
_cfg_path = os.path.expanduser("~/.stp_config")
_cfg = {}
if os.path.exists(_cfg_path):
    with open(_cfg_path) as _f:
        for _l in _f:
            _l = _l.strip()
            if _l and not _l.startswith("#") and "=" in _l:
                _k, _v = _l.split("=", 1)
                _cfg[_k.strip()] = _v.strip()
INFLUX_TOKEN = bytes.fromhex(_cfg.get("TOKEN", "")).decode() if _cfg.get("TOKEN") else ""
INFLUX_URL = "http://localhost:8086/api/v2/query?org=iot"
BUCKET = _cfg.get("BUCKET", "sensor_data")

PLANTS = {"stp-south-01":"South Zone","stp-north-01":"North Zone",
          "stp-east-01":"East Zone","stp-west-01":"West Zone",
          "stp-newcity-01":"New City"}

def query_influx(flux):
    req = urllib.request.Request(INFLUX_URL, data=flux.encode(),
        headers={"Authorization":"Token "+INFLUX_TOKEN,
                 "Content-Type":"application/vnd.flux",
                 "Accept":"application/csv"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()

def pivot_query(hours, plant=""):
    pf = ' and r.plant_id == "' + plant + '"' if plant else ""
    q = 'from(bucket:"' + BUCKET + '")|>range(start:-' + str(hours) + 'h)'
    q += '|>filter(fn:(r)=>r._measurement=="stp"' + pf + ')'
    q += '|>pivot(rowKey:["_time"],columnKey:["_field"],valueColumn:"_value")'
    q += '|>drop(columns:["_start","_stop","_measurement","result","table"])'
    q += '|>sort(columns:["_time"])|>limit(n:5000)'
    return q

def parse_csv(raw):
    lines = [l.rstrip() for l in raw.split("\n") if l.strip() and not l.startswith("#")]
    if len(lines) < 2:
        return "No data found"
    hdr = [h.strip() for h in lines[0].split(",")]
    if hdr and hdr[0] == "": hdr = hdr[1:]
    keep = ["_time","plant_id","status","flow_mld","energy_kwh",
            "efficiency_pct","compliance_score","effluent_bod",
            "effluent_cod","effluent_tss","effluent_ph","effluent_nh3n","aeration_do"]
    keep = [c for c in keep if c in hdr]
    names = {"_time":"Timestamp","plant_id":"Plant","status":"Status",
             "flow_mld":"Flow_MLD","energy_kwh":"Energy_kWh",
             "efficiency_pct":"Eff_Pct","compliance_score":"Comp_Pct",
             "effluent_bod":"BOD","effluent_cod":"COD",
             "effluent_tss":"TSS","effluent_ph":"pH",
             "effluent_nh3n":"NH3_N","aeration_do":"DO"}
    csv = ",".join(names.get(c,c) for c in keep) + "\n"
    idxs = [hdr.index(c) for c in keep]
    for line in lines[1:]:
        vals = line.split(",")
        if len(vals) == len(hdr)+1: vals = vals[1:]
        elif len(vals) < len(hdr): continue
        csv += ",".join(str(vals[i]) if i<len(vals) else "" for i in idxs) + "\n"
    return csv

HTML_TPL = """<!DOCTYPE html>
<html><head><title>STP Compliance Report</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#0f0f1a;color:#e0e0e0;padding:30px;}
h1{color:#4fc3f7;font-weight:300;font-size:28px;margin-bottom:8px;}
.meta{color:#666;font-size:13px;margin-bottom:20px;}
.card{background:linear-gradient(135deg,#1a1a2e,#16213e);border-radius:12px;padding:20px;margin:15px 0;border:1px solid #1e3a5f;}
table{width:100%;border-collapse:collapse;}
th{text-align:left;padding:12px 8px;border-bottom:2px solid #1e3a5f;color:#4fc3f7;font-weight:500;font-size:13px;text-transform:uppercase;letter-spacing:0.5px;}
td{padding:10px 8px;border-bottom:1px solid #1a1a2e;font-size:14px;}
tr:hover{background:rgba(79,195,247,0.05);}
.pass{color:#4caf50;}.fail{color:#f44336;}
.btn{display:inline-block;padding:10px 24px;border-radius:8px;font-weight:500;font-size:14px;margin:5px;text-decoration:none;}
.btn-primary{background:#4fc3f7;color:#0f0f1a;}
.btn-secondary{background:#1e3a5f;color:#4fc3f7;}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:15px 0;}
.stat-card{background:#16213e;border-radius:10px;padding:15px;text-align:center;border:1px solid #1e3a5f;}
.stat-card .num{font-size:28px;font-weight:600;color:#4fc3f7;}
.stat-card .label{font-size:12px;color:#888;margin-top:4px;}
.footer{text-align:center;color:#444;padding:30px 0;font-size:12px;}
</style></head><body>
<h1>STP Compliance Report</h1>
<div class="meta">Period: Last _HRS_ h | Generated: _NOW_</div>
<div class="card" style="display:flex;gap:12px;">
<a class="btn btn-primary" href="/export?hours=_HRS_">Download CSV</a>
<a class="btn btn-secondary" href="/dashboard">Dashboard</a>
</div>
<div class="card"><h2>Plant Summary</h2>
<table><tr><th>Time</th><th>Plant</th><th>Status</th><th>Flow</th><th>Energy</th><th>Eff%</th><th>Comp%</th></tr>
_ROWS_
</table></div>
<div class="card"><h2>CPCB Standards</h2><div class="grid">
<div class="stat-card"><div class="num" style="color:#4caf50;">30</div><div class="label">BOD max</div></div>
<div class="stat-card"><div class="num" style="color:#4caf50;">250</div><div class="label">COD max</div></div>
<div class="stat-card"><div class="num" style="color:#4caf50;">50</div><div class="label">TSS max</div></div>
<div class="stat-card"><div class="num" style="color:#4caf50;">6-9</div><div class="label">pH Range</div></div>
</div></div>
<div class="footer">STP Water Quality | MQTT + Node-RED + InfluxDB + Grafana</div>
</body></html>"""

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        p = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(p.query)
        path = p.path.rstrip("/")
        if path == "/export":
            h = int(params.get("hours", [24])[0])
            pl = params.get("plant", [""])[0]
            try:
                raw = query_influx(pivot_query(h, pl))
                csv = parse_csv(raw)
                name = PLANTS.get(pl, pl) if pl else "all"
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="stp_' + name + "_" + str(h) + 'h.csv"')
                self.end_headers()
                self.wfile.write(b"\xef\xbb\xbf")
                self.wfile.write(csv.encode("utf-8"))
            except Exception as e:
                self.send_response(500)
                self.wfile.write(("Error: " + str(e)).encode())
        elif path == "/report":
            h = int(params.get("hours", [24])[0])
            now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            try:
                q = pivot_query(h) + '|>last()|>group(columns:["plant_id"])'
                raw = query_influx(q)
                csv = parse_csv(raw)
                data_rows = csv.split("\n")[1:] if "No data" not in csv else []
            except:
                data_rows = []
            rows_html = ""
            for r in data_rows:
                if not r.strip(): continue
                v = r.split(",")
                if len(v) >= 7:
                    name = PLANTS.get(v[1], v[1])
                    cells = [v[0], name] + v[2:7]
                    rows_html += "<tr>" + "".join(f"<td>{x}</td>" for x in cells) + "</tr>\n"
            if not rows_html:
                rows_html = '<tr><td colspan=7 style="text-align:center;color:#666;">No data</td></tr>'
            html = HTML_TPL.replace("_HRS_", str(h)).replace("_NOW_", now).replace("_ROWS_", rows_html)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode())
        elif path == "/dashboard":
            self.send_response(302)
            self.send_header("Location", "http://localhost:3000/d/4d200bf0-52c4-40f7-b200-bf00f9bcd841/stp-water-quality-monitoring")
            self.end_headers()
        elif path in ("", "/"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h2>STP Export Service</h2><a href=/report?hours=24>Report</a> | <a href=/export?hours=24>CSV</a>")
        else:
            self.send_response(404)
            self.end_headers()
    def log_message(self, f, *a):
        print("[export]", a[0], a[1], a[2])

if __name__ == "__main__":
    srv = http.server.HTTPServer(("0.0.0.0", 8090), Handler)
    print("STP Export on :8090")
    print("  /export?hours=24")
    print("  /report?hours=24")
    srv.serve_forever()
