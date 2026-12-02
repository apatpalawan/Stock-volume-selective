"""ส่ง LINE push (แบ่งข้อความตามความยาว UTF-16 จริง)"""
import config

def u16(s): return len(s.encode("utf-16-le")) // 2

def split_messages(blocks, limit=None):
    limit = limit or config.LINE_MAX_UTF16
    msgs, cur = [], ""
    for b in blocks:
        cand = (cur + "\n\n" + b) if cur else b
        if u16(cand) <= limit:
            cur = cand
        else:
            if cur: msgs.append(cur)
            cur = b
    if cur: msgs.append(cur)
    return msgs

def send(messages, http=None):
    """คืน (ok, detail). DRY_RUN=true จะแค่พิมพ์ ไม่ส่งจริง"""
    if config.DRY_RUN:
        for m in messages: print("[DRY_RUN LINE]\n" + m + "\n")
        return True, "dry_run"
    if not config.LINE_TOKEN or not config.LINE_TARGETS:
        return False, "missing LINE_CHANNEL_ACCESS_TOKEN / LINE_TARGET_IDS"
    import requests
    http = http or requests
    ok_all, detail = True, []
    for to in config.LINE_TARGETS:
        for i in range(0, len(messages), 5):          # LINE รับสูงสุด 5 ข้อความ/คำขอ
            r = http.post("https://api.line.me/v2/bot/message/push",
                          headers={"Authorization": f"Bearer {config.LINE_TOKEN}"},
                          json={"to": to, "messages": [{"type": "text", "text": m} for m in messages[i:i+5]]},
                          timeout=20)
            if r.status_code != 200:
                ok_all = False
            detail.append(f"{to[-4:]}:{r.status_code}")
    return ok_all, ",".join(detail)
