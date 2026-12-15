"""Read local evidence only. Never invoke tools, scripts, package managers or web APIs."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: E402,F401

_JS = re.compile(r"""//[^\r\n]*|/\*.*?(?:\*/|\Z)|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`""", re.S)
_API = re.compile(r"\b(?:document|navigator)\s*\??\.\s*modelContext\s*\??\.\s*(?:registerTool|provideContext)\s*\(")


def signals(soup):
    """Hints only, not a JS parser. Do not echo tool names or page content."""
    complete = incomplete = scripts = 0
    for form in soup.find_all("form"):
        if form.find_parent(["template", "noscript"]):
            continue
        keys = ("toolname", "tooldescription")
        if any(form.has_attr(key) for key in keys):
            if all(str(form.get(key) or "").strip() for key in keys):
                complete += 1
            else:
                incomplete += 1
    for tag in soup.find_all("script"):
        if tag.has_attr("src") or tag.find_parent(["template", "noscript"]):
            continue
        if (tag.get("type") or "").lower().split(";")[0].strip() not in (
                "", "module", "application/javascript", "text/javascript", "application/ecmascript", "text/ecmascript"):
            continue
        text = str(tag.string or "")
        if "modelContext" in text and _API.search(_JS.sub(" ", text)):
            scripts += 1
    return dict(forms=complete, incomplete_forms=incomplete, inline_scripts=scripts)


def summary(data):
    return "WebMCP forms=%d incomplete=%d inline hints=%d (not executed)" % (
        data["forms"], data["incomplete_forms"], data["inline_scripts"])


def measure(p, inspect):
    """Summarize supplied same-origin HTML without re-fetching or collecting fields."""
    from so_site_common import require, root, urlkey
    from so_contract import fingerprint
    allowed = {"op", "workspace_id", "site_id", "site", "pages", "mode", "timezone", "lang"}
    require(set(p) <= allowed and p.get("mode", "file") == "file", "Local HTML only")
    require(all(isinstance(p.get(k), str) and p[k].strip() for k in ("workspace_id", "site_id", "site")),
            "Missing project binding")
    origin = root(p["site"])
    pages = p.get("pages")
    require(isinstance(pages, dict) and 0 < len(pages) <= 50, "Supply 1 to 50 HTML snapshots")
    seen = set()
    size = 0
    counts = dict(inspected=0, skipped=0, unnamed_controls=0, unlabelled_fields=0,
                  clickable_non_buttons=0, forms=0, incomplete_forms=0, inline_scripts=0)
    for url, html in pages.items():
        key = urlkey(url)
        require(root(key) == origin and key not in seen, "Different site or duplicate page")
        seen.add(key)
        require(isinstance(html, str) and html.strip(), "Expected HTML text")
        size += len(html.encode("utf8"))
        require(size <= 8000000, "Use a smaller snapshot batch")
        st = inspect(html, key)
        if not st["dom_elements"] or not (st["controls_total"] or st["fields_total"]
                                          or st["clickable_generics"] or st["content_nodes"]):
            counts["skipped"] += 1
            continue
        counts["inspected"] += 1
        counts["unnamed_controls"] += len(st["controls_unnamed"])
        counts["unlabelled_fields"] += len(st["fields_unlabeled"]) + len(st["fields_placeholder_only"])
        counts["clickable_non_buttons"] += len(st["clickable_generics"])
        for name, value in st["webmcp"].items():
            counts[name] += value
    if not counts["inspected"]:
        return dict(status="unavailable", reason="No usable page content")
    return dict(status="partial" if counts["skipped"] else "measured", metrics=counts,
                source=fingerprint(pages), method="static_html", task_completion=None,
                live=False, tools_executed=False)
