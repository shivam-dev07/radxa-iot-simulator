#!/usr/bin/env python3
import urllib.request, json, base64

creds = base64.b64encode(b"admin:admin").decode()
headers = {'Authorization': f'Basic {creds}'}

# List all datasources
req = urllib.request.Request('http://localhost:3000/api/datasources', headers=headers)
with urllib.request.urlopen(req) as r:
    dss = json.loads(r.read())
    if not dss:
        print("NO DATASOURCES EXIST!")
    else:
        for ds in dss:
            print(f"  id={ds['id']} name={ds['name']} type={ds['type']} uid={ds['uid']} default={ds.get('isDefault')}")
