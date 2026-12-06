# Stock Volume Selective

สแกนหุ้น SET50 (+ TDEX.BK แทนดัชนี) หา **volume ผิดปกติทั้งขาขึ้น/ขาลง** แล้วหา **DW ที่ Sensitivity ใกล้ 1** ส่งเข้า LINE
พร้อมสแกน **DW Top Movers ทั้งตลาด** (ฟีเจอร์ใหม่ ดูหัวข้อด้านล่าง)

- หุ้นขึ้น + volume พุ่ง >= 2x ค่าเฉลี่ย 20 วัน -> หา DW **Call**
- หุ้นลง + volume พุ่ง -> หา DW **Put**
- เลือก DW: Sens อยู่ 0.85-1.20 เรียงตามใกล้ 1 ที่สุด, อายุเหลือ >= 30 วัน, spread <= 5%
- รันอัตโนมัติ จ-ศ 17:15 น. (หลังตลาดปิด) ผ่าน GitHub Actions; ไม่มีสัญญาณ = ไม่ส่ง LINE

## DW Top Movers (ทั้งตลาด ไม่สนค่าย ไม่สนหุ้นแม่ ทั้ง Call/Put)

ทุกครั้งที่บอทรัน จะดึง DW **ทุกตัวในตลาด** (ทุกค่าย ทุกหุ้นแม่ ทั้ง Call และ Put ในคราวเดียว ~1,600 ตัว)
แล้วจัดอันดับ Top 10 ตัวที่ **ราคาเปลี่ยนแปลง % แรงที่สุด** เทียบกับการรันเมื่อ ~2 วันทำการก่อน (ไม่สนว่าขึ้นหรือลง) ส่งเข้า LINE ทุกครั้ง

**ข้อจำกัดสำคัญที่ต้องรู้ไว้ก่อนใช้งาน:** โจทย์เดิมที่ขอมาคือ "volume ของ DW" แต่ตรวจสอบแล้วพบว่า:
- API ที่บอทนี้ใช้อยู่ (`dw19club.com`) **ไม่มี field volume ของ DW ให้เลย** (มีแค่ราคา, gearing, sensitivity, implied vol ฯลฯ) — ยืนยันด้วยการดึงข้อมูลจริงแล้ว
- แหล่งที่มี Volume/Value ของ DW จริง (ตลาดหลักทรัพย์ set.or.th และ settrade.com) มีระบบป้องกันบอท (Incapsula) บล็อกการดึงข้อมูลอัตโนมัติ ทดสอบแล้วโดนบล็อกทุก endpoint ที่ลอง จึงนำมาใช้กับบอทที่รันบน GitHub Actions ไม่ได้อย่างน่าเชื่อถือ

จึงใช้ **"% ราคา DW เปลี่ยนแปลง"** เป็นตัวชี้วัดแทน volume (เลือกวิธีนี้ตามที่ผู้ใช้ยืนยันแล้ว) โดย:
- เก็บราคาปิดของ DW ทุกตัวไว้ในไฟล์ `dw_price_history.json` ทุกครั้งที่รัน (เก็บย้อนหลัง `DW_MOVERS_HISTORY_KEEP_DATES` วันทำการล่าสุด) แล้ว commit ไฟล์นี้กลับเข้า repo อัตโนมัติผ่าน GitHub Actions (ต้องเปิด permission `contents: write` ให้ workflow ไว้แล้ว)
- **รันแรกสุด (หรือช่วง 1-2 วันแรกหลังติดตั้ง) จะยังไม่มีอะไรให้เทียบ** จะส่งข้อความแจ้งว่า "ยังไม่มีข้อมูลเปรียบเทียบ" แทน แล้วเริ่มจัดอันดับได้จริงตั้งแต่รอบที่ 2-3 เป็นต้นไป
- ตัด DW ราคาต่ำกว่า `DW_MOVERS_MIN_PRICE` (ค่าเริ่มต้น 0.05 บาท) ทิ้ง เพราะ DW ราคาต่ำขยับทีละ 1 ช่องราคาก็ทำให้ % เปลี่ยนแปลงพุ่งสูงลิ่วทั้งที่ไม่มีนัยสำคัญจริง

ปรับได้ที่ `config.py` หัวข้อ `DW Top Movers`: `DW_MOVERS_ENABLED`, `DW_MOVERS_TOP_N`, `DW_MOVERS_LOOKBACK_RUNS`, `DW_MOVERS_MIN_PRICE`, `DW_MOVERS_HISTORY_KEEP_DATES`

ถ้าในอนาคตมีแหล่งข้อมูล volume ของ DW จริงที่ดึงได้ (เช่น มีบัญชีโบรกเกอร์ที่มี API ข้อมูลตลาด) ค่อยเปลี่ยนให้ `lib/dw_movers.py` ใช้ volume จริงแทนราคาได้ โดยโครงสร้างโค้ดรองรับไว้แล้ว (แก้แค่ตรงที่ไปอ่านค่าจาก normalize ของ DW)

## ตั้งค่า
Secrets (ใช้ชุดเดียวกับบอทเดิมได้): `LINE_CHANNEL_ACCESS_TOKEN`, `LINE_TARGET_IDS` (คั่นด้วย ,)
ปรับเกณฑ์ทั้งหมดที่ `config.py`
Workflow ต้องมี `permissions: contents: write` (มีอยู่แล้วใน `.github/workflows/volume_scan.yml`) เพื่อให้ commit `dw_price_history.json` กลับเข้า repo ได้

## ทดสอบ
    python test_local.py          # จำลองทั้งหมด ไม่ใช้เน็ต ไม่ส่ง LINE (รวมเทส DW Top Movers ด้วย)
    python probe_dw_api.py PTT    # ดู response จริงของ DW API แล้วปรับ DW_FIELDS / DW_API_PAYLOAD
    set DRY_RUN=true & python main.py   # ดึงราคาจริงแต่ยังไม่ส่ง LINE (ค่าเริ่มต้นของ DRY_RUN คือ true)
