import urllib.request
import json
import urllib.error

BASE = "http://localhost:8000"

def req(path, method="GET", body=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body else None
    r = urllib.request.Request(f"{BASE}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.getcode(), json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())

# 1. Login or register owner
code, res = req("/auth/login", "POST", {"email": "testowner@trustcloud.io", "password": "Password123!"})
if code != 200:
    code, res = req("/auth/register", "POST", {"email": "testowner@trustcloud.io", "password": "Password123!", "name": "Test Owner", "role": "owner"})
owner_token = res.get("access_token")

# 2. Login or register consumer
code, res = req("/auth/login", "POST", {"email": "testconsumer@trustcloud.io", "password": "Password123!"})
if code != 200:
    code, res = req("/auth/register", "POST", {"email": "testconsumer@trustcloud.io", "password": "Password123!", "name": "Test Consumer", "role": "consumer"})
consumer_token = res.get("access_token")

# 3. Test Owner attempting admin audit-all -> MUST BE 403
code_owner_audit, _ = req("/admin/audit-all", "POST", token=owner_token)
print("Owner accessing /admin/audit-all (expect 403):", code_owner_audit)

# 4. Test Owner attempting admin report -> MUST BE 403
code_owner_report, _ = req("/admin/report", "GET", token=owner_token)
print("Owner accessing /admin/report (expect 403):", code_owner_report)

# 5. Test Consumer attempting admin audit-all -> MUST BE 403
code_consumer_audit, _ = req("/admin/audit-all", "POST", token=consumer_token)
print("Consumer accessing /admin/audit-all (expect 403):", code_consumer_audit)

# 6. Test Consumer attempting file upload -> MUST BE 403
boundary = "Boundary123"
body_parts = [
    f"--{boundary}".encode(),
    b'Content-Disposition: form-data; name="file"; filename="test.txt"',
    b"Content-Type: text/plain",
    b"",
    b"Hello World",
    f"--{boundary}--".encode(),
    b"",
]
body = b"\r\n".join(body_parts)
r = urllib.request.Request(
    f"{BASE}/files",
    data=body,
    headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Authorization": f"Bearer {consumer_token}",
    },
    method="POST",
)
try:
    with urllib.request.urlopen(r) as resp:
        print("Consumer uploading file:", resp.getcode())
except urllib.error.HTTPError as e:
    print("Consumer uploading file (expect 403):", e.code)
