> Lite รองรับไฟล์และเช็กลิสต์เท่านั้น ข้ามคำสั่งเชื่อมบัญชี จ่ายเงิน และเขียนข้อมูลภายนอก

# ตรวจ UX และทดลองต้นแบบในเครื่อง

ใช้ Python 3.10 ขึ้นไป เปิดจากโฟลเดอร์ปลั๊กอิน เรียก `python skills/rainmojo-so-lite/scripts/so_ux.py payload.json` หรือส่ง JSON ทาง stdin ในโค้ดใช้ `so_ux.run(payload)` หลังเพิ่ม scripts ใน import path. อ่าน status ทุกครั้ง ผล invalid คืน exit 1 ทาง CLI ส่วน blocked, stale, unknown, partial และ inconclusive เป็นผลตรวจที่ยังอนุมัติไม่ได้ ทุกคำสั่งให้ live=false ไม่มีตัวเปิดทดลอง เขียน CMS หรือส่งออกเครือข่าย

ลงทะเบียนขอบเขตลูกค้า เป้าหมาย หน้า เหตุการณ์ยืนยัน รอบวัด อุปกรณ์ ภาษา ผู้อนุมัติ และสิทธิ์ก่อนเก็บข้อมูล ใช้ client_workspace route กับไฟล์จริงก่อนบันทึกเสมอ เก็บ uploads อ่านอย่างเดียว Full รวมผลตรวจใน audit ก่อนสรุป Lite ใช้ไฟล์และตัวอย่างในเส้นทางของ Lite ส่วน Connector ทำเฉพาะในระบบของเจ้าของ ถ้าไม่มีสิทธิ์ใช้เบราว์เซอร์ให้รับค่าที่วัดจากไฟล์ ไม่ส่งหน้าหรือเหตุการณ์ไปที่บริการไลเซนส์ ใช้เฉพาะรหัสสั้นแทนตัวบุคคล หลักฐานในผลหมายถึงรหัสอ้างอิงภายในที่ปิดข้อมูลแล้ว โปรแกรมปฏิเสธคีย์อ่อนไหวและคอลัมน์เหตุการณ์นอกสัญญา แต่ไม่ได้ตรวจความปลอดภัยของข้อความในทุกช่อง เจ้าของต้องลบข้อมูลที่ระบุตัวบุคคลและความลับก่อนส่งเสมอ

## B38-B40 หลักฐานรายจุด

```json
{"op":"screen","client":"demo","goal":"quote","device":"phone","lang":"th","width":320,"height":740,"zoom":1,"theme":"light","font":"fallback","state":"loaded","time":"2026-06-12T10:20:00+07:00","source":"dom","redacted":true,"items":[{"evidence":"sample-1","selector":"#action","box":[16,280,288,48],"scroll_width":288,"interactive":true,"color":"#ffffff","background":"#253124","clipped":false,"brand_match":true}]}
```

- box ใช้ x, y, กว้าง, สูง หน่วย CSS px ระบุ zoom เป็นตัวคูณ เช่น 2 หมายถึง 200% ตรวจแต่ละขนาด 320, 390, 768, 1440 และฟอนต์สำรองในอุปกรณ์จริงด้วย source=image รับข้อสังเกตที่มองเห็น เช่น clipped, overflowing, grid, alignment, spacing, hierarchy, balance, consistency และ brand_match ห้ามสรุปพื้นที่กดและการเลื่อนจากภาพ สำหรับ DOM ใช้สีทึบที่วัดจริง large_text และ spacing_exception ต้องมีเหตุผลตามข้อยกเว้น การพบปุ่มเล็กเป็นจุดให้ตรวจต่อ KEEP ครอบคลุมเฉพาะสิ่งที่ตรวจ
- `{"op":"journey","agent_ready":true,"steps":[{"check":"keyboard_focus","passed":false,"selector":"#action","evidence":"shot-3","action":"tab"}]}` ใช้ agent_ready จากผล agent_readiness เดิม ใส่ human เป็นวัตถุแยกมี passed และตำแหน่งหลักฐานเมื่อคนลองจริง ตรวจสัมผัส คีย์บอร์ด โฟกัส บทอ่านและข้อยกเว้น WCAG 2.2 AA ด้วยคน
- `{"op":"offer","steps":[]}` แสดงรายการ pending ให้ใช้บรีฟและเป้าหมายเดิมกรอกทีละข้อด้วยรูปแบบเดียวกับ journey แต่ละจุดต้องมี evidence พร้อม selector แบบง่ายหรือ box ทดสอบความเข้าใจ ถ้าขาดหลักฐานรีวิวให้เว้นออก ห้ามแต่งคำรับรอง

## B41 ไฟล์จากเจ้าของ

```json
{"op":"funnel","source":"ga4","authorized":true,"period":["2026-05-01","2026-05-31"],"unit":"user","stages":["visit","pick","pay"],"counts":[400,80,28],"sampled":false,"complete":true}
```

ผลตัวอย่างเท่ากับ 7% ใช้ยอดสะสมกลุ่มเดียวกัน เรียงตามขั้นที่ล็อกไว้ อธิบายส่วนต่างได้แต่ยังไม่ทราบสาเหตุหรือเส้นทางรายคน หากข้อมูลขาด สุ่ม หรือฐานเป็นศูนย์ อัตราเป็น null แยกแหล่งและรุ่นการเก็บข้อมูลก่อนรวมไฟล์ GA4, BigQuery, Clarity, Hotjar, Contentsquare, PostHog หรือ Matomo ให้เจ้าของยืนยันสิทธิ์ นิยามและความครอบคลุมของไฟล์ที่แปลงแล้ว ไม่ดึง API และไม่รับคลิป

แทน counts ด้วย events เป็นรายการ JSON หรือ csv เป็นข้อความ UTF-8 มีหัวคอลัมน์ user, session, event, time, stage จำเป็น ใช้รหัสปลอม เช่น u1 และ e2 ระบุเวลา ISO 8601 พร้อมเขตเวลา ใช้ seq จำนวนเต็มเมื่อเวลาซ้ำ ถ้าไม่ทราบจะกันหน่วยนั้นออกและงดสรุป เลือก unit เป็น user หรือ session ตามที่กำหนดก่อนวัด ขั้นสุดท้ายที่เป็นยอดสั่งซื้อให้ใส่ store, transaction, currency ตัวพิมพ์ใหญ่สามตัว และ refund เป็น true หรือ false หักรายการซ้ำด้วยร้านและรหัสธุรกรรม แยกจำนวนคืนออกจากยอดสั่ง ไม่คำนวณรายได้ ระบุ target เฉพาะเหตุการณ์คลิกเพื่อตรวจซ้ำเป้าเดียวในหนึ่งวินาที dead เป็นผลจากการสังเกตและ scroll เป็นเปอร์เซ็นต์ 0-100 ใช้ตัวอย่าง CSV ใน tests/test_so_ux.py

## B42-B43 ต้นแบบ

```json
{"op":"prototype","kind":"product","lang":"th"}
```

ใช้กับ service, product, contact, campaign, signup, clinic, hotel และภาษา th หรือ en เปิด choices แต่ละรายการด้วยการเขียนค่า html เป็นไฟล์ UTF-8 ในพื้นที่ตัวอย่างที่อนุญาตแล้วเปิดในเบราว์เซอร์ มี tokens และ sha256 ประกอบ ส่งชื่อ choice เป็น clay หรือ moon หลังเจ้าของเลือก ถ้าไกด์ขัดกันให้ตั้ง brand_conflict=true ถ้าของเดิมผ่านให้ส่ง baseline_pass=true เพื่อ KEEP เว้นแต่สั่ง alternative ชัดเจน ไกด์เดิมใช้ค่าที่เจ้าของยืนยันจาก brand.md หรือ brand-guidelines.md โดยไม่ย้ายหรือแก้ต้นฉบับ เช่น

```json
{"op":"prototype","guide":{"source":"brand-guidelines.md","confirmed":true,"name":"Orchard","font":"Tahoma","paper":"#ffffff","ink":"#122334","accent":"#803a28"}}
```

เนื้อหา ภาพ ตัวเลือก ราคา และการกดเป็นตัวอย่างสมมุติทั้งหมด ขอบเขต CSS อยู่ใต้ #so-preview แยกไฟล์นี้จากโค้ดจริง บันทึกสมมติฐาน วันทบทวน และสิ่งห้ามทำก่อนทดลอง เมื่อปรับของจริงต้องจัดทำผลต่างและภาพก่อนหลังแยกจากตัวอย่าง ใช้เฉพาะส่วนที่ตรวจและอนุมัติพร้อมจุดย้อนกลับ ห้ามใช้ทั้งไฟล์แทนธีม

`python skills/rainmojo-so-lite/scripts/so_ux_browser.py --kind product --lang th --choice moon --capture` ใช้ Playwright และ Chrome ที่ติดตั้งในเครื่องเฉพาะต้นแบบสมมุติ ให้ขนาด ตำแหน่ง และ PNG แบบ base64 เมื่อขอ ทดสอบโฟกัส ย้อนกลับ สต็อกเปลี่ยน ยืนยันซ้ำ และขยายข้อความ 200% ผล fontFamily เป็นค่า CSS ต้องตรวจฟอนต์ที่แสดงจริงกับสระไทยด้วยคน

```json
{"op":"shop","platform":"shopify","sku":"S","variants":[{"sku":"S","price":550,"stock":2}],"current_price":550,"current_stock":1,"quantity":1,"displayed_price":550,"shipping":30,"fees":10,"displayed_total":590,"addon":200,"addon_selected":false,"terms_visible":true,"checkout_right":false}
```

ใช้ platform woocommerce ได้ด้วย ใช้หน่วยเงินย่อยเดียวกันตลอด ส่งผลตรวจ category, filter, gallery, cart, refund, retry, checkout เป็น boolean และแจ้ง promo_expired หรือ addon_preselected เมื่อพบปัญหา ถ้าไม่มี theme_right หรือ checkout_right ส่งข้อเสนอเท่านั้น ไม่เปลี่ยนราคา สต็อกหรือจ่ายเงินจริง

## B44 แยกผลประเมินแบบปิดชื่อและการทดลองจริง

ผู้จัดสอบปิดชื่อ แยกไฟล์และล็อกเกณฑ์ก่อน ส่ง op=blind พร้อม prepare, locked, redacted เป็น true และ digests เป็น SHA-256 สองค่า จะได้ตำแหน่ง X/Y แบบสุ่ม (เริ่มที่ 0) เก็บผลนี้แยก ห้ามส่งให้ผู้ตัดสิน ตรวจการปิดชื่อด้วยคน ผู้ตัดสินอิสระสองรายส่งหลักฐานโดยไม่เห็นคำตอบกัน ล็อกใบลงคะแนนแล้วใช้

```json
{"op":"blind","locked":true,"ballots":[{"judge":"j1","choice":"X","evidence":"case-2"},{"judge":"j2","choice":"Y","evidence":"case-4"}]}
```

ถ้าต่างกันให้เพิ่มผู้ตัดสินคนที่สาม เลือก X, Y หรือ tie ไม่มีเสียงข้างมากให้เสมอและคงของเดิม โปรแกรมไม่ได้รับรองความเป็นอิสระของผู้ตัดสิน

```json
{"op":"trial","plan":{"id":"test-5","entry":"visit","metric":"pay","owner":"lead","guardrail":"refund","unit":"user","start":"2026-03-01","end":"2026-04-30","stable":true,"stop":"fixed","cost":0,"minimum_per_arm":400,"power":0.8,"mde":0.05,"split":0.5,"srm_alpha":0.01,"followup_days":5},"groups":[{"n":500,"clicks":110,"confirmed":35},{"n":500,"clicks":160,"confirmed":35}],"as_of":"2026-05-07","randomized":true,"contamination":false,"missing":false,"guardrail_ok":true}
```

ส่ง plan อย่างเดียวเพื่อตรวจแผน ต้องล็อกขนาดตัวอย่างและกำลังจากการคำนวณตามอัตราฐานของงานก่อนเก็บข้อมูล ระบุผู้มีสิทธิ์หยุด งบ สัดส่วนกลุ่มแรก เกณฑ์ป้องกันความเสียหายและวันติดตามผล ขออนุมัติแยกทุกครั้งที่เปิดด้วยระบบของเจ้าของ โปรแกรมตรวจเฉพาะไฟล์สองกลุ่มอิสระ ผลต่างกลุ่มสองลบกลุ่มแรกเป็นจุดเปอร์เซ็นต์ ช่วง 95% จากช่วง Wilson ของแต่ละสัดส่วน ตรวจสัดส่วนผิดแผนด้วยการประมาณปกติสองด้าน ระงับกรณีคาดหมายต่ำกว่า 5 ไม่หยุดก่อนกำหนดและไม่เลือกผู้ชนะ ผลคนละช่วงเวลาใช้ randomized=false ห้ามสรุปเหตุจากตัวเลข เปรียบเทียบ SEO ต่างหน้าด้วยงาน seo-experiment แยกต่างหาก

## B45 ตรวจผลรายโฮสต์

`{"op":"postcheck","host":"codex","edition":"full","before":{"flow":true},"after":{"flow":false},"review_on":"2026-07-15"}` ส่ง true/false ต่อรายการและใช้ null เมื่อยังตรวจไม่ได้ อ่านรายการที่เหลือใน pending ตรวจกรณีหลุดทุกข้อ พร้อม approved_hash และ current_hash ของต้นทางก่อนแก้ ถ้าเปลี่ยนให้ขอผลต่างใหม่ ส่ง business_trial ตาม trial แยกเมื่อครบกำหนด รวมหลายผลด้วย receipts เป็นรายการของวัตถุข้างต้นต่างคู่ host กับ edition (full, lite, connector) ทวนหลักฐานแยกทุกโฮสต์จริง รวมผลทดสอบจากเครื่องและภาคสนาม ห้ามอนุมานการผ่านจากโฮสต์อื่น ผลเทคนิคผ่านไม่ให้สิทธิ์ปล่อยรุ่นหรือย้อนระบบ ต้องตรวจสิทธิ์ รหัสที่เลือก เวอร์ชัน ผลต่าง ข้อมูลสำรองและอายุการอนุมัติกับเจ้าของ

## บัญชีแหล่งที่มาและการตรวจ

- RSO-066 จาก docs/operations/so-six-groups.md B38-B45 และชุด implementation วันที่ 2026-12-15 ของเจ้าของ ได้แก่ ux-cro.md, ux-cases.csv, cleanroom.md, review-gate.md, blind-test.md และ work-plan.md ใช้เฉพาะข้อกำหนดและเกณฑ์เปิด
- โค้ด คำสั่ง SVG และข้อมูลสมมุติสร้างใหม่ในโครงการนี้ การทดสอบสาธิตใช้จำนวนและชื่อสมมุติ ไม่ใช้ข้อมูลลูกค้า ชุดสอบปิด หรือโค้ดคู่แข่ง
- Python 3.12.10 standard library (PSF) สำหรับคำนวณในเครื่อง Playwright Python 1.64.1 (Apache-2.0) และ Chrome 158.0.8127.108 ที่ผู้ใช้ติดตั้งเป็นเครื่องมือทดสอบเสริม ไม่รวมไบนารีหรือโค้ดจากผู้ให้บริการ ฟอนต์เรียกจากเครื่อง เกณฑ์ที่เกี่ยวข้องจากข้อกำหนดเจ้าของอ้าง WCAG 2.2 AA เพื่อคัดจุดที่ต้องตรวจด้วยคน
- `python -m unittest discover -s tests -p "test_so_ux*.py" -v` เปิดการทดสอบเบราว์เซอร์เพิ่มด้วยตัวแปร SO_UX_BROWSER=chrome ในเครื่องที่พร้อม งานนี้ไม่แทนการสอบปิด การตรวจโดยคนอิสระ หรือการอนุมัติจากเจ้าของ

For postcheck receipts provide host/edition pairs codex/full, claude-code/full, cowork/full, antigravity/full, lite/lite and claude-web/connector. A missing pair is unknown. Technical checks cannot authorize release.
