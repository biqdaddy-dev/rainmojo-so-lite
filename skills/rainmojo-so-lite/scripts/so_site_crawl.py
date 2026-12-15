"""Inventory and run-to-run evidence. Online I/O is an optional injected reader."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401


import base64
import json
import time
import zlib
from collections import Counter, deque
from copy import deepcopy

from so_site_common import digest, instant, require, root, table, urlkey, utc

VERSION = "site.1"


def extract(html, url):
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")

    def resolve(value):
        try:
            return urlkey(value, url)
        except ValueError:
            return None

    base = soup.find("base", href=True)
    if base:
        url = resolve(base["href"]) or url
    links = sorted(
        {v for a in soup.find_all("a", href=True) if (v := resolve(a["href"]))}
    )
    canonical = []
    langs = []
    for tag in soup.find_all("link", href=True):
        rel = tag.get("rel", [])
        if "canonical" in rel:
            canonical.append(resolve(tag["href"]))
        if "alternate" in rel and tag.get("hreflang"):
            langs.append([tag["hreflang"], resolve(tag["href"])])
    meta = {}
    for m in soup.find_all("meta"):
        key = (m.get("name") or m.get("property") or "").lower()
        if key == "description" or "bot" in key or key.startswith("og:"):
            meta.setdefault(key, []).append(m.get("content"))
    schema = []
    for s in soup.find_all("script", type="application/ld+json"):
        try:
            schema.append(json.loads(s.string or ""))
        except ValueError:
            schema.append({"error": "invalid JSON-LD"})
    headings = {
        tag: [n.get_text(" ", strip=True) for n in soup.find_all(tag)]
        for tag in ("h1", "h2", "h3")
    }
    images = [
        [resolve(i["src"]) if i.get("src") else None, i.get("alt")]
        for i in soup.find_all("img")
    ]
    title = soup.title.get_text(" ", strip=True) if soup.title else None
    scripts = any("ld+json" not in str(s.get("type")) for s in soup.find_all("script"))
    for tag in soup.select("head,style,script,title,template,[data-so-volatile]"):
        tag.decompose()
    text = " ".join((soup.main or soup).stripped_strings)
    return {
        **headings,
        "title": title,
        "meta": meta,
        "robots": meta.get("robots", []),
        "schema": schema,
        "images": images,
        "links": links,
        "canonical": canonical,
        "hreflang": langs,
        "text_digest": digest(text),
    }, scripts and (not headings["h1"] or len(text) < 80)


def diff(a, b):
    return {
        k: [a.get(k), b.get(k)] for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)
    }


def read_maps(p, reader, prior=None):
    from sitemap_parser import _read_file

    maps = p.get("sitemaps", {})
    prior = prior or {}
    queue = deque(dict.fromkeys(prior.get("pending", p.get("sitemap_seeds", maps))))
    visited = list(prior.get("visited", []))
    known = set(queue).union(visited)
    errors = list(prior.get("errors", []))
    sources = []
    budget = int(p.get("max_maps", 50))
    require(budget > 0, "max_maps")
    limit = len(visited) + budget
    while queue and len(visited) < limit:
        ref = queue.popleft()
        visited.append(ref)
        try:
            require(root(ref) == root(p["site"]), "outside")
            data = reader.sitemap(ref) if reader else maps[ref]
            raw = (
                data.encode()
                if isinstance(data, str)
                else data
                if isinstance(data, bytes)
                else base64.b64decode(data["gzip"], validate=True)
            )
            children, items, missing = _read_file(raw)
            if missing:
                errors.append({"url": ref, "missing": missing})
            for child in children:
                if child not in known:
                    queue.append(child)
                    known.add(child)
            for item in items:
                sources.append((urlkey(item["url"]), "sitemap:" + ref))
        except (ValueError, KeyError, OSError, EOFError, zlib.error) as e:
            errors.append({"url": ref, "reason": type(e).__name__})
    return sources, {
        "visited": visited,
        "errors": errors,
        "pending": list(queue),
        "found": prior.get("found", 0) + len(sources),
    }


def crawl(p, reader=None):
    origin = root(p["site"])
    require(p["workspace_id"], "workspace required")
    require(p.get("op") != "crawl_live" or reader is not None, "live reader missing")
    scope = digest(
        [
            VERSION,
            {
                k: v
                for k, v in p.items()
                if k not in {"batch", "checkpoint", "seconds", "max_pages", "max_bytes", "max_maps"}
            },
        ]
    )
    previous = p.get("checkpoint")
    sf = {urlkey(x["Address"]): x for x in table(p.get("sf", []))}
    files = {urlkey(u): x for u, x in p.get("pages", {}).items()}
    # Existing fetch_page exports can supply partial evidence but do not list
    # actual link destinations. Never infer those from the aggregate counts.
    legacy = {urlkey(x["url"]): x for x in p.get("fetch_rows", [])}
    blocked = set(map(urlkey, p.get("blocked", [])))
    if previous:
        state = deepcopy(previous["state"])
        require(
            previous["digest"] == digest(state) and state["scope"] == scope,
            "invalid checkpoint",
        )
        queue = deque(state.pop("queue"))
    else:
        state = {
            "scope": scope,
            "pages": {},
            "renders": 0,
            "bytes": 0,
            "checked": 0,
            "errors": [],
        }
        queue = deque()
    rows = state["pages"]

    def add(value, source, depth=0):
        try:
            url = urlkey(value)
        except ValueError:
            state["errors"].append({"source": source, "reason": "invalid URL"})
            return
        if url not in rows:
            outside = root(url) != origin
            rows[url] = {
                "url": value,
                "state": "outside" if outside else "pending",
                "sources": [],
                "depth": depth,
            }
            if not outside:
                queue.append(url)
        row = rows[url]
        row["depth"] = min(row["depth"], depth)
        if source not in row["sources"]:
            row["sources"].append(source)

    if not previous:
        for url in p.get("seeds", []):
            add(url, "seed")
        for url in p.get("urls", []):
            add(url, "list")
        for url in sf:
            add(url, "sf")
        for url in legacy:
            add(url, "fetch_page")
    if not previous or state["maps"]["pending"]:
        sources, state["maps"] = read_maps(p, reader, state.get("maps"))
        for url, source in sources:
            add(url, source)
        require(rows or state["maps"]["errors"] or state["maps"]["pending"], "no seeds")
    batch = int(p.get("batch", 10000))
    deadline = time.monotonic() + float(p.get("seconds", 300))
    while (
        queue
        and not state["maps"]["pending"]
        and batch > 0
        and state["checked"] < int(p.get("max_pages", 10000))
        and time.monotonic() < deadline
    ):
        url = queue[0]
        row = rows[url]
        depth = row["depth"]
        if depth > int(p.get("depth", 20)):
            page = {"state": "skipped"}
        elif url in blocked:
            page = {"state": "blocked"}
        else:
            require(root(url) == origin, "unexpected origin")
            page = reader.page(url) if reader else files.get(url)
        if not reader and not page and url in legacy:
            exported = legacy[url]
            row["exported"] = {
                k: exported[k]
                for k in (
                    "status_code",
                    "title",
                    "h1",
                    "meta_description",
                    "hreflang",
                    "canonical",
                    "images",
                    "links",
                )
                if k in exported
            }
            page = {"state": "partial"}
        if isinstance(page, str):
            page = {"html": page}
        page = page or {"state": "unknown"}
        html = page.get("html", "")
        size = len(html.encode()) + len(page.get("rendered", "").encode())
        if state["bytes"] + size > int(p.get("max_bytes", 128 * 1024**2)):
            break
        state["bytes"] += size
        state["checked"] += 1
        batch -= 1
        queue.popleft()
        row["state"] = page.get("state", "measured")
        if row["state"] == "pending":
            row["state"] = "unknown"
        if row["state"] != "measured":
            continue
        status = int(page.get("status", page.get("status_code", 200)))
        row.update(
            status=status,
            template=page.get("template"),
            captured_at=page.get("captured_at", p.get("captured_at")),
        )
        if status in (301, 302, 303, 307, 308):
            try:
                target = urlkey(page["location"], url)
                row["location"] = target
                add(target, "redirect:" + url, depth)
            except (KeyError, ValueError):
                row["state"] = "unknown"
            continue
        if status < 200 or 300 <= status < 400:
            row["state"] = "unknown"
            continue
        if status >= 400:
            if status in (401, 403, 429) or status >= 500:
                row["state"] = "unknown"
            continue
        if not html.strip():
            row["state"] = "unknown"
            continue
        fields, signal = extract(html, url)
        row["mode"] = "static"
        row["render"] = "not_requested"
        links = set(fields["links"])
        for extra in page.get("links", []):
            links.add(urlkey(extra, url))
        fields["links"] = sorted(links)
        if (
            signal
            or "rendered" in page
            or url in p.get("render_urls", [])
            or row["template"] in p.get("render_templates", [])
        ):
            row["render"] = "unavailable"
            if state["renders"] < int(p.get("max_render", 50)):
                state["renders"] += 1
                rendered = page.get("rendered")
                if rendered is None and reader:
                    rendered = reader.render(url, html)
                if rendered and rendered.strip():
                    actual, _ = extract(rendered, url)
                    row.update(
                        mode="rendered", render="measured", delta=diff(fields, actual)
                    )
                    fields = actual
                    links.update(fields["links"])
        fields.update(
            x_robots=page.get("x_robots", ""), status=status, template=row["template"]
        )
        fields["noindex"] = any(
            token in ("noindex", "none")
            for value in [*fields["robots"], fields["x_robots"]]
            if value
            for token in str(value).lower().replace(",", " ").split()
        )
        row.update(fields=fields, content_digest=digest(fields))
        for link in sorted(links):
            add(link, "link:" + url, depth + 1)
        for _, link in fields["hreflang"]:
            add(link, "alternate:" + url, depth + 1)
        if url in sf:
            expected = (
                {"status": int(sf[url]["Status Code"])}
                if sf[url].get("Status Code")
                else {}
            )
            for column, key in [
                ("Title 1", "title"),
                ("Canonical Link Element 1", "canonical"),
                ("H1-1", "h1"),
            ]:
                if column in sf[url]:
                    val = sf[url][column]
                    expected[key] = val if key == "title" else ([val] if val else [])
            row["sf_diff"] = diff(expected, {k: fields[k] for k in expected})
    maps = state["maps"]
    complete = not (
        queue
        or maps["pending"]
        or maps["errors"]
        or state["errors"]
        or any(
            row["state"] not in ("measured", "outside")
            or row.get("render") == "unavailable"
            for row in rows.values()
        )
    )
    result = {
        "version": VERSION,
        "workspace_id": p["workspace_id"],
        "site": origin,
        **({"site_id": p["site_id"]} if "site_id" in p else {}),
        "run_id": p.get("run_id", scope),
        "status": "measured" if complete else "partial",
        "pending": len(queue),
        "maps": maps,
        "errors": state["errors"],
        "checked": state["checked"],
        "bytes": state["bytes"],
        "renders": state["renders"],
    }
    if queue or maps["pending"]:
        saved = deepcopy(dict(state, queue=list(queue)))
        result["checkpoint"] = {"state": saved, "digest": digest(saved)}
    for url, row in rows.items():
        fields = row.get("fields", {})
        row["sitemap_only"] = all(s.startswith("sitemap:") for s in row["sources"])
        inbound = any(
            s.startswith("link:") and s != "link:" + url for s in row["sources"]
        )
        row["no_inbound_observed"] = not inbound
        row["orphan"] = (
            not inbound
            if complete and fields and "seed" not in row["sources"]
            else None
        )
        chain = []
        at = url
        while at in rows and "location" in rows[at] and len(chain) < 50:
            chain.append(at)
            at = rows[at]["location"]
            if at in chain:
                break
        if chain:
            row["redirect_loop"] = at in chain
            row["redirect_chain"] = chain + [at]
        row["broken_links"] = [
            v
            for v in fields.get("links", [])
            if rows[v]["state"] == "measured" and rows[v]["status"] >= 400
        ]
        returns = {}
        labels = fields.get("hreflang", [])
        own = {lang.lower() for lang, link in labels if link == url}
        for lang, v in labels:
            if not v:
                continue
            other = rows.get(v, {}).get("fields")
            if not other:
                returns[v] = "unknown"
                continue
            alternate = other["hreflang"]
            back = {code.lower() for code, link in alternate if link == url}
            target = {code.lower() for code, link in alternate if link == v}
            if not back:
                returns[v] = "missing"
            elif (own and not own.intersection(back)) or (target and lang.lower() not in target):
                returns[v] = "mismatch"
            else:
                returns.setdefault(v, "found" if own and target else "unknown")
        row["hreflang_return"] = returns
    result["states"] = dict(Counter(row["state"] for row in rows.values()))
    return dict(result, pages=rows)


def compare(p):
    before, after = p.get("before"), p["after"]
    # Check the caller's binding even when both snapshots agree with each other.
    for snapshot in ([after] if before is None else [before, after]):
        require(
            isinstance(snapshot, dict)
            and bool(snapshot.get("workspace_id"))
            and bool(snapshot.get("site"))
            and snapshot["workspace_id"] == p.get("workspace_id", snapshot["workspace_id"])
            and snapshot["site"] == root(p.get("site", snapshot["site"]))
            and snapshot.get("site_id") == p.get("site_id", after.get("site_id")),
            "snapshot outside request",
        )
    if before is None:
        return {"status": "baseline_required", "baseline": after}
    for k in ("workspace_id", "site", "version"):
        require(before[k] == after[k], "incompatible snapshots")
    a, b = before["pages"], after["pages"]
    expected = p.get("expected", {})
    require(not expected or p.get("plan_id"), "missing plan")
    related = {}
    for target in expected:
        base = a.get(target, {})
        template = base.get("template")
        related[target] = {
            "inbound": [
                u
                for u, row in a.items()
                if target in row.get("fields", {}).get("links", [])
            ],
            "outbound": base.get("fields", {}).get("links", []),
            "template": sorted(
                u
                for u, row in a.items()
                if template and template == row.get("template") and u != target
            )[:3],
        }
    events = []
    counts = Counter({"expected": 0, "unexpected": 0, "unchanged": 0, "unknown": 0})
    for url in sorted(set(a) | set(b) | set(expected)):
        old, new = a.get(url, {}), b.get(url, {})
        changes = {}
        planned = expected.get(url, {})
        if url not in expected and (old or new).get("state") == "outside":
            continue
        if (
            old.get("state") != "measured"
            or new.get("state") != "measured"
            or old.get("mode") != new.get("mode")
            and old.get("status") == new.get("status")
            or any(x.get("render") == "unavailable" for x in (old, new))
        ):
            verdict = "unknown"
        else:

            def observed(row, url=url, planned=planned):
                fields = dict(
                    row.get("fields", {}),
                    status=row["status"],
                    location=row.get("location"),
                )
                for key in p.get("volatile", {}).get(url, []):
                    if key in ("text_digest", "images", "meta") and key not in planned:
                        fields.pop(key, None)
                return fields

            latest = observed(new)
            changes = diff(observed(old), latest)
            if planned and p.get("cache_ready") is False:
                verdict = "unknown"
            elif set(changes) - set(planned) or any(
                k not in latest or latest[k] != v for k, v in planned.items()
            ):
                verdict = "unexpected"
            else:
                verdict = "expected" if changes else "unchanged"
        counts[verdict] += 1
        events.append(
            {
                "url": url,
                "verdict": verdict,
                "changes": changes,
                "planned": planned,
                "before_digest": old.get("content_digest"),
                "after_digest": new.get("content_digest"),
                "origin": p.get("origin", {}).get(url),
                "recovery_ref": p.get("recovery", {}).get(url),
            }
        )
    return {
        "status": "partial" if counts["unknown"] else "measured",
        "events": events,
        "counts": dict(counts),
        "related": related,
        "plan_id": p.get("plan_id"),
        "runs": [before["run_id"], after["run_id"]],
    }


def monitor(p):
    if p.get("enabled") is not True:
        return {"status": "disabled", "alerts": []}
    site = root(p["site"])
    require(
        site == p["after"]["site"] and p["workspace_id"] == p["after"]["workspace_id"],
        "monitor scope",
    )
    interval = int(p["interval"])
    require(interval >= 60, "minimum interval 60 seconds")
    scope = digest([site, p["workspace_id"], interval])
    now = instant(p.get("now", utc()))
    slot = now // interval
    state = p.get("state") or {"scope": scope, "slot": slot - 1, "active": []}
    require(state["scope"] == scope, "monitor mismatch")
    if slot <= state["slot"]:
        return {"status": "duplicate", "alerts": [], "state": state}
    review = compare(p)
    alerts = []
    active = {}
    for event in review.get("events", []):
        url = event["url"]
        if event["verdict"] == "unexpected":
            key = digest([url, event["changes"], event["planned"]])
            active[url] = key
            if key not in state["active"]:
                alerts.append(event)
        elif event["verdict"] == "unknown" and url in state.get("by_url", {}):
            active[url] = state["by_url"][url]
    return {
        "status": review["status"],
        "review": review,
        "alerts": alerts,
        "missed": slot - state["slot"] - 1,
        "state": {
            "scope": scope,
            "slot": slot,
            "active": list(active.values()),
            "by_url": active,
        },
        "next_epoch": (slot + 1) * interval,
    }
