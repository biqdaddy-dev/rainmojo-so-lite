"""Self-contained design previews with a scoped stylesheet and an offline state machine."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401


import hashlib
import re
from string import Template


def luminance(color):
    if not re.fullmatch("#[a-fA-F0-9]{6}", color):
        raise ValueError()
    rgb = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return sum(
        w * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
        for v, w in zip(rgb, (0.2126, 0.7152, 0.0722))
    )


def contrast(first, second):
    dark, light = sorted([luminance(first), luminance(second)])
    return (light + 0.05) / (dark + 0.05)


STYLES = {
    "clay": {
        "name": "NARA",
        "paper": "#fff8ee",
        "ink": "#382519",
        "accent": "#9d391f",
        "font": "Georgia",
    },
    "moon": {
        "name": "NARA",
        "paper": "#101e30",
        "ink": "#fff6df",
        "accent": "#bde4d1",
        "font": "Trebuchet MS",
    },
}
COPY = {
    "service": [
        (
            "เวิร์กช็อป",
            "วาดภูเขา\nด้วยสีน้ำ",
            "เรียนผสมสีและวาดภาพกลับบ้าน 1 ชิ้น พร้อมอุปกรณ์ในชั้นเรียน",
            "รอบเรียน",
            "เสาร์ 10.00 น.",
            "อาทิตย์ 14.00 น.",
            "จองรอบเรียน",
        ),
        (
            "Workshop",
            "Mountains\nin watercolor",
            "Mix pigments and take home a landscape. Materials included.",
            "Class",
            "Sat 10 am",
            "Sun 2 pm",
            "Reserve a seat",
        ),
    ],
    "product": [
        (
            "ภาพพิมพ์",
            "แสงเหนือ\nแนวเขา",
            "ภาพพิมพ์บนกระดาษผิวด้าน ไม่รวมกรอบ",
            "ขนาด",
            "A4",
            "A3",
            "เพิ่มลงตะกร้า",
        ),
        (
            "Art print",
            "Beyond\nthe ridge",
            "Archival print on textured paper. Frame excluded.",
            "Size",
            "A4",
            "A3",
            "Add to cart",
        ),
    ],
    "contact": [
        (
            "ติดต่อสตูดิโอ",
            "ชวนเราวาด\nภาพให้คุณ",
            "เลือกประเภทงานเพื่อขอใบเสนอราคา ส่งคำขอฟรี",
            "ประเภทงาน",
            "ภาพประกอบ",
            "ภาพปก",
            "ขอใบเสนอราคา",
        ),
        (
            "Studio inquiry",
            "A piece\nfor you",
            "Choose a format for a free commission estimate.",
            "Format",
            "Illustration",
            "Cover",
            "Request a quote",
        ),
    ],
    "campaign": [
        (
            "นิทรรศการ",
            "ตามแสง\nไปบนเขา",
            "เข้าชมชุดภาพสีน้ำในสตูดิโอฟรี ระยะเวลา 1 ชั่วโมง",
            "เวลาเข้าชม",
            "10.00 น.",
            "13.00 น.",
            "ลงทะเบียน",
        ),
        (
            "Exhibition",
            "Follow\nthe light",
            "Join a free one-hour studio tour of our watercolor collection.",
            "Start time",
            "10 am",
            "1 pm",
            "Register",
        ),
    ],
    "signup": [
        (
            "ห้องเรียนออนไลน์",
            "สีน้ำ\nวันละนิด",
            "ทดลองเรียน 7 วันฟรี จบแล้วไม่ต่ออายุอัตโนมัติ",
            "ระดับ",
            "เริ่มต้น",
            "มีพื้นฐาน",
            "สมัครเรียน",
        ),
        (
            "Online studio",
            "Daily\nwatercolor",
            "Explore a free week of short lessons. No automatic renewal.",
            "Level",
            "Beginner",
            "Practiced",
            "Join the course",
        ),
    ],
    "hotel": [
        (
            "บ้านพัก",
            "พักใจ\nบนดอย",
            "ห้องพักสำหรับ 2 คน รวมอาหารเช้า 1 คืน",
            "คืนที่เข้าพัก",
            "10 ม.ค.",
            "11 ม.ค.",
            "จองห้อง",
        ),
        (
            "Retreat",
            "Rest on\nthe ridge",
            "One night with breakfast for two.",
            "Stay",
            "10 Jan",
            "11 Jan",
            "Book a room",
        ),
    ],
    "clinic": [
        (
            "นัดหมาย",
            "เลือกเวลา\nที่สะดวก",
            "เลือกช่วงเวลาปรึกษา 30 นาที ไม่มีค่าจอง",
            "เวลานัด",
            "10.00 น.",
            "13.00 น.",
            "ขอนัดหมาย",
        ),
        (
            "Appointment",
            "Find\na time",
            "Choose a 30 minute consultation. No reservation fee.",
            "Time",
            "10 am",
            "1 pm",
            "Request a visit",
        ),
    ],
}


def tokens(guide):
    colors = {key: guide[key] for key in ("paper", "ink", "accent")}
    if min(contrast(colors["paper"], colors[k]) for k in ("ink", "accent")) < 4.5:
        raise ValueError()
    if not re.fullmatch("[ A-Za-z0-9-]{1,36}", guide["font"]):
        raise ValueError()
    if not re.fullmatch(r"[a-zA-Zก-๙ .-]{1,48}", guide["name"]):
        raise ValueError()
    return dict(
        colors, name=guide["name"], font=guide["font"], gap="1rem", target="3rem"
    )


def prototype(data):
    if data.get("baseline_pass") is True and data.get("alternative") is not True:
        return {"status": "KEEP", "choices": []}
    lang = data.get("lang", "th")
    kind = data.get("kind", "service")
    if lang not in ("th", "en") or kind not in COPY:
        raise ValueError()
    options = STYLES
    if data.get("brand_conflict"):
        return {"status": "blocked", "reason": "Resolve conflicting instructions"}
    if "guide" in data:
        guide = data["guide"]
        if (
            guide.get("source") not in ("brand.md", "brand-guidelines.md", "owner")
            or guide.get("confirmed") is not True
        ):
            return {"status": "blocked", "reason": "Confirm guide with owner"}
        options = {"guided": guide}
    elif "choice" in data:
        options = {data["choice"]: STYLES[data["choice"]]}
    samples = []
    for key, guide in options.items():
        style = tokens(guide)
        doc = render(kind, lang, key, style)
        samples.append(
            {
                "id": key,
                "tokens": style,
                "html": doc,
                "sha256": hashlib.sha256(doc.encode()).hexdigest(),
                "source": guide.get("source", "fictional"),
                "states": ["empty", "loading", "error", "success", "disabled"],
            }
        )
    return {
        "status": "choose_brand" if len(samples) == 2 else "preview",
        "choices": samples,
        "scope": "#so-preview",
        "mock": True,
        "handoff": "Local example only. Review copy, rights and accessibility.",
        "change": "Add isolated preview component. No host theme changes.",
        "rollback": "Discard preview. For integration, restore only approved component IDs from the verified snapshot.",
    }


def render(kind, lang, key, style):
    en = lang == "en"
    product = kind == "product"

    def t(th, english):
        return english if en else th

    label, title, intro, field, first, second, action = COPY[kind][int(en)]
    a, b = {"product": (580, 880), "hotel": (2850, 3150), "service": (1250, 1250)}.get(
        kind, (0, 0)
    )
    moon = key == "moon"
    palette = (
        ("#193a50", "#f1e0ae", "#6ca7a9", "#336677", "#214a64", "#112938")
        if moon
        else ("#ffdfba", "#fff0cc", "#d37147", "#ba5335", "#883c2c", "#472530")
    )
    return PAGE.substitute(
        **style,
        lang=lang,
        mode=key,
        label=label,
        title=title.replace("\n", "<br>"),
        flat=title.replace("\n", " "),
        intro=intro,
        field=field,
        first=first,
        second=second,
        a=a,
        b=b,
        action=action,
        shipping=50 if product else 0,
        demo=t("ตัวอย่าง • ไม่มีการส่งข้อมูล", "Preview • Offline only"),
        terms=t("คืนเงินได้ภายใน 7 วันหลังรับสินค้า", "Refunds within 7 days of delivery")
        if product
        else t(
            "ยกเลิกฟรีก่อนเริ่ม 24 ชั่วโมง", "Free cancellation up to 24 hours before start"
        )
        if a
        else t("ยกเลิกคำขอได้ฟรี", "Cancel your request at no cost"),
        fees=t("รวมค่าส่ง 50 บาทแล้ว", "Includes ฿50 shipping")
        if product
        else t("ไม่มีค่าใช้จ่ายเพิ่ม", "No extra charges"),
        stock=t("มีสินค้า", "In stock") if product else t("เลือกได้", "Available"),
        view=t("ดูภาพอีกมุม", "Switch view"),
        total=t("รวม", "Total"),
        confirm=t("ยืนยันแบบจำลอง", "Confirm simulation"),
        cancel=t("กลับไปแก้ไข", "Go back"),
        success=t(
            "เสร็จแล้วในตัวอย่าง ไม่มีการส่งข้อมูลหรือชำระเงินจริง",
            "Simulation complete. Nothing was sent or charged.",
        ),
        fail=t("ตัวเลือกนี้ไม่ว่างแล้ว โปรดเลือกใหม่", "Unavailable now. Please choose again."),
        wait=t("กำลังตรวจสอบ", "Checking availability"),
        review=t("ทบทวนรายการ", "Review details"),
        simulate=t("จำลองตัวเลือกหมด", "Simulate unavailability"),
        restart=t("ลองอีกครั้ง", "Start again"),
        sky=palette[0],
        sun=palette[1],
        far=palette[2],
        mid=palette[3],
        near=palette[4],
        land=palette[5],
    )


PAGE = Template("""<!doctype html>
<html lang="$lang"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; base-uri 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$flat</title><style>
#so-preview{--paper:$paper;--ink:$ink;--accent:$accent;--gap:$gap;--target:$target;
margin:0;min-height:100vh;color:var(--ink);background:var(--paper);overflow-wrap:anywhere;
font:1rem/1.7 'Segoe UI',Tahoma,sans-serif}
#so-preview *{box-sizing:border-box}
#so-preview .wrap{max-width:78rem;margin:auto;padding:0 clamp(1rem,5vw,5rem) 3rem}
#so-preview header,#so-preview .summary{display:flex;align-items:center;flex-wrap:wrap;gap:.6rem;
justify-content:space-between;border-bottom:1px solid color-mix(in srgb,var(--ink) 24%,transparent);padding:1.1rem 0}
#so-preview header strong{display:flex;gap:.7rem;align-items:center;font:700 1.4rem/1.6 "$font",serif;letter-spacing:.12em}
#so-preview header svg{width:2rem;flex:none}
#so-preview main{display:grid;grid-template-columns:minmax(0,1.13fr) minmax(0,1fr);gap:clamp(2rem,6vw,7rem);
align-items:center;padding-top:clamp(1.4rem,5vw,4rem)}
#so-preview figure{margin:0;position:relative}
#so-preview figure svg{display:block;width:100%;aspect-ratio:4/5;border-radius:50% 50% .2rem .2rem}
#so-preview.moon figure svg{border-radius:1rem}
#so-preview figure button{position:absolute;bottom:1rem;right:1rem;background:var(--paper);max-width:calc(100% - 2rem)}
#so-preview .flip{transform:scaleX(-1)}
#so-preview h1{font:600 clamp(2.5rem,5.5vw,5rem)/1.12 "$font",Georgia,serif;letter-spacing:-.045em;margin:.5rem 0}
#so-preview:lang(th) h1{font:700 clamp(2.3rem,5vw,4.8rem)/1.27 "$font",Tahoma,sans-serif;letter-spacing:0}
#so-preview p{margin:.6rem 0}
#so-preview .eyebrow{font-weight:bold;color:var(--accent);letter-spacing:.06em}
#so-preview fieldset{border:0;margin:1.25rem 0 .5rem;padding:0;min-width:0}
#so-preview legend{padding:0;font-weight:bold}
#so-preview .options{display:flex;gap:.7rem;flex-wrap:wrap;margin-top:.4rem}
#so-preview button,#so-preview label{display:flex;align-items:center;justify-content:center;gap:.5rem;
border:1px solid currentColor;border-radius:.55rem;background:transparent;color:inherit;
min-height:var(--target);font:inherit;cursor:pointer;padding:.5rem .9rem;white-space:normal}
#so-preview label{flex:1 1 9rem}
#so-preview input{accent-color:var(--accent);flex:none}
#so-preview label:has(:checked){box-shadow:inset 0 0 0 1px var(--accent);color:var(--accent)}
#so-preview button:hover,#so-preview label:hover{outline:1px solid currentColor}
#so-preview button:focus-visible,#so-preview label:focus-within{outline:3px solid var(--accent);outline-offset:4px}
#so-preview button.primary{width:100%;font-weight:bold;background:var(--accent);color:var(--paper);margin-top:var(--gap);border:0}
#so-preview button:disabled{opacity:.65;cursor:wait}
#so-preview .summary{border:0;padding:.5rem 0 0;font-size:1.5rem;font-weight:bold}
#so-preview small{display:block;font-size:.92rem}
#so-preview dialog{background:var(--paper);color:inherit;padding:1.5rem;border:0;border-radius:1rem;width:min(90%,27rem)}
#so-preview dialog::backdrop{background:#101316aa}
#so-preview dialog button{width:100%;margin-top:.75rem}
#so-preview #simulate{border:0;text-decoration:underline}
#so-preview [hidden]{display:none}
@media(min-width:51rem){#so-preview.moon figure{order:2}}
@media(max-width:50.99rem){
#so-preview main{grid-template-columns:minmax(0,1fr);gap:1.25rem}
#so-preview figure svg{aspect-ratio:2.2;border-radius:.75rem}
#so-preview header{padding:.8rem 0}
#so-preview figure button{bottom:.45rem;right:.45rem}}
</style></head><body id="so-preview" class="$mode">
<div class="wrap"><header><strong><svg viewBox="0 0 40 40" aria-hidden="true">
<circle cx="20" cy="20" r="19" fill="var(--accent)"/><path d="M6 26L15 15L21 23L26 17L34 26" stroke="var(--paper)" stroke-width="2" fill="none"/>
</svg>$name</strong><small>$demo</small></header>
<main><figure><svg viewBox="0 0 480 600" preserveAspectRatio="xMidYMid slice" aria-hidden="true" id="scene">
<defs><filter id="so-grain"><feTurbulence baseFrequency=".53" numOctaves="3" stitchTiles="stitch"/></filter></defs>
<path fill="$sky" d="M0 0H480V600H0Z"/><circle fill="$sun" cx="291" cy="226" r="103"/>
<path fill="$far" d="M0 320Q75 262 109 270T191 246L246 266L356 214Q401 248 480 200V600H0Z"/>
<path fill="$mid" d="M0 210L92 249L123 247Q193 286 216 322T345 362L480 263V600H0Z"/>
<path fill="$near" d="M0 411Q79 375 166 373T291 340L372 310Q420 270 480 285V600H0Z"/>
<path fill="$land" d="M0 332Q120 359 192 417T480 501V600H0Z"/>
<path fill="$sun" opacity=".75" d="M253 359Q260 373 209 385T229 414Q294 446 160 468T163 600H80Q9 484 135 463T217 422Q150 391 202 382T253 359"/>
<path fill="none" stroke="$land" stroke-width="3" stroke-linecap="round" d="M111 175q13 -1 21 8 3 -9 15 -12M150 151q8 0 14 5 4 -8 12 -8M95 142q6 -2 12 3 2 -5 7 -8"/>
<path filter="url(#so-grain)" opacity=".18" d="M0 0H480V600H0Z"/></svg>
<button id="view">$view</button></figure>
<section><span class="eyebrow">$label</span><h1>$title</h1><p>$intro</p>
<fieldset><legend>$field</legend><div class="options">
<label><input checked type="radio" name="so-choice" value="$a"><span>$first</span></label>
<label><input type="radio" name="so-choice" value="$b"><span>$second</span></label>
</div></fieldset>
<div aria-live="polite"><div class="summary"><span>$total</span><output id="total"></output></div>
<small id="terms">$fees · $terms</small><p id="notice">$stock</p></div>
<button class="primary" id="open">$action</button></section></main></div>
<dialog aria-labelledby="review"><h2 id="review">$review</h2><p id="line"></p><small>$fees · $terms</small>
<button class="primary" id="confirm">$confirm</button><button id="cancel">$cancel</button>
<button id="simulate">$simulate</button></dialog>
<script>
(()=>{
const root=document.getElementById('so-preview'), get=id=>root.querySelector('#'+id);
const modal=root.querySelector('dialog'), open=get('open'), notice=get('notice');
const choices=[...root.querySelectorAll('input')], selected=()=>choices.find(el=>el.checked);
const price=()=> '฿'+(Number(selected().value)+$shipping).toLocaleString('en-US');
let finished=false, busy=false;
function update(){
 get('total').textContent=price();
 notice.textContent='$stock';
 open.disabled=selected().disabled;
}
choices.forEach(el=>el.onchange=update);
get('view').onclick=()=>get('scene').classList.toggle('flip');
open.onclick=()=>{
 if(finished){
  finished=false;choices.forEach(el=>el.disabled=false);open.textContent='$action';update();return;
 }
 if(!busy&&!selected().disabled){
  get('line').textContent=selected().nextElementSibling.textContent+' · '+price();
  modal.showModal();
 }
};
get('cancel').onclick=()=>modal.close();
get('simulate').onclick=()=>{
 modal.close();selected().disabled=true;open.disabled=true;notice.textContent='$fail';
 const next=choices.find(el=>!el.disabled);
 if(next)next.focus();
 else{finished=true;open.disabled=false;open.textContent='$restart';open.focus()}
};
get('confirm').onclick=()=>{
 if(busy||!modal.open||selected().disabled)return;
 busy=true;modal.close();open.disabled=true;choices.forEach(el=>el.disabled=true);
 notice.textContent='$wait';
 setTimeout(()=>{
  busy=false;finished=true;notice.textContent='$success';open.disabled=false;
  open.textContent='$restart';open.focus();
 },350);
};
update();
})();
</script></body></html>""")
