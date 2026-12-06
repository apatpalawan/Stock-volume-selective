import random, sys, time
import config
from lib import volume_scanner, dw_source, dw_picker, dw_movers, formatter, line_notify

def run(get_data=None, fetch_dw=None, sleep=True, fetch_market=None):
    if get_data is None:
        from lib.data import fetch_daily as get_data
    fetch_dw = fetch_dw or dw_source.fetch_all
    blocks, scanned, failed, errors = [], 0, 0, []
    for sym in config.SET50 + config.INDEX_PROXY:
        bk = sym if sym.endswith(".BK") else sym + ".BK"
        df = get_data(bk)
        if sleep: time.sleep(0.4 + random.random() * 0.6)
        if df is None:
            failed += 1; continue
        scanned += 1
        sig = volume_scanner.detect(df)
        if not sig: continue
        name = sym.replace(".BK", "")
        dws, fb = [], False
        if not sym.endswith(".BK"):                      # ดัชนี/ETF ไม่มี DW
            try:
                allw = fetch_dw(name)
                dws, fb = dw_picker.pick_with_fallback(allw, sig["direction"])
                if not dws:                                  # วินิจฉัยเฉพาะบนจอ ไม่ส่ง LINE
                    want = "C" if sig["direction"] == "up" else "P"
                    same = [d for d in allw if d["type"] == want]
                    near = min((d["sensitivity"] for d in same), key=lambda x: abs(x - 1), default=None)
                    print(f"[diag] {name}: DW ทั้งหมด={len(allw)} ชนิดตรงทิศ={len(same)} Sens ใกล้ 1 สุด={near}")
            except Exception as e:
                errors.append(f"DW {name}: {e}")
        blocks.append(formatter.fmt_signal(name, sig, dws, fb))
    print(f"scanned={scanned} failed={failed} signals={len(blocks)} errors={errors}")

    if config.DW_MOVERS_ENABLED:
        try:
            movers, compare_date, used_runs, today, n_market = dw_movers.scan(fetch=fetch_market)
            print(f"dw_movers: market_dws={n_market} top={len(movers)} compare={compare_date}")
            blocks.append(formatter.fmt_movers(movers, compare_date, today, used_runs))
        except Exception as e:
            errors.append(f"DW movers: {e}")
            print(f"dw_movers error: {e}")

    if scanned == 0:
        warn = ["⚠️ Stock Volume Scanner: ดึงข้อมูลหุ้นไม่ได้เลย"] + blocks  # blocks ตอนนี้มีแค่ DW movers (ถ้าสำเร็จ)
        line_notify.send(warn); return 1
    if blocks:
        ok, detail = line_notify.send(line_notify.split_messages(blocks))
        print("LINE:", ok, detail)
        return 0 if ok else 2
    print("ไม่มี volume ผิดปกติวันนี้ (ไม่ส่ง LINE)")
    return 0

if __name__ == "__main__":
    sys.exit(run())
