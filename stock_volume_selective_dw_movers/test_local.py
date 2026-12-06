"""ทดสอบจำลองทั้งหมด (ไม่ใช้เน็ต/ไม่ส่ง LINE จริง) - รันก่อนใช้งานจริงเสมอ"""
import datetime as dt, io, contextlib, os, sys
import numpy as np, pandas as pd
import config
config.DRY_RUN = True
config.DW_MOVERS_HISTORY_FILE = "test_dw_price_history.json"   # กันไม่ให้ทดสอบไปเขียนทับไฟล์ประวัติจริง
if os.path.exists(config.DW_MOVERS_HISTORY_FILE):
    os.remove(config.DW_MOVERS_HISTORY_FILE)
from lib import volume_scanner as vs, dw_source, dw_picker, dw_movers, line_notify, formatter
import main

P = F = 0
def check(name, cond):
    global P, F
    if cond: P += 1; print("PASS", name)
    else: F += 1; print("FAIL", name)

def mk(last_vol_mult=1.0, last_move=0.0, base_vol=1_000_000, n=40):
    close = np.full(n, 100.0); close[-1] = 100 * (1 + last_move / 100)
    vol = np.full(n, float(base_vol)); vol[-1] = base_vol * last_vol_mult
    idx = pd.date_range("2026-10-01", periods=n, freq="B")
    return pd.DataFrame({"Open": close, "High": close, "Low": close, "Close": close, "Volume": vol}, index=idx)

# --- volume scanner ---
s = vs.detect(mk(3.0, +2.0)); check("spike up", s and s["direction"] == "up" and s["vol_ratio"] == 3.0)
s = vs.detect(mk(2.5, -1.5)); check("spike down", s and s["direction"] == "down")
check("no spike (1.5x)", vs.detect(mk(1.5, 2.0)) is None)
check("spike but flat price ignored", vs.detect(mk(3.0, 0.1)) is None)
check("low avg volume ignored", vs.detect(mk(5.0, 2.0, base_vol=10_000)) is None)
check("too little history", vs.detect(mk(3.0, 2.0, n=10)) is None)
check("None df", vs.detect(None) is None)
d = mk(1.0, 0); d.iloc[-1, d.columns.get_loc("Volume")] = 2_000_000
check("avg excludes last bar (exactly 2.0x)", vs.detect(d, min_move=0) is not None)

# --- DW normalize ---
raw = {"dwSymbol": "PTT19C2612A", "underlyingSymbol": "PTT.BK", "dwType": "Call", "strikePrice": "34",
       "maturityDate": "2569-12-30", "bid": "0.40", "offer": "0.41", "sensitivity": "1.02",
       "effectiveGearing": "5.5", "premium": "3.1", "volume": "1,200,000", "issuerName": "YUANTA"}
n = dw_source.normalize(raw)
check("normalize aliases", n and n["underlying"] == "PTT" and n["type"] == "C" and n["sensitivity"] == 1.02)
check("normalize BE year -> CE", n["maturity"] == dt.date(2026, 12, 30))
check("normalize drops bad row", dw_source.normalize({"dwSymbol": "X"}) is None)

# --- DW picker ---
today = dt.date(2026, 12, 2)
def dw(sym, t, sens, days=90, bid=1.00, ask=1.02, vol=1000, prem=3):
    return {"symbol": sym, "underlying": "PTT", "type": t, "strike": 34, "maturity": today + dt.timedelta(days=days),
            "bid": bid, "ask": ask, "last": ask, "sensitivity": sens, "gearing": 5, "premium": prem, "volume": vol, "issuer": "Y"}
pool = [dw("C_far", "C", 1.15), dw("C_best", "C", 1.01), dw("C_ok", "C", 0.93), dw("C_short", "C", 1.00, days=10),
        dw("C_wide", "C", 1.00, bid=0.80, ask=1.00), dw("P_best", "P", 1.00), dw("C_low", "C", 0.50)]
up = dw_picker.pick(pool, "up", today=today)
check("up picks only Calls", all(x["type"] == "C" for x in up))
check("closest to 1 ranked first", up[0]["symbol"] == "C_best")
check("filters: maturity/spread/sens range", {x["symbol"] for x in up} == {"C_best", "C_ok", "C_far"})
down = dw_picker.pick(pool, "down", today=today)
check("down picks Put", [x["symbol"] for x in down] == ["P_best"])
check("empty pool", dw_picker.pick([], "up", today=today) == [])

# --- fallback เมื่อไม่มีตัวเข้ากรอบปกติ ---
low = [dw("C_73", "C", 0.73), dw("C_65", "C", 0.65), dw("C_40", "C", 0.40)]
fr, fb = dw_picker.pick_with_fallback(low, "up", today=today)
check("fallback used when none in 0.85-1.20", fb and [x["symbol"] for x in fr] == ["C_73", "C_65"])
fr2, fb2 = dw_picker.pick_with_fallback(pool, "up", today=today)
check("no fallback when normal match exists", not fb2 and fr2[0]["symbol"] == "C_best")
config.SENS_FALLBACK_MIN = None
check("fallback can be disabled", dw_picker.pick_with_fallback(low, "up", today=today) == ([], False))
config.SENS_FALLBACK_MIN = 0.60
check("fallback still rejects below 0.60", dw_picker.pick_with_fallback([dw("C_40", "C", 0.40)], "up", today=today) == ([], True))
check("fallback message warns", "ต่ำกว่าเกณฑ์" in formatter.fmt_signal("OSP", {"direction": "up", "vol_ratio": 2.3, "move_pct": 4.0, "close": 20.4}, fr, True))

# --- LINE ---
blocks = ["🟢" * 300] * 12
msgs = line_notify.split_messages(blocks)
check("split under UTF-16 limit", all(line_notify.u16(m) <= 4500 for m in msgs) and len(msgs) > 1)
check("no content lost", sum(m.count("🟢") for m in msgs) == 3600)
class R:  # fake response
    def __init__(s, c=200): s.status_code = c
class H:
    calls = []
    def post(s, url, **kw): H.calls.append(kw); return R(200)
config.DRY_RUN = False; config.LINE_TOKEN = "t"; config.LINE_TARGETS = ["Uaaaa1111", "Ubbbb2222"]
ok, det = line_notify.send(["a"] * 7, http=H())
check("LINE push: 2 targets x ceil(7/5)=2 calls", ok and len(H.calls) == 4 and len(H.calls[0]["json"]["messages"]) == 5)
class H500(H):
    def post(s, url, **kw): return R(500)
check("LINE failure reported", line_notify.send(["a"], http=H500())[0] is False)
config.LINE_TOKEN = ""
check("LINE missing creds reported", line_notify.send(["a"])[0] is False)
config.DRY_RUN = True

# --- fetch_all via fake http ---
import os; os.path.exists(config.DW_LOCAL_FILE) and os.remove(config.DW_LOCAL_FILE)
class RJ:
    status_code = 200
    def raise_for_status(s): pass
    def json(s): return {"data": {"items": [raw, {**raw, "dwSymbol": "KBANK19C", "underlyingSymbol": "KBANK"}]}}
class HJ:
    def post(s, url, **kw): HJ.kw = kw; return RJ()
r = dw_source.fetch_all("PTT", http=HJ())
check("fetch_all nested json + filters underlying", len(r) == 1 and r[0]["symbol"] == "PTT19C2612A")
check("payload underlying substituted", HJ.kw["json"] == {"underlying": "PTT"})

# --- รูปแบบ response จริงของ dw19club (result_set / sen / last_trade, ไม่มี field underlying) ---
real = {"result_set": [
    {"symbol": "PTT19C2612T", "type": "C", "price": 0.55, "gearing": 4.1, "sen": 0.98, "implied_vol": 47.87, "decay": 1,
     "issuer": "YUANTA", "exercise_price": 36.883, "moneyness": 12.0, "ratio": 0.21978, "last_trade": "15/01/2027 00:00:00", "ltd": 45, "is_recommend": True},
    {"symbol": "PTT19C2707T", "type": "C", "price": 0.39, "gearing": 5.64, "sen": 0.208, "issuer": "YUANTA", "exercise_price": 51.25,
     "last_trade": "08/01/2027 00:00:00", "ltd": 38},
    {"symbol": "PTT19P2703A", "type": "P", "price": 0.30, "gearing": 4.0, "sen": 1.03, "issuer": "YUANTA", "exercise_price": 40.0,
     "last_trade": "05/03/2027 00:00:00", "ltd": 93},
    {"symbol": "PTTEP19C2703A", "type": "C", "price": 0.30, "gearing": 4.0, "sen": 1.00, "issuer": "YUANTA", "exercise_price": 100,
     "last_trade": "05/03/2027 00:00:00", "ltd": 93},
]}
class RR:
    status_code = 200
    def raise_for_status(s): pass
    def json(s): return real
class HR:
    def post(s, url, **kw): return RR()
rr = dw_source.fetch_all("PTT", http=HR())
check("real format: result_set parsed, PTTEP excluded", [x["symbol"] for x in rr] == ["PTT19C2612T", "PTT19C2707T", "PTT19P2703A"])
check("real format: sen->sensitivity, dd/mm/yyyy date", rr[0]["sensitivity"] == 0.98 and rr[0]["maturity"] == dt.date(2027, 1, 15))
check("real format: price used when no bid/ask", rr[0]["last"] == 0.55 and rr[0]["bid"] is None)
pk = dw_picker.pick(rr, "up", today=dt.date(2026, 12, 2))
check("real format: Call near sens 1 picked, sen 0.208 rejected", [x["symbol"] for x in pk] == ["PTT19C2612T"])
check("real format: Put for down move", [x["symbol"] for x in dw_picker.pick(rr, "down", today=dt.date(2026, 12, 2))] == ["PTT19P2703A"])

# --- end-to-end (mock market) ---
def fake_data(bk):
    return {"PTT.BK": mk(3.0, 2.5), "KBANK.BK": mk(2.2, -2.0), "TDEX.BK": mk(2.5, 1.0), "CPALL.BK": None}.get(bk, mk(1.0, 0.0))
def fake_dw(u):
    m = today + dt.timedelta(days=90)
    return [{**dw("C1", "C", 1.0), "underlying": u, "maturity": dt.date.today() + dt.timedelta(days=90)},
            {**dw("P1", "P", 0.98), "underlying": u, "maturity": dt.date.today() + dt.timedelta(days=90)}]
no_market = lambda: []   # กัน main.run() ยิง fetch_market จริงออกเน็ตในเทสต์อื่นๆ ที่ไม่ได้ทดสอบ DW movers โดยตรง
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rc = main.run(get_data=fake_data, fetch_dw=fake_dw, sleep=False, fetch_market=no_market)
out = buf.getvalue()
check("e2e rc=0", rc == 0)
check("e2e PTT up -> Call DW", "PTT" in out and "C1" in out and "ขาขึ้น" in out)
check("e2e KBANK down -> Put DW", "KBANK" in out and "P1" in out and "ขาลง" in out)
check("e2e index TDEX has no DW lookup", "TDEX" in out)
check("e2e failed symbol tolerated", "failed=1" in out)
check("e2e dry-run did not hit network", "[DRY_RUN LINE]" in out)
with contextlib.redirect_stdout(io.StringIO()):
    rc2 = main.run(get_data=lambda b: None, sleep=False, fetch_market=no_market)
check("e2e all fetch fail -> rc=1", rc2 == 1)
def bad_dw(u): raise RuntimeError("api down")
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    main.run(get_data=fake_data, fetch_dw=bad_dw, sleep=False, fetch_market=no_market)
check("DW API error still sends volume alert", "ไม่พบ DW" in buf.getvalue() and "PTT" in buf.getvalue())

# --- DW Top Movers: underlying_from_symbol ---
check("underlying from symbol (GULF)", dw_source.underlying_from_symbol("GULF19C2702A") == "GULF")
check("underlying from symbol (index SET50)", dw_source.underlying_from_symbol("SET5019C2703A") == "SET50")
check("underlying from symbol (long name PTTEP)", dw_source.underlying_from_symbol("PTTEP19C2703A") == "PTTEP")
check("underlying from symbol (issuer code 01)", dw_source.underlying_from_symbol("PTT01C2706A") == "PTT")
check("underlying from symbol (bad input)", dw_source.underlying_from_symbol("???") == "")

# --- DW Top Movers: fetch_market (ทั้งตลาด ไม่กรองหุ้นแม่/ค่าย) ---
market_raw = {"result_set": [
    {"symbol": "PTT19C2612T", "type": "C", "price": 0.20, "issuer": "YUANTA", "sen": 1.0, "last_trade": "15/01/2027"},
    {"symbol": "KBANK13P2703A", "type": "P", "price": 0.15, "issuer": "KGI", "sen": 0.9, "last_trade": "05/03/2027"},
    {"symbol": "bad", "type": "", "price": None},   # normalize() จะคืน None ตัวนี้ (ไม่มี type/sensitivity)
]}
class RM:
    status_code = 200
    def raise_for_status(s): pass
    def json(s): return market_raw
class HM:
    def post(s, url, **kw): HM.kw = kw; return RM()
mkt = dw_source.fetch_market(http=HM())
check("fetch_market payload is empty (ไม่กรองหุ้นแม่)", HM.kw["json"] == {})
check("fetch_market returns all issuers/underlyings", {d["symbol"] for d in mkt} == {"PTT19C2612T", "KBANK13P2703A"})
check("fetch_market derives underlying from symbol", next(d for d in mkt if d["symbol"] == "KBANK13P2703A")["underlying"] == "KBANK")

# --- DW Top Movers: ประวัติราคา (load/save/update) ---
hist_tmp = "test_dw_hist_roundtrip.json"
if os.path.exists(hist_tmp): os.remove(hist_tmp)
check("load_history: ไฟล์ไม่มี -> ว่างเปล่า", dw_movers.load_history(hist_tmp) == {"dates": [], "prices": {}})
dw_movers.save_history({"dates": ["2026-12-01"], "prices": {"2026-12-01": {"A": 1.0}}}, hist_tmp)
check("save/load_history round-trip", dw_movers.load_history(hist_tmp) == {"dates": ["2026-12-01"], "prices": {"2026-12-01": {"A": 1.0}}})
os.remove(hist_tmp)

h0 = {"dates": ["2026-11-20", "2026-11-21"], "prices": {"2026-11-20": {"A": 1.0}, "2026-11-21": {"A": 2.0}}}
h1 = dw_movers.update_history(h0, "2026-11-22", [{"symbol": "A", "last": 3.0}, {"symbol": "B", "last": None}], keep_dates=2)
check("update_history: ตัดวันเก่าทิ้งเหลือ keep_dates", h1["dates"] == ["2026-11-21", "2026-11-22"])
check("update_history: ไม่เก็บ DW ที่ last=None", "B" not in h1["prices"]["2026-11-22"])
check("update_history: บันทึกราคาวันนี้ถูกต้อง", h1["prices"]["2026-11-22"] == {"A": 3.0})
check("update_history: ไม่แก้ history เดิม (immutable)", h0["dates"] == ["2026-11-20", "2026-11-21"])

# --- DW Top Movers: จัดอันดับ (rank_movers) ---
hist = {
    "dates": ["2026-11-28", "2026-12-01", "2026-12-02"],
    "prices": {
        "2026-11-28": {"A": 0.09, "B": 0.21, "C": 0.30, "D": 0.009},
        "2026-12-01": {"A": 0.12, "B": 0.19, "C": 0.31, "D": 0.012},
        "2026-12-02": {"A": 0.11, "B": 0.20, "C": 0.305, "D": 0.011},
    },
}
today_mkt = [
    {"symbol": "A", "type": "C", "issuer": "X", "underlying": "PTT", "last": 0.10},     # vs 2026-12-01=0.12 -> -16.67%
    {"symbol": "B", "type": "P", "issuer": "Y", "underlying": "KBANK", "last": 0.30},   # vs 0.19 -> +57.89%
    {"symbol": "C", "type": "C", "issuer": "X", "underlying": "PTT", "last": 0.31},     # vs 0.31 -> 0%
    {"symbol": "D", "type": "P", "issuer": "Z", "underlying": "AOT", "last": 0.02},     # vs 0.012 -> +66.67% (ราคาต่ำกว่า MIN_PRICE เริ่มต้น)
    {"symbol": "E", "type": "C", "issuer": "W", "underlying": "SCB", "last": 0.50},     # ไม่มีประวัติ -> ไม่เอา
]
movers_all, cmp_date, used = dw_movers.rank_movers(today_mkt, hist, lookback_runs=2, top=3, min_price=0)
check("rank_movers: เทียบกับ 2 รอบก่อนหน้า (2026-12-01)", cmp_date == "2026-12-01" and used == 2)
check("rank_movers: เรียงตาม |%เปลี่ยนแปลง| ไม่สนทิศทาง ไม่สนค่าย/ชนิด", [m["symbol"] for m in movers_all] == ["D", "B", "A"])
check("rank_movers: DW ไม่มีประวัติ (E) ถูกตัดออก", "E" not in [m["symbol"] for m in movers_all])
movers_f, _, _ = dw_movers.rank_movers(today_mkt, hist, lookback_runs=2, top=3, min_price=0.05)
check("rank_movers: กรอง MIN_PRICE ตัด D (ราคาต่ำ) ออก", [m["symbol"] for m in movers_f] == ["B", "A", "C"])
check("rank_movers: pct_change คำนวณถูกต้อง", abs(next(m for m in movers_all if m["symbol"] == "B")["pct_change"] - 57.89) < 0.1)
movers_empty, cmp_none, used0 = dw_movers.rank_movers(today_mkt, {"dates": [], "prices": {}})
check("rank_movers: ไม่มีประวัติเลย -> คืนว่าง", movers_empty == [] and cmp_none is None and used0 == 0)
_, _, used_partial = dw_movers.rank_movers(today_mkt, {"dates": ["2026-12-02"], "prices": hist["prices"]}, lookback_runs=2)
check("rank_movers: ประวัติไม่พอ 2 รอบ -> ใช้เท่าที่มี (used_runs=1)", used_partial == 1)

# --- DW Top Movers: ข้อความ LINE ---
msg_empty = formatter.fmt_movers([], None, "2026-12-04", 0)
check("fmt_movers: ยังไม่มีข้อมูล", "ยังไม่มีข้อมูลเปรียบเทียบ" in msg_empty)
msg_full = formatter.fmt_movers(movers_f, "2026-12-01", "2026-12-04", 2)
check("fmt_movers: มีสัญลักษณ์และ % ครบ", all(m["symbol"] in msg_full for m in movers_f) and "+57.9%" in msg_full)

# --- DW Top Movers: end-to-end ผ่าน main.run() ---
dw_movers.save_history({"dates": ["2026-12-01"], "prices": {"2026-12-01": {"MOVE1": 0.10}}}, config.DW_MOVERS_HISTORY_FILE)
def fake_market():
    return [{"symbol": "MOVE1", "type": "C", "issuer": "YUANTA", "underlying": "PTT", "last": 0.20, "sensitivity": 1.0,
             "strike": 1, "maturity": dt.date.today() + dt.timedelta(days=90), "bid": 0.19, "ask": 0.20, "gearing": 5, "premium": 1, "volume": 0}]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rc3 = main.run(get_data=lambda b: None, sleep=False, fetch_market=fake_market)
out3 = buf.getvalue()
check("e2e DW movers: บล็อกถูกส่งเข้า LINE แม้หุ้นดึงไม่ได้เลย", "MOVE1" in out3 and "+100.0%" in out3)
if os.path.exists(config.DW_MOVERS_HISTORY_FILE): os.remove(config.DW_MOVERS_HISTORY_FILE)

print(f"\n{P} passed, {F} failed"); sys.exit(1 if F else 0)
