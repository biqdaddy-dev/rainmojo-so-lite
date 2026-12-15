"""Read local evidence only. Never invoke tools, scripts, package managers or web APIs."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: E402,F401

_API = re.compile(r"\b(?:document|navigator)\s*\??\.\s*modelContext\s*\??\.\s*(?:registerTool|provideContext)\s*\(")


# Only inspect code tokens. A slash starts a regex where an expression can
# begin, and is division after an operand. Never evaluate supplied JavaScript.
_WORD = re.compile(r"[\w$]+")
_PREFIX = {"return", "throw", "yield", "await", "case", "delete", "typeof", "void",
           "new", "in", "of", "instanceof", "else", "do"}
_CONDITIONS = {"if", "while", "for", "switch", "catch", "with"}


def _literal_end(text, start):
    quote = text[start]
    i = start + 1
    in_class = False
    while i < len(text):
        c = text[i]
        i += 1
        if c == "\\":
            i += 1
        elif quote == "/" and c in "\r\n\u2028\u2029":
            break
        elif quote == "/" and c == "[":
            in_class = True
        elif quote == "/" and c == "]":
            in_class = False
        elif c == quote and not in_class:
            break
    return i


def _code(text):
    """Mask literal bodies and comments, retaining token boundaries."""
    chunks = []
    i = start = 0
    prefix = True
    previous = ""
    groups = []
    while i < len(text):
        c = text[i]
        if c.isspace():
            i += 1
            continue
        comment = text.startswith(("//", "/*"), i)
        if comment or c in "'\"\x60" or (prefix and c == "/"):
            chunks.append(text[start:i])
            chunks.append(" " if comment else " 0 ")
            if text.startswith("//", i):
                i += 2
                while i < len(text) and text[i] not in "\r\n\u2028\u2029":
                    i += 1
            elif comment:
                end = text.find("*/", i + 2)
                i = len(text) if end < 0 else end + 2
            else:
                i = _literal_end(text, i)
                previous, prefix = "", False
            start = i
            continue
        word = _WORD.match(text, i)
        if word:
            previous = word.group()
            prefix = previous in _PREFIX
            i = word.end()
            continue
        if c == "(":
            groups.append(previous in _CONDITIONS)
        if c == ")":
            prefix = bool(groups and groups.pop())
        elif text.startswith(("++", "--"), i):
            i += 1
        else:
            prefix = c not in "]."
        previous = c
        i += 1
    chunks.append(text[start:])
    return "".join(chunks)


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
        if "modelContext" in text and _API.search(_code(text)):
            scripts += 1
    return dict(forms=complete, incomplete_forms=incomplete, inline_scripts=scripts)


def summary(data):
    return "WebMCP: %d complete forms, %d incomplete forms, %d scripts with possible tools (not tested)" % (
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
        for name, value in st["webmcp"].items():
            counts[name] += value
        if not st["dom_elements"] or not (st["controls_total"] or st["fields_total"]
                                          or st["clickable_generics"] or st["content_nodes"]):
            counts["skipped"] += 1
            continue
        counts["inspected"] += 1
        counts["unnamed_controls"] += len(st["controls_unnamed"])
        counts["unlabelled_fields"] += len(st["fields_unlabeled"]) + len(st["fields_placeholder_only"])
        counts["clickable_non_buttons"] += len(st["clickable_generics"])
    if not counts["inspected"]:
        if not any(counts[k] for k in ("forms", "incomplete_forms", "inline_scripts")):
            return dict(status="unavailable", reason="No usable page content")
        # A script can be observed even when controls cannot be assessed.
        for key in ("unnamed_controls", "unlabelled_fields", "clickable_non_buttons"):
            counts[key] = None
    return dict(status="partial" if counts["skipped"] else "measured", metrics=counts,
                source=fingerprint(pages), method="static_html", task_completion=None,
                live=False, tools_executed=False)
