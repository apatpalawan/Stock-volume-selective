"""เลือก DW ที่เหมาะสม: Sensitivity ใกล้ 1 + สภาพคล่อง + อายุเหลือ"""
import datetime as dt
import config

def pick(dws, direction, today=None, top=None, _lo=None):
    today = today or dt.date.today()
    want = "C" if direction == "up" else "P"     # หุ้นขึ้น -> Call, หุ้นลง -> Put
    top = top or config.DW_PER_SIGNAL
    out = []
    for d in dws:
        if d["type"] != want:
            continue
        s = d["sensitivity"]
        if not ((_lo if _lo is not None else config.SENS_MIN) <= s <= config.SENS_MAX):
            continue
        if not d["maturity"] or (d["maturity"] - today).days < config.MIN_DAYS_TO_MATURITY:
            continue
        if (d["volume"] or 0) < config.MIN_DW_VOLUME:
            continue
        spread = None
        if d["bid"] and d["ask"] and d["ask"] > 0:
            spread = (d["ask"] - d["bid"]) / d["ask"] * 100
            if spread > config.MAX_SPREAD_PCT:
                continue
        elif not d["ask"] and not d["last"]:
            continue
        dist = abs(s - config.TARGET_SENSITIVITY)
        # คะแนนต่ำ = ดี : ระยะห่างจาก 1 เป็นหลัก, รองลงมา spread และ premium
        score = dist * 100 + (spread or 3) * 0.5 + (d["premium"] or 0) * 0.1
        out.append({**d, "spread": spread, "days": (d["maturity"] - today).days, "score": score})
    out.sort(key=lambda x: x["score"])
    return out[:top]

def pick_with_fallback(dws, direction, today=None, top=None):
    """คืน (รายการ DW, is_fallback) ; fallback = ไม่มีตัวเข้าเกณฑ์ปกติ จึงลดกรอบ Sens ลง"""
    res = pick(dws, direction, today, top)
    if res or config.SENS_FALLBACK_MIN is None:
        return res, False
    return pick(dws, direction, today, min(top or config.DW_PER_SIGNAL, 2), _lo=config.SENS_FALLBACK_MIN), True
