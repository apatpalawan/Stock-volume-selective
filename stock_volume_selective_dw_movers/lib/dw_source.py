"""ดึง/แปลงข้อมูล DW ให้เป็นรูปแบบกลาง (normalize)"""
import copy, json, os, re, datetime as dt
import config

_SYMBOL_RE = re.compile(r"^([A-Z0-9]+?)(\d{2})([CP])(\d.*)$")  # เช่น PTT19C2612T -> PTT

def _pick(raw, names):
    for k in names:
        if k in raw and raw[k] not in (None, ""):
            return raw[k]
    return None

def _num(v):
    try:
        return float(str(v).replace(",", "").replace("%", ""))
    except Exception:
        return None

def _date(v):
    if v is None:
        return None
    s = str(v)[:10]
    for f in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            d = dt.datetime.strptime(s, f).date()
            if d.year > 2400:              # ปี พ.ศ.
                d = d.replace(year=d.year - 543)
            return d
        except Exception:
            pass
    return None

def _type(v):
    s = str(v or "").strip().upper()
    if s.startswith("C"):
        return "C"
    if s.startswith("P"):
        return "P"
    return None

def underlying_from_symbol(symbol: str):
    """เดาชื่อหุ้นแม่จากตัว symbol ของ DW เอง (ใช้ตอนสแกนทั้งตลาดที่ API ไม่ได้ส่งชื่อหุ้นแม่มาให้)"""
    m = _SYMBOL_RE.match(str(symbol or "").strip().upper())
    return m.group(1) if m else ""

def normalize(raw: dict):
    f = config.DW_FIELDS
    d = {k: _pick(raw, v) for k, v in f.items()}
    out = {
        "symbol": str(d["symbol"] or "").strip(),
        "underlying": str(d["underlying"] or "").strip().upper().replace(".BK", ""),
        "type": _type(d["type"]),
        "strike": _num(d["strike"]),
        "maturity": _date(d["maturity"]),
        "bid": _num(d["bid"]), "ask": _num(d["ask"]), "last": _num(d["last"]),
        "sensitivity": _num(d["sensitivity"]),
        "gearing": _num(d["gearing"]), "premium": _num(d["premium"]),
        "volume": _num(d["volume"]) or 0,
        "issuer": str(d["issuer"] or "").strip(),
    }
    return out if out["symbol"] and out["sensitivity"] is not None and out["type"] else None

def _extract_list(js):
    if isinstance(js, list):
        return js
    if isinstance(js, dict):
        for k in ("result_set", "data", "items", "result", "results", "list", "rows"):
            if isinstance(js.get(k), list):
                return js[k]
            if isinstance(js.get(k), dict):
                r = _extract_list(js[k])
                if r:
                    return r
    return []

def fetch_all(underlying: str, http=None):
    """คืน list ของ DW (normalized) ของหุ้นแม่ตัวนั้น; http ฉีดไว้สำหรับทดสอบ"""
    if os.path.exists(config.DW_LOCAL_FILE):
        with open(config.DW_LOCAL_FILE, encoding="utf-8") as fh:
            rows = _extract_list(json.load(fh))
    else:
        import requests
        http = http or requests
        payload = json.loads(json.dumps(config.DW_API_PAYLOAD).replace("{underlying}", underlying))
        hdr = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
        if config.DW_API_METHOD.upper() == "POST":
            r = http.post(config.DW_API_URL, json=payload, headers=hdr, timeout=30)
        else:
            r = http.get(config.DW_API_URL, params=payload, headers=hdr, timeout=30)
        r.raise_for_status()
        rows = _extract_list(r.json())
    u = underlying.upper()
    res = []
    for r in rows:
        x = normalize(r)
        if not x:
            continue
        if not x["underlying"] and x["symbol"].upper().startswith(u) and x["symbol"][len(u):len(u) + 2].isdigit():   # API ไม่ส่งชื่อหุ้นแม่มา -> ดูจากคำนำหน้า เช่น PTT19C2707T
            x["underlying"] = u
        res.append(x)
    return [x for x in res if x["underlying"] == u]

def fetch_market(http=None):
    """คืน DW (normalized) ของ 'ทั้งตลาด' ในคราวเดียว ไม่กรองหุ้นแม่/ไม่กรองค่าย (ใช้สำหรับ DW Top Movers)
    payload ว่าง {} กับ dw19club คืนทุก DW ที่มีอยู่ (ทดสอบแล้วได้ ~1,600+ ตัว ทุกค่าย ทั้ง Call/Put)"""
    if os.path.exists(config.DW_LOCAL_FILE):
        with open(config.DW_LOCAL_FILE, encoding="utf-8") as fh:
            rows = _extract_list(json.load(fh))
    else:
        import requests
        http = http or requests
        hdr = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
        if config.DW_API_METHOD.upper() == "POST":
            r = http.post(config.DW_API_URL, json={}, headers=hdr, timeout=30)
        else:
            r = http.get(config.DW_API_URL, params={}, headers=hdr, timeout=30)
        r.raise_for_status()
        rows = _extract_list(r.json())
    res = []
    for r in rows:
        x = normalize(r)
        if not x:
            continue
        if not x["underlying"]:
            x["underlying"] = underlying_from_symbol(x["symbol"])
        res.append(x)
    return res
