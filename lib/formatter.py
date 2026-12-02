import config

def fmt_signal(sym, sig, dws, fallback=False):
    up = sig["direction"] == "up"
    head = f"{'🟢' if up else '🔴'} {sym} Volume {'ขาขึ้น' if up else 'ขาลง'}  x{sig['vol_ratio']}  ({sig['move_pct']:+.2f}%) ราคา {sig['close']}"
    if not dws:
        return head + "\n(ไม่พบ DW Sens ใกล้ 1 ที่เข้าเกณฑ์)"
    lines = [head, f"DW {'Call' if up else 'Put'} ที่ Sens ใกล้ 1:" if not fallback else f"⚠️ ไม่มี DW {'Call' if up else 'Put'} Sens >= {config.SENS_MIN} ; ตัวใกล้สุด (Sens ต่ำกว่าเกณฑ์):"]
    for d in dws:
        px = d["ask"] or d["last"]
        lines.append(f"• {d['symbol']} Sens {d['sensitivity']:.2f} | ราคา {px if px is not None else '-'} | เหลือ {d['days']}วัน"
                     + (f" | G {d['gearing']:.1f}x" if d["gearing"] else ""))
    return "\n".join(lines)
