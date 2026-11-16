# Project 314 — HI-Small บน localhost

## Windows

1. แตก ZIP ให้เรียบร้อยก่อน ห้ามเปิดตัวรันจากใน ZIP
2. ต้องมี Python 3 ในเครื่อง
3. ดับเบิลคลิก `start-localhost.bat` เบราว์เซอร์จะเปิดให้อัตโนมัติ
4. ถ้าเบราว์เซอร์ไม่เปิด ให้เข้า **http://localhost:8765/**
5. เปิดหน้าต่างเซิร์ฟเวอร์ค้างไว้ระหว่างใช้งาน กด Ctrl+C เพื่อหยุด

## macOS / Linux หรือรันผ่าน Terminal

```bash
python3 serve.py
```

บน Windows ใช้ `py -3 serve.py` หรือ `python serve.py`

ถ้า port 8765 ถูกใช้งาน ให้รัน `python3 serve.py --port 8766` แล้วเข้า http://localhost:8766/

### เปิดจาก iPad / มือถือ ใน Wi-Fi เดียวกัน

บน Mac:

```bash
python3 serve.py --lan
```

เทอร์มินัลจะพิมพ์ URL เช่น `http://192.168.1.23:8765/` เปิดลิงก์นั้นบน iPad  
iPad กับ Mac ต้องอยู่ Wi-Fi เดียวกัน ห้ามใช้ `localhost` บน iPad เพราะหมายถึงตัว iPad เอง  
ถ้าต่อไม่ได้ ให้ดู Firewall ของ macOS ว่าอนุญาต Python หรือไม่

## สิ่งที่เพื่อนต้องรู้

- localhost หมายถึงเครื่องของผู้ที่เปิดลิงก์ เพื่อนต้องดาวน์โหลดชุดนี้และเริ่มเซิร์ฟเวอร์บนเครื่องตัวเองก่อน ส่งลิงก์อย่างเดียวจะยังเปิดไม่ได้
- ใช้เฉพาะผล HI-Small จากงานนี้ ไม่ต้องติดตั้ง pandas, Node.js หรือ ChatGPT เพื่อเปิดแดชบอร์ด
- หน้าเว็บอ้างอิง `12_hi_small_quality_report.ipynb` และผล Parquet จากกฎชุดเดียวกัน ตรวจครบ 5,078,345 ธุรกรรม × 11 คอลัมน์ ไม่ใช่ตัวอย่างรายวัน
- โหมดพรีเซนต์เหลือสองแท็บ: Quality Report และ Schema ไม่มี Overview / Preview / Lineage, ไม่มี Import, ตัวกรองวันที่, Source volume, recommendations หรือ trace รายแถว
- ผลที่แสดงเป็น schema/value quality audit ไม่ใช่ความแม่นยำของโมเดล และไม่ได้ตรวจ duplicate, cross-file joins หรือความถูกต้องของ label ตามโลกจริง
- หากไม่ต้องการติดตั้ง Python สามารถเปิด `index.html` ตรง ๆ ใน Chrome/Edge ได้เช่นกัน แต่ URL จะเป็น file:// แทน localhost
- ข้อมูลและโค้ดหน้าเว็บอยู่ใน index.html แล้ว อินเทอร์เน็ตใช้เพียงโหลดฟอนต์เสริมและเปิดลิงก์ภายนอก หากไม่มีอินเทอร์เน็ตจะใช้ฟอนต์สำรอง

ต้องการอัปเดตเว็บหลังรัน full-file report ใหม่ ให้รัน `python scripts/build_project_314_localhost.py` จาก project root
