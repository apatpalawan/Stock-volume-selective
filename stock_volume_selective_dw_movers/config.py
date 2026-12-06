"""ตั้งค่าทั้งหมดของ Stock Volume Selective (แก้ที่ไฟล์นี้ที่เดียว)"""
import os

# ---------- หุ้นที่สแกน (SET50 + ดัชนีผ่าน ETF TDEX) ----------
# ตรวจรายชื่อให้ตรงกับการปรับ SET50 รอบล่าสุดก่อนใช้จริง (แก้ list นี้ได้เลย)
SET50 = [
    "ADVANC", "AEONTS", "AMATA", "AOT", "AWC", "BANPU", "BBL", "BDMS", "BEM",
    "BGRIM", "BH", "BTS", "CBG", "CCET", "CENTEL", "COM7", "CPALL", "CPF",
    "CPN", "CRC", "DELTA", "EGCO", "GPSC", "GULF", "HMPRO", "IVL", "KBANK",
    "KCE", "KTB", "KTC", "LH", "MINT", "MTC", "OR", "OSP", "PTT", "PTTEP",
    "PTTGC", "RATCH", "SAWAD", "SCB", "SCC", "SCGP", "TIDLOR", "TISCO",
    "TOP", "TRUE", "TTB", "TU", "WHA",
]
INDEX_PROXY = ["TDEX.BK"]          # ^SET50.BK ใช้ไม่ได้ใน yfinance -> ใช้ TDEX แทน (เหมือนบอทเดิม)

# ---------- เกณฑ์ volume ผิดปกติ ----------
VOL_MA_DAYS = 20                   # ค่าเฉลี่ย volume ย้อนหลัง (ไม่รวมวันล่าสุด)
VOL_SPIKE_RATIO = float(os.getenv("VOL_SPIKE_RATIO", "2.0"))   # >= 2 เท่า = ผิดปกติ
VOL_MIN_AVG = 100_000              # ตัดหุ้นที่ volume เฉลี่ยต่ำเกินไป
MIN_MOVE_PCT = 0.3                 # ต้องเคลื่อนไหวราคา >= 0.3% จึงนับเป็นขึ้น/ลง (ไม่งั้น = sideway)

# ---------- เกณฑ์เลือก DW ----------
TARGET_SENSITIVITY = 1.0           # ค่าที่อยากได้ใกล้ที่สุด
SENS_MIN, SENS_MAX = 0.85, 1.20    # กรอบที่ยอมรับ
SENS_FALLBACK_MIN = 0.60           # ถ้าไม่มีตัวเข้าเกณฑ์ปกติ ให้แสดงตัวใกล้ 1 สุดที่ Sens >= ค่านี้ (ติดป้ายเตือน) ; None = ปิด
MIN_DAYS_TO_MATURITY = 30          # DW อายุเหลือน้อยกว่านี้ไม่เอา
MAX_SPREAD_PCT = 5.0               # (ask-bid)/ask เกินนี้ถือว่าสภาพคล่องแย่
MIN_DW_VOLUME = 0                  # volume ขั้นต่ำของ DW (0 = ไม่กรอง)
DW_PER_SIGNAL = 3                  # ส่งกี่ตัวต่อ 1 สัญญาณ

# ---------- แหล่งข้อมูล DW (ปรับให้ตรงกับ endpoint จริงด้วย probe_dw_api.py) ----------
DW_API_URL = os.getenv("DW_API_URL", "https://www.dw19club.com/api/search/advance")
DW_API_METHOD = os.getenv("DW_API_METHOD", "POST")
# {underlying} จะถูกแทนด้วยชื่อหุ้น เช่น PTT ; แก้โครงสร้างให้ตรง request จริงที่เห็นใน DevTools
DW_API_PAYLOAD = {"underlying": "{underlying}"}
DW_LOCAL_FILE = "dw_data.json"     # ทางเลือกสำรอง: ไฟล์ DW ที่ดึงมาไว้เอง (list ของ dict)

# alias ชื่อ field (ใส่ได้หลายชื่อ ใช้ตัวแรกที่เจอ)
DW_FIELDS = {
    "symbol":      ["symbol", "dwSymbol", "name", "dw_symbol"],
    "underlying":  ["underlying_symbol", "underlying", "underlyingSymbol", "underlying_symbol", "underlyingName"],
    "type":        ["type", "dwType", "callPut", "call_put", "right"],
    "strike":      ["exercise_price", "strike", "strikePrice", "exercisePrice"],
    "maturity":    ["last_trade", "maturity", "maturityDate", "lastTradingDate", "last_trading_date", "expiry"],
    "bid":         ["bid", "bidPrice", "bid_price"],
    "ask":         ["ask", "offer", "askPrice", "offerPrice", "ask_price"],
    "last":        ["price", "last", "lastPrice", "close"],
    "sensitivity": ["sen", "sensitivity", "sens", "delta_ratio", "deltaPerShare"],
    "gearing":     ["gearing", "effectiveGearing", "effective_gearing"],
    "premium":     ["premium", "premiumPct", "premium_pct"],
    "volume":      ["volume", "vol", "totalVolume"],
    "issuer":      ["issuer", "issuerName", "issuer_name"],
}

# ---------- DW Top Movers (ไม่สนค่าย ไม่สนหุ้นแม่ ทั้ง Call/Put ทั้งตลาด) ----------
# หมายเหตุสำคัญ: แหล่งข้อมูล DW (dw19club) ไม่มี field "volume" ของ DW ให้เลย (ตรวจสอบแล้ว)
# ส่วนข้อมูล Volume/Value ที่ตลาดหลักทรัพย์ (SET/Settrade) เผยแพร่จริง ถูกกันด้วยระบบป้องกันบอท (Incapsula)
# ดึงด้วยสคริปต์อัตโนมัติไม่ได้ จึงใช้ "ราคา DW เปลี่ยนแปลงกี่ % เทียบกับการรันก่อนหน้า" แทนสัญญาณ volume
# (เลือกวิธีนี้ตามที่ผู้ใช้ยืนยัน เพราะเป็นข้อมูลที่ดึงได้จริงและเชื่อถือได้จากแหล่งเดิม)
DW_MOVERS_ENABLED = True
DW_MOVERS_TOP_N = 10                 # ส่งกี่ตัวเข้าไลน์
DW_MOVERS_LOOKBACK_RUNS = 2          # เทียบราคากับการรันกี่ครั้งก่อนหน้า (บอทรันวันละครั้ง ~ 2 วันทำการ)
DW_MOVERS_MIN_PRICE = 0.05           # ตัด DW ราคาต่ำกว่านี้ทิ้ง (กันสัญญาณหลอกจาก DW ราคาต่ำที่ขยับ 1 ช่อง = %เปลี่ยนแปลงสูงลิ่ว)
DW_MOVERS_HISTORY_FILE = "dw_price_history.json"
DW_MOVERS_HISTORY_KEEP_DATES = 6     # เก็บประวัติราคาไว้กี่วันทำการล่าสุด (ตัดของเก่าทิ้งกันไฟล์บวม)

# ---------- LINE (ใช้ secret ชุดเดียวกับบอทเดิม) ----------
LINE_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "")
LINE_TARGETS = [t.strip() for t in os.getenv("LINE_TARGET_IDS", "").split(",") if t.strip()]
LINE_MAX_UTF16 = 4500              # LINE จำกัด 5000 หน่วย UTF-16
DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"   # ค่าเริ่มต้น = ไม่ส่งจริง
