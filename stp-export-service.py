#!/usr/bin/env python3
"""
STP Data Export Service — Excel/CSV export for the STP Monitoring Dashboard.
Listens on port 8090, provides REST endpoints that Grafana can link to.
"""
import json
import csv
import io
import os
import time
import urllib.request
import urllib.error
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime, timedelta

INFLUX_URL = "http://localhost:8086"
INFLUX_TOKEN = "YOUR...INUXDB_TOKEN"  # TODO: replace with your actual InfluxDB token
INFLUX_ORG = "iot"
INFLUX_BUCKET = "sensor_data"

PLANTS = ["stp-south-01", "stp-north-01", "stp-east-01", "stp-west-01", "stp-newcity-01"]

PARAMETER_GROUPS = {
    "Effluent Quality": ["effluent_ph", "effluent_bod", "effluent_cod", "effluent_tss",
                         "effluent_do", "effluent_turbidity_ntu", "effluent_nh3n", "effluent_po4p"],
    "Inlet Quality": ["inlet_ph", "inlet_bod", "inlet_cod", "inlet_tss", "inlet_do"],
    "Aeration": ["aeration_do", "aeration_temp", "aeration_ph", "aeration_orp_mv"],
    "Secondary": ["secondary_ph", "secondary_tss", "secondary_do"],
    "Performance": ["efficiency_pct", "compliance_score", "flow_mld", "energy_kwh", "mlss_mgl", "svi"]
}


def influx_query(flux_query):
    """Execute a Flux query against InfluxDB and return results."""
    data = json.dumps({"query": flux_query}).encode()
    req = urllib.request.Request(
        f"{INFLUX_URL}/api/v2/query?org={INFLUX_ORG}",
        data=data,
        headers={
            "Authorization": f"Token {INFLUX_TOKEN}",
            "Content-Type": "application/json",
            "Accept": "application/csv",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode()
    except urllib.error.HTTPError as e:
        return f"ERROR: {e.code} {e.read().decode()[:200]}"


def build_flux_query(plant_ids, fields, duration_hours=24):
    """Build a Flux query for the given parameters."""
    plant_filter = " or ".join([f'r.plant_id == "{p}"' for p in plant_ids])
    field_filter = " or ".join([f'r._field == "{f}"' for f in fields])
    return f'''
from(bucket: "{INFLUX_BUCKET}")
  |> range(start: -{duration_hours}h)
  |> filter(fn: (r) => r._measurement == "stp" and ({plant_filter}) and ({field_filter}))
  |> pivot(rowKey: ["_time", "plant_id", "status"], columnKey: ["_field"], valueColumn: "_value")
  |> rename(columns: {{_time: "timestamp"}})
  |> sort(columns: ["timestamp"])
'''


def parse_influx_csv(csv_text):
    """Parse InfluxDB CSV response into a list of dicts."""
    if csv_text.startswith("ERROR"):
        return [{"error": csv_text}]

    lines = csv_text.strip().split("\n")
    if len(lines) < 2:
        return []

    # First line is annotation, second is header, rest is data
    reader = csv.DictReader(lines[1:])
    rows = []
    for row in reader:
        # Filter out internal columns
        clean = {k: v for k, v in row.items()
                 if k not in ("result", "table", "_start", "_stop", "_measurement")}
        rows.append(clean)
    return rows


class ExportHandler(BaseHTTPRequestHandler):
    def _send_json(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def _send_csv(self, csv_text, filename):
        self.send_response(200)
        self.send_header("Content-Type", "text/csv")
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(csv_text.encode())

    def _send_html(self, html, filename):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(html.encode())

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        if self.path == "/":
            self._send_html(self._index_html(), "index.html")
        elif self.path == "/health":
            self._send_json({"status": "ok", "service": "STP Export Service"})
        elif self.path == "/api/plants":
            self._send_json({"plants": PLANTS})
        elif self.path == "/api/groups":
            self._send_json({"groups": PARAMETER_GROUPS})
        elif self.path.startswith("/export"):
            self._handle_export()
        elif self.path.startswith("/report"):
            self._handle_report()
        else:
            self._send_json({"error": "Not found"}, 404)

    def _handle_export(self):
        import urllib.parse
        params = urllib.parse.parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "")
        plant_ids = params.get("plants", PLANTS)
        group = params.get("group", ["Performance"])[0]
        hours = int(params.get("hours", ["24"])[0])
        fmt = params.get("format", ["csv"])[0]

        if group in PARAMETER_GROUPS:
            fields = PARAMETER_GROUPS[group]
        else:
            fields = list(PARAMETER_GROUPS.keys())

        if isinstance(plant_ids, str):
            plant_ids = [plant_ids]

        csv_text = self._fetch_and_build_csv(plant_ids, fields, hours)

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"stp_report_{group}_{ts}.{fmt}"

        if fmt == "csv":
            self._send_csv(csv_text, filename)
        else:
            # Return as downloadable text if format not supported
            self._send_json({"csv": csv_text, "filename": filename})

    def _handle_report(self):
        """Generate a comprehensive compliance report."""
        import urllib.parse
        params = urllib.parse.parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "")
        hours = int(params.get("hours", ["24"])[0])

        # Get latest data for each plant
        report_sections = []

        for plant in PLANTS:
            flux = f'''
from(bucket: "{INFLUX_BUCKET}")
  |> range(start: -{hours}h)
  |> filter(fn: (r) => r._measurement == "stp" and r.plant_id == "{plant}")
  |> last()
  |> pivot(rowKey: ["plant_id", "status"], columnKey: ["_field"], valueColumn: "_value")
'''
            csv_text = influx_query(flux)
            rows = parse_influx_csv(csv_text)
            if rows:
                report_sections.append({"plant": plant, "data": rows[0]})

        plant_cards = ""
        compliance_issues = []
        for section in report_sections:
            data = section["data"]
            plant = section["plant"]
            status = data.get("status", "unknown")
            eff = data.get("efficiency_pct", "N/A")
            compliance = data.get("compliance_score", "N/A")
            bod = data.get("effluent_bod", "N/A")
            cod = data.get("effluent_cod", "N/A")
            tss = data.get("effluent_tss", "N/A")
            ph = data.get("effluent_ph", "N/A")
            do_val = data.get("effluent_do", "N/A")
            flow = data.get("flow_mld", "N/A")
            energy = data.get("energy_kwh", "N/A")

            # Compliance check
            issues = []
            try:
                if float(bod) > 30: issues.append(f"BOD {bod} > 30 mg/L")
            except: pass
            try:
                if float(cod) > 250: issues.append(f"COD {cod} > 250 mg/L")
            except: pass
            try:
                if float(tss) > 50: issues.append(f"TSS {tss} > 50 mg/L")
            except: pass
            try:
                if float(ph) < 6.0 or float(ph) > 9.0: issues.append(f"pH {ph} out of range (6-9)")
            except: pass
            try:
                if float(do_val) < 2.0: issues.append(f"DO {do_val} < 2.0 mg/L")
            except: pass

            if issues:
                compliance_issues.append({"plant": plant, "issues": issues})

            status_color = {"operational": "green", "alarm": "red", "maintenance": "orange",
                           "standby": "gray"}.get(status, "gray")

            plant_cards += f'''
            <div style="border:1px solid #333; border-radius:8px; padding:12px; margin:8px 0;
                        background:linear-gradient(135deg, #1a1a2e, #16213e);">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <h3 style="margin:0; color:#4fc3f7;">{plant.upper().replace("STP-", "STP ")}</h3>
                    <span style="background:{status_color}; color:#fff; padding:2px 12px; border-radius:12px;
                                 font-size:12px; text-transform:uppercase;">{status}</span>
                </div>
                <div style="display:grid; grid-template-columns:1fr 1fr 1fr 1fr; gap:8px; margin-top:10px;
                            font-size:13px;">
                    <div><span style="color:#888;">Efficiency</span><br><b>{eff}%</b></div>
                    <div><span style="color:#888;">Compliance</span><br><b>{compliance}%</b></div>
                    <div><span style="color:#888;">Flow</span><br><b>{flow} MLD</b></div>
                    <div><span style="color:#888;">Energy</span><br><b>{energy} kWh</b></div>
                    <div><span style="color:#888;">Eff. BOD</span><br><b style="color:{"red" if issues else "#4caf50"};">{bod} mg/L</b></div>
                    <div><span style="color:#888;">Eff. COD</span><br><b>{cod} mg/L</b></div>
                    <div><span style="color:#888;">Eff. TSS</span><br><b>{tss} mg/L</b></div>
                    <div><span style="color:#888;">Eff. pH</span><br><b>{ph}</b></div>
                </div>
            </div>'''

        # Compliance issues section
        issues_html = ""
        if compliance_issues:
            for issue in compliance_issues:
                for i in issue["issues"]:
                    issues_html += f'<div style="color:#ff5252; margin:4px 0;">⚠ {issue["plant"]}: {i}</div>'
        else:
            issues_html = '<div style="color:#4caf50;">✓ All plants within compliance limits</div>'

        html = f'''<!DOCTYPE html>
<html><head>
<title>STP Compliance Report</title>
<style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
           background: #0d1117; color: #c9d1d9; margin: 20px; }}
    h1 {{ color: #58a6ff; }}
    .header {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:20px; }}
    .timestamp {{ color: #8b949e; font-size:14px; }}
    .compliance-box {{ border:1px solid #333; border-radius:8px; padding:16px; margin:16px 0;
                      background:#161b22; }}
    .compliance-box h2 {{ margin-top:0; color:#f0883e; }}
    .btn {{ display:inline-block; padding:8px 16px; background:#238636; color:#fff; text-decoration:none;
           border-radius:6px; font-size:14px; margin:4px; }}
    .btn:hover {{ background:#2ea043; }}
</style></head><body>
<div class="header">
    <h1>📋 STP Compliance Report</h1>
    <div class="timestamp">Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}<br>
    Period: Last {hours}h</div>
</div>
<div class="compliance-box">
    <h2>⚠ Compliance Issues / Alerts</h2>
    {issues_html}
</div>
<h2>Plant Status Overview</h2>
{plant_cards}
<div style="margin-top:20px;">
    <a href="/export?group=Effluent+Quality&hours={hours}" class="btn">📥 Export Effluent Quality (CSV)</a>
    <a href="/export?group=Performance&hours={hours}" class="btn">📥 Export Performance (CSV)</a>
    <a href="/export?group=Aeration&hours={hours}" class="btn">📥 Export Aeration (CSV)</a>
</div>
</body></html>'''
        self._send_html(html, f"stp_compliance_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html")

    def _fetch_and_build_csv(self, plant_ids, fields, hours):
        flux = build_flux_query(plant_ids, fields, hours)
        csv_text = influx_query(flux)
        rows = parse_influx_csv(csv_text)

        if not rows:
            return "timestamp,plant_id,status," + ",".join(fields) + "\n"

        output = io.StringIO()
        writer = csv.writer(output)

        # Header
        all_keys = ["timestamp", "plant_id", "status"] + [f for f in fields if f in rows[0]]
        writer.writerow(all_keys)

        for row in rows:
            writer.writerow([row.get(k, "") for k in all_keys])

        return output.getvalue()

    def _index_html(self):
        groups_options = "".join(
            f'<option value="{g}">{g}</option>' for g in PARAMETER_GROUPS
        )
        plants_options = "".join(
            f'<option value="{p}" selected>{p.replace("stp-", "STP ").replace("-", " ").title()}</option>'
            for p in PLANTS
        )
        return f'''<!DOCTYPE html>
<html><head>
<title>STP Data Export</title>
<style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
           background: #0d1117; color: #c9d1d9; max-width: 800px; margin: 40px auto; padding: 0 20px; }}
    h1 {{ color: #58a6ff; }}
    .card {{ background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 20px; margin: 16px 0; }}
    label {{ display: block; margin: 12px 0 4px; color: #8b949e; }}
    select, input, button {{ width: 100%; padding: 8px 12px; background: #0d1117; color: #c9d1d9;
               border: 1px solid #30363d; border-radius: 6px; font-size: 14px; }}
    button {{ background: #238636; border: none; color: #fff; cursor: pointer; margin-top: 16px; }}
    button:hover {{ background: #2ea043; }}
    a {{ color: #58a6ff; text-decoration: none; }}
    .links {{ display: flex; gap: 10px; flex-wrap: wrap; }}
    .links a {{ background: #21262d; padding: 8px 16px; border-radius: 6px; border: 1px solid #30363d; }}
</style></head><body>
<h1>🌊 STP Data Export Service</h1>
<div class="card">
    <h2>Download Data</h2>
    <form id="export-form" action="/export" method="get" target="_blank">
        <label>Parameter Group</label>
        <select name="group">{groups_options}</select>
        <label>Time Range (hours)</label>
        <select name="hours"><option value="1">Last 1 hour</option><option value="6">Last 6 hours</option><option value="24" selected>Last 24 hours</option><option value="72">Last 3 days</option><option value="168">Last 7 days</option></select>
        <label>Format</label>
        <select name="format"><option value="csv">CSV</option></select>
        <button type="submit">📥 Download CSV</button>
    </form>
</div>
<div class="card">
    <h2>Quick Links</h2>
    <div class="links">
        <a href="/report?hours=1">📋 Compliance Report (1h)</a>
        <a href="/report?hours=24">📋 Compliance Report (24h)</a>
        <a href="/export?group=Performance&hours=1">📊 Latest Performance</a>
        <a href="/export?group=Effluent+Quality&hours=1">💧 Latest Effluent</a>
        <a href="/export?group=Effluent+Quality&hours=24">💧 Effluent (24h)</a>
    </div>
</div>
<div style="text-align:center; margin-top:40px; color:#8b949e; font-size:13px;">
    STP Export Service v1.0 — Part of IoT Monitoring Stack<br>
    Data source: InfluxDB sensor_data bucket
</div>
</body></html>'''

    def log_message(self, format, *args):
        print(f"[STP Export] {args[0]}")


def main():
    port = 8090
    server = HTTPServer(("0.0.0.0", port), ExportHandler)
    print(f"STP Export Service running on http://0.0.0.0:{port}")
    print(f"  Health: http://localhost:{port}/health")
    print(f"  Export: http://localhost:{port}/export?group=Performance&hours=1")
    print(f"  Report: http://localhost:{port}/report?hours=24")

    # Save PID for management
    with open("/tmp/stp-export-service.pid", "w") as f:
        f.write(str(os.getpid()))

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")


if __name__ == "__main__":
    main()
