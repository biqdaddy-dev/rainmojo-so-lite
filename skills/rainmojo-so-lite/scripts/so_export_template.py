"""Localized print layout for a verified measurement table."""

HEADING_TH = "หลักฐานการวัดผล"


def report_html(lang, heading, digest, titles, body, ink, green, pale):
    return f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';base-uri 'none';form-action 'none'">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{heading}</title>
<style>
@page{{size:A4 landscape;margin:14mm}}
body{{font:1rem/1.6 Tahoma,Arial,sans-serif;color:#{ink};margin:4% auto;width:92%;max-width:80rem}}
header{{display:flex;align-items:center;justify-content:space-between;gap:1rem;flex-wrap:wrap}}
code{{color:#{green}}}h1{{font-size:1.7rem}}main{{overflow:auto}}
table{{width:100%;border-collapse:collapse;table-layout:fixed;min-width:48rem}}
th,td{{padding:.72rem;text-align:left;vertical-align:top;overflow-wrap:anywhere;white-space:pre-wrap}}
th{{color:white;background:#{ink}}}tr:nth-child(even){{background:#{pale}}}
th:first-child,th:last-child{{width:23%}}td:nth-child(2){{color:#{green};font-weight:bold}}
@media print{{body{{margin:0;width:100%;font-size:10pt}}main{{overflow:visible}}table{{min-width:0}}
tr{{break-inside:avoid}}thead{{display:table-header-group}}}}
</style></head><body><header><h1>{heading}</h1><code>{"รหัสรายงาน" if lang == "th" else "Report ID"} {digest[:12]}</code></header>
<main><table><thead>{titles}</thead><tbody>
{body}</tbody></table></main></body></html>"""
