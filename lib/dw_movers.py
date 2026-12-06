"""DW Top Movers: จัดอันดับ DW ที่ 'ราคา' เปลี่ยนแปลงแรงสุด ทั้งตลาด ไม่สนค่าย ไม่สนทิศทาง (ขึ้น/ลง)
ไม่สน Call/Put แยก (ผสมกันแล้วเรียง)

ใช้ 'ราคา DW' แทน 'volume ของ DW' เพราะ API ที่ดึงได้จริง (dw19club) ไม่มี field volume ของ DW เลย
และแหล่งที่มี Volume/Value จริง (SET/Settrade) ถูกบล็อกบอทอัตโนมัติ (ดู README หัวข้อข้อจำกัด)
"""
import json, os
import config


def load_history(path=None):
    path = path or config.DW_MOVERS_HISTORY_FILE
    if not os.path.exists(path):
        return {"dates": [], "prices": {}}
    try:
        with open(path, encoding="utf-8") as fh:
            h = json.load(fh)
        if not isinstance(h, dict) or "dates" not in h or "prices" not in h:
            return {"dates": [], "prices": {}}
        return h
    except Exception:
        return {"dates": [], "prices": {}}


def save_history(history, path=None):
    path = path or config.DW_MOVERS_HISTORY_FILE
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(history, fh, ensure_ascii=False, separators=(",", ":"))


def update_history(history, today_str, all_dws, keep_dates=None):
    """เพิ่ม/เขียนทับราคาของวันนี้ แล้วตัดวันเก่าทิ้งให้เหลือ keep_dates วันล่าสุด (คืน history ใหม่ ไม่แก้ของเดิม)"""
    keep_dates = keep_dates or config.DW_MOVERS_HISTORY_KEEP_DATES
    dates = list(history.get("dates", []))
    prices = dict(history.get("prices", {}))
    prices[today_str] = {d["symbol"]: d["last"] for d in all_dws if d.get("last") is not None}
    if today_str not in dates:
        dates.append(today_str)
    dates = sorted(set(dates))[-keep_dates:]
    prices = {d: prices[d] for d in dates if d in prices}
    return {"dates": dates, "prices": prices}


def _compare_baseline(history, lookback_runs):
    """เลือกวันที่ใช้เทียบ: ย้อนหลัง lookback_runs รอบ ถ้ามีประวัติไม่พอ ใช้วันเก่าสุดที่มี (คืน (date, จำนวนรอบที่ใช้จริง) หรือ (None, 0))"""
    dates = history.get("dates", [])
    if not dates:
        return None, 0
    idx = len(dates) - lookback_runs
    if idx < 0:
        idx = 0
    used_runs = len(dates) - idx
    return dates[idx], used_runs


def rank_movers(all_dws, history, lookback_runs=None, top=None, min_price=None):
    """คืน (movers, compare_date, used_runs). movers คือ list ของ dict พร้อม pct_change เรียงจากขยับแรงสุดไปน้อยสุด (ไม่สนทิศทาง)"""
    lookback_runs = lookback_runs or config.DW_MOVERS_LOOKBACK_RUNS
    top = top or config.DW_MOVERS_TOP_N
    min_price = config.DW_MOVERS_MIN_PRICE if min_price is None else min_price
    compare_date, used_runs = _compare_baseline(history, lookback_runs)
    if compare_date is None:
        return [], None, 0
    baseline = history.get("prices", {}).get(compare_date, {})
    out = []
    for d in all_dws:
        now = d.get("last")
        if now is None or now < min_price:
            continue
        before = baseline.get(d["symbol"])
        if before is None or before <= 0:
            continue
        pct = (now / before - 1) * 100
        out.append({**d, "price_now": now, "price_before": before, "pct_change": round(pct, 2)})
    out.sort(key=lambda x: abs(x["pct_change"]), reverse=True)
    return out[:top], compare_date, used_runs


def scan(fetch=None, history_path=None, today=None):
    """orchestrator ที่ main.py เรียกใช้: ดึงทั้งตลาด -> จัดอันดับเทียบกับประวัติเดิม -> บันทึกราคาวันนี้ลงประวัติ
    คืน (movers, compare_date, used_runs, today_str, n_scanned). ถ้าดึงข้อมูลไม่ได้ ปล่อยให้ exception หลุดออกไปให้ main.py จัดการ
    (จะได้ไม่บันทึกประวัติทับด้วยข้อมูลที่ดึงมาไม่สมบูรณ์)"""
    import datetime as dt
    from lib import dw_source
    fetch = fetch or dw_source.fetch_market
    history_path = history_path or config.DW_MOVERS_HISTORY_FILE
    today = today or dt.date.today().isoformat()
    history = load_history(history_path)
    all_dws = fetch()
    movers, compare_date, used_runs = rank_movers(all_dws, history)
    new_history = update_history(history, today, all_dws)
    save_history(new_history, history_path)
    return movers, compare_date, used_runs, today, len(all_dws)
