# อัปเดตทีม — 30 ตุลาคม 2026

งานรอบนี้คือปรับหน้าเว็บให้ใช้งานง่ายขึ้น แสดง Knowledge Graph จากข้อมูลจริง
และรันชุดทดสอบโค้ด Large ไม่ใช่การประเมินโมเดลบน held-out Test เพิ่ม

## สิ่งที่เสร็จและรวมในรอบ push นี้

- เพิ่ม React/Vite investigation workspace โทนเครื่องมือธนาคาร พร้อมค้นหาบัญชี
  ตัวกรอง dataset/Bank/Entity ตารางทะเบียน และหน้าสำรวจบัญชีพร้อมหลักฐานธุรกรรม
  ปรับ Streamlit เดิมให้อ่านง่ายขึ้นและแจ้งเมื่อไม่มีไฟล์คะแนนรายบัญชี
- รวมทะเบียนจาก **HI-Small, LI-Small และ HI-Large** ครบ **4,614,111 โหนด**
  แยก Account/Entity/Bank และแยก identity ตาม dataset กับธนาคาร
  ชุดที่ไม่มีไฟล์จริง เช่น Medium และ LI-Large แสดงว่า unavailable
- หน้าแรกมีทั้งกราฟความสัมพันธ์จริงจาก Neo4j และ WebGL inventory canvas
  ที่วาดหนึ่งจุดต่อโหนดต้นทางครบทุกตัว พร้อมซูม/เลื่อน/เลือกข้อมูลจริง
  ตำแหน่งจุด inventory ไม่ได้แทน community หรือความเสี่ยง และจุดทับกันเมื่อย่อ
- เพิ่ม Neo4j Community + Neo4j Browser นำเข้าครบ **17,681,584 เส้น**:
  OWNS 3,358,124 / HELD_AT 3,358,124 / TRANSFERRED_TO 10,965,336
  ตรวจจำนวนกับฐานข้อมูลจริงแล้ว ไม่พบเส้นโอนเงินข้าม dataset
  หน้าเว็บแสดง subgraph สูงสุด 20 บัญชีข้างเคียง ส่วนฐานข้อมูลเก็บกราฟครบ
- เพิ่ม Dockerfile, Coolify Compose, ตัวเตรียมข้อมูลและตัวตรวจฐานข้อมูล
  ทดสอบ container จริงแล้วอ่าน inventory, กราฟทุก dataset และเครือข่ายบัญชีได้
  **ยังไม่ได้ deploy บน homelab** เพราะ SSH/Tailscale ไปเครื่องปลายทาง timeout

## ขอบเขตข้อมูลและผลทดสอบ

- Ownership ใช้ครบจากไฟล์ต้นทาง แต่ transaction edges จำกัดช่วงสังเกต:
  HI/LI-Small วันที่ 3–6 กันยายน 2022; HI-Large วันที่ 3–6 สิงหาคม 2022
- คะแนน Large ในหน้านี้มาจากผล August validation ที่บันทึกไว้
  ไม่ใช่ผล September หรือ Calendar และไม่ได้ฝึกโมเดลหรือ score Test ใหม่
- ชุดทดสอบโค้ด Large ที่ขอรอบก่อน: **24 passed**
  ([รายละเอียด](large_code_tests_2026-10-29.md)) ไม่ได้รัน pipeline Large ทั้งชุดใหม่
- ตรวจล่าสุดก่อน push: **pytest 108 passed, 1 skipped, 4 warnings เดิม (36.17s)**;
  Node tests 2 passed; frontend production build ผ่าน (1.32s)
- Chrome แสดงกราฟ Neo4j พร้อมโหนดและเส้นจริงแล้ว error ฐานข้อมูลเดิมหายไป
  Docker Desktop ต้องทำงานขณะใช้ KG; เมื่อฐานข้อมูล offline API แจ้ง503 พร้อมวิธีแก้

## วิธีเปิดและสิ่งที่ทีมต้องมี

อ่าน [คู่มือ KG](../docs/local_knowledge_graph.md) และส่วน React workspace ใน
[README](../README.md) ก่อน ต้องมีข้อมูล/processed catalog ในเครื่องด้วย:
การ pull Git อย่างเดียวไม่ได้ดาวน์โหลด dataset หรือฐานข้อมูลหลาย GB

```sh
npm --prefix app/web ci
npm --prefix app/web run build
# เมื่อมี source artifacts ครบ แต่ยังไม่มี SQLite catalog:
.venv/bin/python -m src.visualization.system_catalog --build
# เปิด Docker Desktop ก่อนคำสั่งนี้:
.venv/bin/python scripts/start_kg.py
.venv/bin/python -m src.visualization.investigation_server
```

เปิด http://127.0.0.1:8765; Neo4j Browser http://127.0.0.1:7474/browser/
รหัส Neo4j สร้างแยกในแต่ละเครื่อง ดูตำแหน่งไฟล์ในคู่มือ ห้ามใส่ใน Git

## งานต่อ

1. คืนการเชื่อมต่อ homelab หรือเลือก VPS แล้วทำตาม [deployment handoff](../deploy/README.md)
2. ตรวจ resource และ runtime บนเซิร์ฟเวอร์จริง รวมถึงสิทธิ์เข้าดูก่อนแชร์ลิงก์นอกเครื่อง
3. กราฟทั้งหมดแบบมีเส้นพร้อมกันและการทดสอบผู้ใช้พร้อมกันยังไม่ได้ยืนยัน

รอบ push นี้ส่ง source, tests, คู่มือ, รายงาน และตัวอย่าง KG HTML เท่านั้น
raw dataset, SQLite/Neo4j stores, export CSV, credentials, node_modules,
frontend dist และ deployment bundle 1.19 GB ยังคงถูก ignore และไม่ขึ้น Git
