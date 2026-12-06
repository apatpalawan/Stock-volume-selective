import config

def fmt_movers(movers, compare_date, today, used_runs):
    """ข้อความสรุป DW Top Movers (เรียงตาม %ราคาเปลี่ยนแปลง ไม่สนทิศทาง/ค่าย/Call-Put)"""
    if not movers:
        return ("📊 DW Top Movers: ยังไม่มีข้อมูลเปรียบเทียบพอ (เริ่มเก็บราคาวันนี้ "
                f"{today} จะเริ่มจัดอันดับได้จากรอบถัดไป)")
    head = f"📊 DW Top {len(movers)} ราคาเปลี่ยนแปลงแรงสุด (เทียบ {compare_date} → {today}"
    head += ")" if used_runs >= config.DW_MOVERS_LOOKBACK_RUNS else f", มีประวัติแค่ {used_runs} รอบ)"
    lines = [head, "(วัดจากราคา DW เพราะไม่มีข้อมูล volume ของ DW จากแหล่งที่ดึงได้จริง ไม่สนค่าย/Call-Put/หุ้นแม่)"]
    for i, m in enumerate(movers, 1):
        up = m["pct_change"] > 0
        lines.append(
            f"{i}. {'🟢' if up else '🔴'} {m['symbol']} ({m['type']}|{m['issuer']}|{m['underlying'] or '-'}) "
            f"{m['pct_change']:+.1f}% ({m['price_before']}→{m['price_now']})"
        )
    return "\n".join(lines)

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
