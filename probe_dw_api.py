"""รันบนเครื่องคุณ เพื่อดูหน้าตา response จริงของ DW API แล้วปรับ config.DW_FIELDS / DW_API_PAYLOAD
ใช้: python probe_dw_api.py PTT"""
import json, sys, requests, config
u = sys.argv[1] if len(sys.argv) > 1 else "PTT"
payload = json.loads(json.dumps(config.DW_API_PAYLOAD).replace("{underlying}", u))
print("URL    :", config.DW_API_URL)
print("METHOD :", config.DW_API_METHOD)
print("PAYLOAD:", json.dumps(payload, ensure_ascii=False))
r = requests.request(config.DW_API_METHOD, config.DW_API_URL,
                     **({"json": payload} if config.DW_API_METHOD.upper() == "POST" else {"params": payload}),
                     headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}, timeout=30)
print("HTTP", r.status_code, "| content-type:", r.headers.get("content-type"))
print("RAW (first 1500 chars):")
print(r.text[:1500])
try:
    from lib.dw_source import _extract_list, normalize
    rows = _extract_list(r.json())
    print("\nrows:", len(rows))
    if rows:
        print("keys:", list(rows[0].keys()))
        print("sample raw:", json.dumps(rows[0], ensure_ascii=False)[:600])
        print("normalized:", normalize(rows[0]))
except Exception as e:
    print("parse error:", e)
