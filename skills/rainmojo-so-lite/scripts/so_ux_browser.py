"""Optional browser probe. Only renders the built-in fictional previews, never URLs or user HTML."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401


import argparse
import base64
import json

import so_ux

MEASURE = """async () => {
 await document.fonts.ready;
 const items = [...document.querySelectorAll('header, h1, p, input, label, small, button, output')]
 .filter(el=>el.getClientRects().length).map((el,i)=>{
   const css = getComputedStyle(el), b = el.getBoundingClientRect();
   const text = document.createRange(); text.selectNodeContents(el);
   const t = text.getBoundingClientRect();
   return {selector:el.id ? '#'+el.id : el.localName+'-'+i, box:[b.x,b.y,b.width,b.height],
     font:css.fontFamily, size:css.fontSize, line:css.lineHeight, align:css.textAlign, color:css.color,
     hidden_text:css.overflowY==='hidden' && (t.top < b.top-1 || t.bottom>b.bottom+1),
     horizontal_overflow:el.scrollWidth>el.clientWidth+1 || b.x< -1 || b.right>innerWidth+1};
 });
 return {width:innerWidth, height:innerHeight, time:new Date().toISOString(), font_status:document.fonts.status,
   overflow:document.documentElement.scrollWidth>innerWidth || items.some(it=>it.horizontal_overflow),items};
}"""


def inspect(browser, kind, lang, choice, full=True, capture=False):
    sample = so_ux.run(
        {"op": "prototype", "kind": kind, "lang": lang, "choice": choice}
    )["choices"][0]
    context = browser.new_context(has_touch=True, service_workers="block")
    frames, errors = [], []
    try:
        context.route("**/*", lambda route: route.abort())
        page = context.new_page()
        page.set_default_timeout(4500)
        page.on("pageerror", lambda exc: errors.append("runtime"))
        page.on("request", lambda request: errors.append("external_request"))
        page.set_content(sample["html"])
        for width in so_ux.WIDTHS:
            page.set_viewport_size({"width": width, "height": 850})
            frame = page.evaluate(MEASURE)
            if frame["overflow"] or any(i["hidden_text"] for i in frame["items"]):
                errors.append("bounds-" + str(width))
            if capture:
                frame["png_base64"] = base64.b64encode(
                    page.screenshot(full_page=True)
                ).decode("ascii")
            frames.append(frame)
        if full:
            page.set_viewport_size({"width": 320, "height": 720})
            page.add_style_tag(
                content="html{font-size:200%} #so-preview *{font-family:Tahoma,sans-serif!important}"
            )
            if page.evaluate(MEASURE)["overflow"]:
                errors.append("large_text")
            page.locator("style").last.evaluate("s=>s.remove()")
            page.locator("#view").tap()
            page.locator("#open").focus()
            page.keyboard.press("Enter")
            page.locator("dialog").wait_for()
            page.keyboard.press("Escape")
            if not page.evaluate("document.activeElement.id==='open'"):
                errors.append("focus_return")
            page.locator("#open").tap()
            page.locator("#simulate").tap()
            if page.locator("#open").is_enabled():
                errors.append("stale_choice")
            page.locator("label").last.tap()
            if kind == "product" and page.locator("output").inner_text() != "฿930":
                errors.append("price")
            page.locator("#open").tap()
            page.locator("#confirm").evaluate("b=>{b.click();b.click()}")
            page.locator("#open:enabled").wait_for()
            if (
                page.locator("dialog").is_visible()
                or not page.locator("input").first.is_disabled()
            ):
                errors.append("confirmation")
            page.locator("#open").tap()
            if not page.locator("input").first.is_enabled():
                errors.append("reset")
        return {
            "frames": frames,
            "errors": errors,
            "lang": lang,
            "kind": kind,
            "choice": choice,
            "sha256": sample["sha256"],
            "browser": browser.version,
            "human": "unknown",
            "pending": [
                "visual inspection of Thai marks",
                "actual device",
                "assistive technology",
            ],
        }
    finally:
        context.close()


def main():
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", default="chrome")
    parser.add_argument("--kind", default="service", choices=so_ux.design.COPY)
    parser.add_argument("--lang", default="th", choices=["th", "en"])
    parser.add_argument("--choice", default="clay", choices=["clay", "moon"])
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel)
        try:
            result = inspect(
                browser, args.kind, args.lang, args.choice, capture=args.capture
            )
        finally:
            browser.close()
    print(json.dumps(result))
    return int(bool(result["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
