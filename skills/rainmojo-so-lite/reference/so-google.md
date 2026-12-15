> Lite รองรับไฟล์และเช็กลิสต์เท่านั้น ข้ามคำสั่งเชื่อมบัญชี จ่ายเงิน และเขียนข้อมูลภายนอก

# อ่านข้อมูล Google ตามสิทธิ์ของเจ้าของ

RSO-060 B13-B18 ใช้ Python 3.10 ขึ้นไปกับไลบรารีมาตรฐาน ชุดทดสอบใช้ 3.11 ขึ้นไป โค้ดไม่เขียนไฟล์ ไม่ส่งผ่าน Daddy Dock และไม่เปิดใช้กับผู้ใช้โดยอัตโนมัติ ให้โฮสต์ตรวจสิทธิ์รุ่นและพื้นที่ลูกค้าก่อนเรียกเสมอ

## เริ่มด้วยไฟล์ใน Lite หรือ Full

ส่ง JSON หนึ่งรายการทาง stdin ไปที่ `python skills/rainmojo-so-lite/scripts/so_google.py` หรือเรียก `so_google.run(payload)` หลังเพิ่มโฟลเดอร์ scripts ในเส้นทางนำเข้า ใช้ UTF-8 ขนาดไม่เกิน 32 MiB ระบุ workspace_id และ site_id ทุกครั้ง ใน PowerShell ลองตัวอย่างสมมุตินี้

```powershell
'{"op":"gsc","workspace_id":"demo","site_id":"a","property":"https://a.example/","start":"2026-06-01","end":"2026-06-01","dimensions":["query"],"csv":"query,clicks,impressions\ntea,8,30","total":{"clicks":15,"impressions":50}}' | python skills/rainmojo-so-lite/scripts/so_google.py
```

คาดว่า calls เป็น 0, row_clicks เป็น 8 และ click_gap เป็น 7 ไม่มีการสร้างคำค้นเติมยอด โหมด file เป็นค่าเริ่มต้น ให้โฮสต์อ่านไฟล์จาก uploads ที่ได้รับสิทธิ์และแปลงชื่อคอลัมน์ให้ตรงก่อนส่งผ่าน csv หรือ rows ซึ่งเป็นรายการ JSON ใช้ตัวเลขไม่คั่นหลักพันและ CTR แบบสัดส่วน ใช้ raw สำหรับผล JSON จากบริการตามรายการด้านล่าง ไม่ส่งพาธ ลิงก์ดาวน์โหลด หรือข้อมูลรับรองลงในคำขอ

- measured มีข้อมูลตามขอบเขตที่แสดง ส่วน partial ให้อ่าน reasons ก่อนนำไปสรุป unavailable ให้ค่า null และ CLI จบด้วยรหัส 2 แยกจากค่าศูนย์จริง
- ระบุที่มารายช่องด้วย evidence_id และตำแหน่ง เช่น `/value/rows/0/clicks` เก็บ scope, input_kind, fetched_at, reasons และรหัสรอบของโฮสต์ไปด้วย fetched_at คือเวลาประมวลผล รหัสเป็นแฮชของขอบเขตกับข้อมูล ไม่ใช้แทนการรับรองสิทธิ์
- ใช้ op compare กับ left และ right ที่เป็นผลทั้งก้อนจากบัญชีและขอบเขตเดียวกัน ตรวจ equal และ coverage_equal แยกกัน ระบุ account ในไฟล์เมื่อเทียบกับ API ระวังการเปิดเผยคำค้นและ URL ให้ใช้ผลภายในพื้นที่เดิมเท่านั้น

## เชื่อมตรงใน Full

โฮสต์ของเจ้าของต้องแยก process ต่อบัญชีและลูกค้า เลือกบัญชีและตรวจสิทธิ์ทรัพยากรกับ Google ก่อนออกค่าผูก ห้ามให้ข้อความในแชตหรือไฟล์นำเข้ากำหนด environment ใช้ OAuth ของผู้ใช้พร้อม openid และสิทธิ์ขั้นต่ำของบริการ เพิ่ม webmasters.readonly, analytics.readonly, bigquery.readonly หรือ yt-analytics.readonly เฉพาะงานนั้น Google Ads ต้องมี adwords และบัญชีที่จำกัดสิทธิ์อ่าน ส่วนตรวจภาษาใช้ cloud-translation แยกสิทธิ์จากงานอื่น ถ้าบังคับการอ่านอย่างเดียวไม่ได้ให้ใช้ไฟล์

ให้โฮสต์ส่ง access token อายุสั้นใน SO_GOOGLE_TOKEN ผ่านสภาพแวดล้อมส่วนตัว ไม่ใส่ในคำสั่ง ไฟล์โครงการ บันทึก หรือผลรายงาน การเข้าสู่ระบบ ต่ออายุ และถอนสิทธิ์อยู่ที่โฮสต์และ Google เมื่อยกเลิกให้หยุด process เดิม ถอนการเชื่อมต่อที่ Google และล้างตัวแปรหรือกำหนด enabled เป็น false ทุกงาน API ตรวจ sub จาก UserInfo ก่อนอ่าน ไม่เลือกบัญชีแรก ใช้ SO_GOOGLE_BINDING เป็นข้อความ JSON ของสิทธิ์ที่ตรวจแล้ว ตัวอย่างไม่มีความลับ

```json
{"workspace_id":"demo","site_id":"a","account":"123","enabled":true,"ops":["connection","gsc","inspect","sitemaps"],"quota":8,"property":"https://a.example/"}
```

เพิ่ม `"mode":"api","account":"123"` ในคำขอที่มีรหัสตรงกัน ลบข้อมูลไฟล์ทิ้ง เริ่มจาก op connection ซึ่งยืนยันตัวตนเท่านั้น quota เป็นจำนวนคำขอ HTTP ต่อการทำงาน รวมตรวจบัญชี สูงสุด 50 ครั้ง โฮสต์ยังต้องคุมโควตารวมและสิทธิ์จริง ระบบไม่ลองซ้ำเอง 401, 403, 404 และ 429 ต้องตรวจเหตุผลก่อนทำงานต่อ

## ลงชื่อเข้าใช้บนเครื่องด้วย OAuth Desktop

ใช้วิธีนี้แทนการจัดหา SO_GOOGLE_TOKEN เอง เฉพาะเมื่อเจ้าของเลือกเชื่อมบัญชี จัดเตรียม Python environment ส่วนตัวพร้อม `python -m pip install "google-auth-oauthlib>=1.2.2,<2" "keyring>=25,<27"` และเปิด API ที่จะใช้ใน Google Cloud ของเจ้าของ สร้าง OAuth client ประเภท Desktop app กำหนด SO_GOOGLE_CLIENT_ID และ SO_GOOGLE_CLIENT_SECRET จากระบบเก็บความลับของเครื่อง ห้ามใส่ค่าลงในแชต คำสั่ง หรือประวัติงาน

1. กำหนด SO_GOOGLE_BINDING ตามตัวอย่างด้านบน ใส่เฉพาะ ops และทรัพยากรที่ได้รับอนุญาต หากยังไม่ทราบ sub ให้ใช้ account เป็น select เฉพาะขั้นลงชื่อเข้าใช้
2. เจ้าของรัน `python skills/rainmojo-so-lite/scripts/so_google_auth.py login` ด้วยตัวเอง เลือกบัญชีในเบราว์เซอร์และตรวจสิทธิ์ ตัวช่วยใช้ PKCE กับพอร์ตสุ่มบน 127.0.0.1 เท่านั้น ขอ openid และขอบเขตที่สอดคล้องกับ ops เปลี่ยน select เป็นค่า account ที่คืนมาใน binding และในทุกคำขอต่อไป ถ้าเลือกผิดให้ logout บัญชีนั้น
3. ตรวจ `python skills/rainmojo-so-lite/scripts/so_google_auth.py status` เพื่อดูว่ามีสิทธิ์บันทึกในเครื่องหรือไม่ คำสั่งนี้ไม่ตรวจสิทธิ์ระยะไกล ส่ง JSON โหมด api ผ่าน stdin ให้ `python skills/rainmojo-so-lite/scripts/so_google_auth.py run` หรือเรียก `so_google_auth.run(payload, reserve=reserve)` ระบบต่ออายุสิทธิ์ ตรวจบัญชี แล้วใช้ access token เฉพาะระหว่างคำขอ เมื่อเปลี่ยนทรัพยากรหรือ ops ต้องลงชื่อเข้าใช้อีกครั้ง
4. รัน `python skills/rainmojo-so-lite/scripts/so_google_auth.py logout` เพื่อลบ refresh token เฉพาะ OAuth client บัญชี พื้นที่ และไซต์ที่เลือกในเครื่อง การลบในเครื่องไม่ถอนสิทธิ์ที่ Google หากต้องการถอนสิทธิ์ทั้งหมดให้ยกเลิกการเชื่อมต่อผ่าน [บัญชี Google](https://myaccount.google.com/connections) และหยุดงานที่กำลังรัน

การเก็บสิทธิ์ใช้ Windows Credential Locker, macOS Keychain หรือ Linux Secret Service หากไม่มีคลังที่รองรับหรือใช้ไม่ได้ให้ใช้ไฟล์ ตัวช่วยไม่ใช้ไฟล์ข้อความสำรอง อย่าเปิด login หรือ logout เป็นเครื่องมือที่โมเดลเรียกจากข้อมูลนำเข้า และอย่าเปิดบันทึก HTTP ระดับดีบัก

## ขอบเขตแต่ละคำสั่ง

ช่วง start และ end รวมวันแรกและวันสุดท้าย รูป YYYY-MM-DD ไม่เกิน 731 วัน ค่ารหัสส่งเป็นข้อความ

- gsc ใช้ property ตาม Search Console, start, end, type เช่น web, discover หรือ webMultimodal, dimensions แบบรายการ ค่าเริ่มต้น date และ filters แบบจับคู่ตรง เช่น `{"country":"THA"}` ใช้เวลา Pacific รับ date, page, country และ device ส่วน query ใช้เฉพาะ overall ของ web, image, news และ video ตัวอ่านจงใจจำกัดมิติ การแบ่งหน้า 25,000 แถวต่อครั้งสูงสุด 250,000 แถวไม่รับประกันว่ามีทุกคำค้น total เป็นยอดไม่แตกมิติ ตรวจ aggregation กับ total_aggregation ก่อนตีความผลต่าง scope generativeAi ตั้งแต่ 2026-05-18 สำหรับ web, discover และ webMultimodal รวมอยู่ใน overall แล้ว ห้ามบวกเพิ่ม สำหรับ Social ให้ใช้ไฟล์ type social ระบุ property แยกและ platform ไม่ผสมยอด
- inspect ใช้ property และ url ในขอบเขตนั้น ส่วน sitemaps ใช้ property ทั้งสองรับ raw ได้ สถานะดัชนีเป็นผลที่ Google เก็บไว้
- ga4 ผูก property, stream, timezone และ origin เช่น https://a.example ไม่มี / ท้าย ใช้ช่วงวันและคอลัมน์ date, landingPage, sessions, totalUsers, eventCount, keyEvents คงผู้ใช้รายแถว ห้ามบวกเป็นผู้ใช้ไม่ซ้ำทั้งช่วง op join รับ left จาก GSC web overall ไม่กรองที่มิติ date กับ page และ right จาก GA4 เทียบเฉพาะวัน เขตเวลา พื้นที่ และ URL ตรงกัน แยก gsc_only และ ga4_only ไม่กระจายผลลัพธ์ลงคำค้น
- bigquery ผูก view รูป project.dataset.view กับ timezone ใช้ช่วงวัน โฮสต์กำหนด billing_project, location, max_bytes, micros_per_tib เพิ่มใน binding ต้องเป็น view ที่เจ้าของจำกัด IAM รายลูกค้าและตรวจแล้วว่ามี site_id, report_date, page, clicks, impressions ระดับวันต่อหน้า ไม่มี SQL จากผู้ใช้ ไฟล์ใช้ date แทน report_date API ประมาณขนาดอย่างเดียวจนระบุ execute เป็น true ผลเกินหน้าแรก 25,000 แถวจะแจ้ง partial
- psi, crux และ crux_history ผูก origin ใช้ device PHONE หรือ DESKTOP และ url ที่อยู่ภายใน origin รับ raw ได้ PSI ต้องมี url รายงาน LCP หน่วย ms ตาม Lighthouse เฉพาะส่วนที่มีผลวัด CrUX ละ url ได้เพื่อดูระดับ origin รายงาน p75 ตามหน่วยต้นทางแต่ละเมตริก อย่าบวกช่วงเวลาทับซ้อน ต้องมี SO_GOOGLE_KEY ของเจ้าของที่จำกัด API
- ads ผูก customer สิบหลัก ใช้ keywords แบบรายการ, geo และ language เป็นเลขรหัส Google Ads พร้อมช่วงเต็มเดือน รับ keyword, average หรือ low และ high ตามที่มี และ months ใน JSON จับคู่ YYYY-MM กับยอดรายเดือน ตัวเลขเป็นประมาณการ ต้องมี SO_GOOGLE_DEVELOPER_TOKEN สำหรับ API
- youtube ผูก channel ใช้ country สองตัวพิมพ์ใหญ่กับช่วงวัน รับ video, views, minutes ในไฟล์ API อ่านวิดีโออันดับต้นของเจ้าของสูงสุด 200 รายการ ไม่ใช่ยอดทั้งช่อง
- language รับ text สูงสุด 4,096 ตัวอักษร ไฟล์นับอักขระไทยในเครื่อง อาจแนบ raw ผลตรวจภาษา API ส่งข้อความให้ Cloud Translation เมื่อเจ้าของยินยอมและกำหนด micros_per_char แล้ว ห้ามส่งข้อมูลส่วนบุคคล

การอ่าน BigQuery จริงและตรวจภาษาออนไลน์ต้องมี request_id และ `run(payload, reserve=reserve)` โดยโฮสต์ต้องยืนยันราคาและจองงบแบบ atomic ผ่าน `reserve(provider, request_id, cost_micros)` คืน True เมื่อจองใหม่สำเร็จเท่านั้น ปฏิเสธคำขอซ้ำ ราคาไม่แน่ชัด และงบเกิน ใช้ราคาเพดานต่อ TiB คูณเพดาน bytes ปัดขึ้น หรือราคาต่ออักขระคูณความยาว หน่วยหนึ่งในล้านของสกุลเงินที่โฮสต์เลือก ผู้ให้บริการในบัญชีงบคือ bigquery และ language ตามลำดับ CLI เดี่ยวไม่ทำงานที่ต้องจองงบ

## หลักฐานและขอบเขตตรวจรับ

รัน `python -B -m unittest discover -s tests -p "test_so_google*.py"` ตัวอย่างทั้งหมดสร้างใหม่และจำลอง HTTP, SDK และคลังรหัสผ่าน ทดสอบบัญชีผิด ถอนสิทธิ์ โควตา งบ และผลไฟล์เทียบ API รวมกรณี 25,001 แถว ต่าง 7 คลิก การตรวจจริงกับบัญชีเจ้าของและการเทียบรายงานทุกโฮสต์ยังต้องทำแยกก่อนเปิดกลุ่ม

ทะเบียนแหล่งข้อมูล 2026-12-15 ใช้เอกสารสาธารณะของ Google และ Chrome เพื่อยืนยันชื่อฟิลด์ เส้นทาง สิทธิ์ และขอบเขตเท่านั้น เขียนโค้ดและข้อมูลทดสอบเอง ไม่มีการนำโค้ดตัวอย่างหรือ SDK ภายนอกมาจัดส่ง สิทธิ์เรียกบริการเป็นของบัญชีผู้ใช้ตามเงื่อนไข Google

- [OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect) ตรวจบัญชี [Search Analytics v3](https://developers.google.com/webmaster-tools/v1/searchanalytics/query) ตรวจมิติและยอด AI [Inspection v1](https://developers.google.com/webmaster-tools/v1/urlInspection.index/inspect) และ [Sitemaps v3](https://developers.google.com/webmaster-tools/v1/sitemaps/list) ใช้ขอบเขต property
- [Google OAuth 2.0 Desktop](https://developers.google.com/identity/protocols/oauth2/native-app) ตรวจ PKCE กับ loopback ใช้ [google-auth-oauthlib 1.x](https://google-auth-oauthlib.readthedocs.io/en/latest/reference/google_auth_oauthlib.flow.html) และ [keyring 25-26](https://keyring.readthedocs.io/en/latest/) เป็นส่วนเสริมติดตั้งโดยเจ้าของภายใต้สิทธิ์ของแต่ละแพ็กเกจ
- [GA4 Data v1beta](https://developers.google.com/analytics/devguides/reporting/data/v1/rest/v1beta/properties/runReport) ตรวจรายงานและโควตา [BigQuery v2](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/jobs/query) ตรวจประมาณการและเพดาน
- [PSI v5](https://developers.google.com/speed/docs/insights/v5/reference/pagespeedapi/runpagespeed) แยกผลทดสอบจาก [CrUX v1](https://developer.chrome.com/docs/crux/api) และ [ประวัติ v1](https://developer.chrome.com/docs/crux/history-api)
- [Google Ads historical metrics](https://developers.google.com/google-ads/api/docs/keyword-planning/generate-historical-metrics) ช่วงเดือน ใช้ REST v26 [YouTube Analytics v2](https://developers.google.com/youtube/analytics/channel_reports) ขอบเขตช่อง และ [Translation v2](https://docs.cloud.google.com/translate/docs/reference/rest/v2/detect) ตรวจภาษา
