> Lite รองรับไฟล์และเช็กลิสต์เท่านั้น ข้ามคำสั่งเชื่อมบัญชี จ่ายเงิน และเขียนข้อมูลภายนอก

## ตรวจด้วยข้อมูลในพื้นที่ลูกค้า

สำหรับ Google, BigQuery, เปรียบเทียบการเปลี่ยนแปลง, technical crawl, SERP overlap, Shopify, WooCommerce, คู่แข่ง, UX/UI และ CRO ให้ใช้ `python "{PLUGIN_ROOT}/skills/rainmojo-so-lite/scripts/so_work.py" --check` เพื่อตรวจรุ่นก่อนรับงาน เลือกคำสั่งตามสิทธิ์ รับเฉพาะไฟล์ที่เจ้าของระบุ แยกงานลูกค้า คงส่วนที่ผ่านและขออนุมัติเฉพาะครั้งก่อนสร้างร่าง ห้ามส่งขึ้นเว็บจริง ห้ามส่งข้อมูลลูกค้าไป Daddy Dock

หากขอหลายงานพร้อมกัน ใช้ route และ pipeline ตามหัวข้อ “เรียกหลายสกิลจากงานเดียว” ใน reference/so-work.md อ่านกฎทุกสกิลที่เกี่ยวข้องก่อนทำ ส่งต่อเฉพาะผลที่ผ่านการตรวจในพื้นที่ลูกค้าเดียวกัน

# งานวิเคราะห์ในพื้นที่ลูกค้า

ใช้ไฟล์ที่ผู้ใช้เลือกเท่านั้น แยกโฟลเดอร์ลูกค้าตาม client_workspace เดิม ถ้าใช้ Claude บนเว็บให้แยก Project ต่อลูกค้าและแนบเฉพาะข้อมูลที่อนุญาต การเปิด Project ไม่ได้ทำให้เข้าถึงไฟล์บนคอมพิวเตอร์โดยอัตโนมัติ หากรัน Python ไม่ได้ให้ออกไฟล์สำหรับทำต่อและแจ้งว่ายังไม่เสร็จ

## เริ่มจากไฟล์ ไม่ต้องต่อบัญชี

เรียกจากโฟลเดอร์ scripts ของปลั๊กอินด้วย Python 3.11 ขึ้นไป ใช้ไฟล์ UTF-8 หนึ่งรายการต่อคำขอ หรือส่ง JSON ผ่าน stdin ในเครื่อง เก็บผลในพื้นที่งานที่เลือก ห้ามใส่ข้อมูลลูกค้าลงในโฟลเดอร์ปลั๊กอินหรือพารามิเตอร์เครื่องมือของ Daddy Dock

```sh
python so_work.py --check
python so_work.py request.json
```

ตัวอย่างไฟล์ request.json สำหรับเลือกงาน ใช้รหัส U01 ถึง U30 หรือข้อความภาษาไทยและอังกฤษ ถ้าได้ clarify ให้สอบถามเป้าหมายก่อนตัดสินใจ

```json
{"op":"route","query":"จัดกลุ่มคำค้น"}
```

| เป้าหมาย | คำสั่งใน op | คู่มือ |
|---|---|---|
| Google และ BigQuery | gsc, inspect, sitemaps, ga4, bigquery, psi, crux, crux_history, ads, youtube, language, join, compare_google | [ข้อมูลเจ้าของเว็บไซต์](so-google.md) |
| ตรวจเว็บและติดตามหลังแก้ | crawl, compare, monitor | [ตรวจเว็บไซต์](so-site.md) |
| คำค้นและหน้าที่ควรเขียน | overlap, page_plan | [เทียบผลค้นหา](so-site.md) |
| ร้านค้าและคู่แข่ง | catalog, reconcile, competitor, sync_plan, simulate, rollback_plan | [ตรวจร้านค้า](so-site.md) |
| ประสบการณ์ผู้ใช้และยอดจอง | screen, journey, offer, funnel, shop, prototype, blind, trial, postcheck | [ตรวจแบบและทดลอง](so-ux.md) |
| ลิงก์ พิกัด และหลักฐานด้านเนื้อหา | link_review, index_plan, local_grid, web_analytics, content_review, wp_draft, ai_evidence, template_review, migration_review, experiment_review | [งานเสริม](so-extend.md) |
| หลักฐานและการส่งออก | report, schema | [ส่งออกรายงาน](so-export.md) |

### ทดลองได้ทันที

- ตรวจเว็บจากไฟล์ด้วย `{"op":"crawl","workspace_id":"garden","site":"https://fern.example/","seeds":["https://fern.example/"],"pages":{"https://fern.example/":"<title>สวนเฟิร์น</title>"}}`
- ตรวจโครงสร้างด้วย `{"op":"schema","jsonld":{"@context":"https://schema.org","@type":["Product","Thing"],"name":"ชา"}}`
- ออกแบบตัวอย่างด้วย `{"op":"prototype","lang":"th","kind":"service"}` ถ้าไม่มีคู่มือแบรนด์จะได้ HTML สองแบบใน choices ให้ผู้ใช้เลือกก่อนนำไปใช้จริง ถ้าของเดิมผ่านให้ใส่ baseline_pass เป็น true เก็บแบบเดิม เว้นแต่ได้รับคำสั่งให้ทำทางเลือกแยก
- ส่งออกรายงานด้วย `{"op":"report","audit":{"scalars":{"clicks":0,"orders":null}},"source":"export","timezone":"Asia/Bangkok","lang":"th"}` ใช้ `python so_work.py request.json --export NEW_DIRECTORY` ชื่อโฟลเดอร์ใหม่ในพื้นที่ลูกค้า เก็บ rows และ datasets ของ audit ต้นทางไว้เสมอ คำสั่งนี้อ่านชั้น scalars เท่านั้น

การเปรียบเทียบหน้าจอใช้ผู้ตรวจแยกจากผู้เขียน 2 คน ตัดชื่อรุ่นและข้อมูลชี้นำ บันทึกผลพร้อมเกณฑ์ หลักฐานและรหัสปัญหา ให้เจ้าของตัดสินก่อนแก้ ตรวจซ้ำเฉพาะข้อที่เลือก ไม่สรุปว่ายอดเพิ่มจากการเลือกแบบหรือดูข้อมูลก่อนและหลังอย่างเดียว

## เรียกหลายสกิลจากงานเดียว

เมื่อพบหลายเจตนา ให้เรียก route เพื่อดู tasks และ separate ก่อน เก็บงานที่ต้องขอสิทธิ์แยกไว้ให้เจ้าของพิจารณา อ่าน SKILL.md ของแต่ละงานตามชื่อในตาราง SKILLS ใน so_work_pipeline.py (Lite เติม -lite) ครั้งเดียวต่อสกิล ใช้กฎอนุมัติของแต่ละงานเสมอ หากขาดไฟล์หรือพื้นที่รันให้รายงานข้อจำกัด ห้ามอ้างว่ารันแล้ว ตัวประสานรันเฉพาะฟังก์ชันในเครื่อง ไม่เปิดโมเดลหรือเรียกบัญชีแทนผู้ใช้

ตัวอย่างไฟล์สำหรับตรวจเว็บเดิมกับเว็บใหม่ แล้วสรุปผลอัตโนมัติ

```json
{"op":"pipeline","workspace_id":"team","site_id":"demo","site":"https://demo.example/","timezone":"Asia/Bangkok","tasks":{
 "baseline":{"seeds":["https://demo.example/"],"pages":{"https://demo.example/":"<title>Old</title>"}},
 "crawl":{"seeds":["https://demo.example/"],"pages":{"https://demo.example/":"<title>New</title>"}},
 "compare":{}
}}
```

ใช้ python so_work.py request.json หรือเพิ่ม --export พร้อมชื่อโฟลเดอร์ใหม่ บันทึก steps และ digest แยกจากไฟล์ลูกค้าอื่นตามกฎเดิม คำสั่ง compare ใช้ผล baseline กับ crawl ที่สร้างในรอบเดียวกัน เพิ่ม gsc และ page_plan เพื่อส่งแถวที่ผ่านการตรวจไปหาหน้าปลายทาง โดย gsc ต้องมี date, query, page และยอดรวมที่สอดคล้องกัน ระบบคงป้าย partial เมื่อเป็นคำค้นเฉพาะแถวที่มองเห็น ห้ามเรียกยอดนี้ว่ายอดรวมทั้งเว็บ เพิ่ม overlap, catalog ที่ระบุ store หรือ funnel ได้ตามข้อมูลที่มี งานที่ถูกระงับไม่ออกรายงานและไม่อนุมัติการเขียน

รุ่น Lite ใช้การตรวจจากไฟล์เท่านั้น การเผยแพร่ WordPress จบที่แบบร่าง ไม่เชื่อมบัญชีหรือเขียนข้อมูลจริงด้วยคำสั่งชุดนี้

## เว็บพร้อมให้ AI ใช้งานหรือยัง

ตรวจในเครื่องได้โดยไม่ต้องติดตั้ง Modern Web Guidance เมื่อผู้ใช้ขอประเมินเว็บสำหรับ AI
หรือขอตรวจแบบครบชุด ให้เรียก aiso-agent-readiness-lite และส่งผลเข้า report-lite
ถ้ามีหลายงาน ใช้ tasks.agent_web พร้อม pages เป็นคู่ URL กับ HTML ของเว็บเดียวกัน
หรือใช้ "agent_web": {} ต่อจาก crawl ที่มี pages ในงานเดียวกัน ตรวจครั้งละไม่เกิน 50 หน้าและ 8 MB
แยกผลจาก AI Search ซึ่งตรวจหลักฐานการอ้างถึง ห้ามส่ง HTML หรือค่าฟอร์มให้บริการภายนอก

ตัวอย่างงานในเครื่อง

~~~json
{"op":"pipeline","site":"https://tea.example/","site_id":"tea","workspace_id":"demo","timezone":"UTC","tasks":{"agent_web":{"pages":{"https://tea.example/":"<main><h1>Tea</h1><form><label for='q'>Search</label><input id='q' name='q'><button>Find</button></form></main>"}}}}
~~~

แสดงจำนวนปุ่มหรือลิงก์ที่ขาดชื่อ ช่องกรอกขาดป้าย และจุดคลิกที่ใช้แท็กทั่วไป
แยกฟอร์ม WebMCP ที่ระบุชื่อกับคำอธิบายครบ ฟอร์มที่ยังขาดข้อมูล และสัญญาณในสคริปต์ที่ฝังในหน้า
ไม่สรุปว่าใช้ได้จริงจากสัญญาณ ไม่หักคะแนนเมื่อไม่พบ ไม่เรียกเครื่องมือ ไม่ทดสอบธุรกรรม
แนะนำ HTML มาตรฐานที่ใช้กับคีย์บอร์ดได้และทดสอบซ้ำก่อนแก้เว็บจริง
หากต้องการคำแนะนำเรื่องความเข้ากันได้ของเบราว์เซอร์ ให้เสนอคู่มือ Chrome เป็นตัวเลือกแยก
ห้ามติดตั้งอัตโนมัติหรือส่งโค้ด ข้อมูลลูกค้า หรือ URL ของลูกค้าไปกับคำค้น
