# Stock Volume Selective

สแกนหุ้น SET50 (+ TDEX.BK แทนดัชนี) หา **volume ผิดปกติทั้งขาขึ้น/ขาลง** แล้วหา **DW ที่ Sensitivity ใกล้ 1** ส่งเข้า LINE

- หุ้นขึ้น + volume พุ่ง >= 2x ค่าเฉลี่ย 20 วัน -> หา DW **Call**
- หุ้นลง + volume พุ่ง -> หา DW **Put**
- เลือก DW: Sens อยู่ 0.85-1.20 เรียงตามใกล้ 1 ที่สุด, อายุเหลือ >= 30 วัน, spread <= 5%
- รันอัตโนมัติ จ-ศ 17:15 น. (หลังตลาดปิด) ผ่าน GitHub Actions; ไม่มีสัญญาณ = ไม่ส่ง LINE

## ตั้งค่า
Secrets (ใช้ชุดเดียวกับบอทเดิมได้): `LINE_CHANNEL_ACCESS_TOKEN`, `LINE_TARGET_IDS` (คั่นด้วย ,)
ปรับเกณฑ์ทั้งหมดที่ `config.py`

## ทดสอบ
    python test_local.py          # จำลองทั้งหมด ไม่ใช้เน็ต ไม่ส่ง LINE
    python probe_dw_api.py PTT    # ดู response จริงของ DW API แล้วปรับ DW_FIELDS / DW_API_PAYLOAD
    set DRY_RUN=true & python main.py   # ดึงราคาจริงแต่ยังไม่ส่ง LINE (ค่าเริ่มต้นของ DRY_RUN คือ true)
