"""ตรวจ volume ผิดปกติ ทั้งขาขึ้น (up) และขาลง (down)"""
import config

def detect(df, vol_ma_days=None, ratio=None, min_move=None, min_avg=None):
    """คืน dict สัญญาณ หรือ None
    ใช้แท่งล่าสุดเทียบค่าเฉลี่ย volume ของ N แท่งก่อนหน้า (ไม่รวมแท่งล่าสุด)
    ทิศทางดูจาก Close เทียบ Close วันก่อนหน้า"""
    n = vol_ma_days or config.VOL_MA_DAYS
    ratio = ratio or config.VOL_SPIKE_RATIO
    min_move = config.MIN_MOVE_PCT if min_move is None else min_move
    min_avg = config.VOL_MIN_AVG if min_avg is None else min_avg
    if df is None or len(df) < n + 2:
        return None
    last, prev = df.iloc[-1], df.iloc[-2]
    base = df["Volume"].iloc[-(n + 1):-1].mean()
    if not base or base != base or base < min_avg:
        return None
    vr = float(last["Volume"]) / float(base)
    if vr < ratio:
        return None
    move = (float(last["Close"]) / float(prev["Close"]) - 1) * 100
    if abs(move) < min_move:
        return None
    return {
        "direction": "up" if move > 0 else "down",
        "vol_ratio": round(vr, 2),
        "move_pct": round(move, 2),
        "close": round(float(last["Close"]), 2),
        "volume": int(last["Volume"]),
    }
