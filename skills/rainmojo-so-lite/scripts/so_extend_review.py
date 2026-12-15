"""Evidence checks for authors, site owners and reviewers. No external action."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401


import base64
import hashlib
import io
import re
import unicodedata
from collections import defaultdict
from decimal import Decimal
from difflib import unified_diff

from so_site_common import digest, instant, require, root, table, urlkey

DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")
NUMBER = re.compile(r"(?<![\d.,])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![\d.,]\d)")


def quantity(claim, fact):
    """Compare an attributed number and its unit. Never verify the claim's meaning."""
    text = claim["text"].translate(DIGITS)
    if not fact or not fact.get("source_ref"):
        return "missing_source"
    for field in ("subject", "product", "product_id", "sku", "variant"):
        if (field in claim or field in fact) and claim.get(field) != fact.get(field):
            return "subject_mismatch"
    if not text.strip():
        return "empty"
    if "value" not in fact:
        return (
            "matching_excerpt"
            if fact.get("excerpt", "").strip() == claim["text"].strip()
            else "review_wording"
        )
    if not fact.get("unit"):
        return "missing_unit"
    matches = list(NUMBER.finditer(text))
    if len(matches) != 1:
        return "review_quantity"
    m = matches[0]
    unit = fact["unit"]
    # Require a complete unit token to avoid confusing g and gallons or บาท and บาท/วัน.
    tail = text[m.end() :].lstrip()
    if not tail.startswith(unit) or (
        tail[len(unit) :] and tail[len(unit)] not in " .,;:!?)]}ฯ\n\t"
    ):
        return "unit_mismatch"
    measured = Decimal(m.group().replace(",", ""))
    return (
        "supported_quantity"
        if measured == Decimal(str(fact["value"]).translate(DIGITS).replace(",", ""))
        else "conflict"
    )


def image_features(image):
    from PIL import Image

    data = base64.b64decode(image["base64"], validate=True)
    require(len(data) <= 10 * 1024**2, "image too large")
    with Image.open(io.BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as source:
        w, h = source.size
        require(
            w * h <= 24_000_000 and getattr(source, "n_frames", 1) == 1,
            "single frame only",
        )
        pixels = source.convert("RGB").resize((9, 8))
        colors = [pixels.getpixel((x, y)) for y in range(8) for x in range(9)]
        # Relative luminance edges plus average colour reject different flat-color cards.
        bits = sum(
            1 << i
            for i in range(71)
            if i % 9 != 8 and sum(colors[i]) > sum(colors[i + 1])
        )
        mean = [sum(rgb[i] for rgb in colors) // 72 for i in range(3)]
    return {
        "width": w,
        "height": h,
        "ratio": w / h,
        "sha256": hashlib.sha256(data).hexdigest(),
        "edges": bits,
        "mean": mean,
    }


def assets(images):
    rows = []
    pairs = []
    require(len(images) <= 500, "batch image review")
    for image in images:
        require(
            image["id"] and all(item["id"] != image["id"] for item in rows), "image ID"
        )
        info = image_features(image)
        issues = [
            key
            for key in ("source_ref", "rights", "alt")
            if not str(image.get(key) or "").strip()
        ]
        if image.get("rights") not in ("owned", "licensed", "approved"):
            issues.append("unverified_rights")
        if image.get("brand_approved") is not True:
            issues.append("brand_review")
        if image.get("required_width", 0) > info["width"]:
            issues.append("too_small")
        if (
            image.get("required_ratio")
            and abs(info["ratio"] - image["required_ratio"]) > 0.01
        ):
            issues.append("aspect_ratio")
        if (
            image.get("role") == "hero"
            and image.get("previous_sha256")
            and info["sha256"] != image["previous_sha256"]
        ):
            issues.append("hero_changed")
        row = dict(
            info,
            id=image["id"],
            source_ref=image.get("source_ref"),
            alt=image.get("alt"),
            role=image.get("role"),
            issues=issues,
            reuse_id=image.get("reuse_id"),
        )
        for other in rows:
            exact = info["sha256"] == other["sha256"]
            near = (info["edges"] ^ other["edges"]).bit_count() <= 5 and max(
                abs(a - b) for a, b in zip(info["mean"], other["mean"], strict=True)
            ) <= 18
            if exact or near:
                intentional = bool(
                    row["reuse_id"] and row["reuse_id"] == other["reuse_id"]
                )
                pairs.append(
                    {
                        "images": [other["id"], row["id"]],
                        "match": "exact" if exact else "possible_near",
                        "intentional": intentional,
                    }
                )
        rows.append(row)
    return rows, pairs


def content_review(p):
    facts = {f["id"]: f for f in p.get("facts", [])}
    require(len(facts) == len(p.get("facts", [])), "duplicate fact ID")
    claims = []
    for claim in p.get("claims", []):
        fact = facts.get(claim.get("fact"))
        verdict = quantity(claim, fact)
        claims.append(
            {
                "location": claim.get("location"),
                "text": claim["text"],
                "fact": claim.get("fact"),
                "verdict": verdict,
                "source_ref": fact.get("source_ref") if fact else None,
                "scope": "quantity_and_unit_only"
                if fact and "value" in fact
                else "excerpt_only"
                if fact
                else "unverified",
                "claim_verified": False,
            }
        )
    brief = []
    for entry in p.get("questions", []):
        missing = [
            k
            for k in ("question", "heading", "evidence_needed", "reviewer")
            if not entry.get(k)
        ]
        brief.append(dict(entry, missing=missing))
    images, pairs = assets(p.get("images", []))
    hold = (
        any(
            c["verdict"] not in ("matching_excerpt", "supported_quantity")
            for c in claims
        )
        or any(q["missing"] for q in brief)
        or any(x["issues"] for x in images)
        or any(not x["intentional"] for x in pairs)
    )
    return {
        "claims": claims,
        "claim_review_note": "A quantity match checks the number and unit only. A reviewer must verify the product, subject and meaning against the source.",
        "brief": brief,
        "images": images,
        "duplicates": pairs,
        "hold": bool(hold),
        "manual_review_required": True,
    }


def frontmatter(text):
    if not text.startswith("---\n"):
        return {}
    import yaml

    header, sep, body = text[4:].partition("\n---\n")
    require(sep and body.strip(), "invalid frontmatter")
    require(len(header) < 65536, "frontmatter too large")
    metadata = yaml.safe_load(header)
    keys = yaml.compose(header, Loader=yaml.SafeLoader)
    require(
        isinstance(keys, yaml.MappingNode) and len(keys.value) == len(metadata or {}),
        "ambiguous frontmatter",
    )
    require(
        isinstance(metadata, dict) and all(isinstance(k, str) for k in metadata),
        "invalid frontmatter",
    )
    return metadata


def git_draft(p):
    path = p["path"]
    branch = p["branch"]
    before, after = p["before"], p["after"]
    parts = path.split("/")
    require(
        not any(
            re.fullmatch(
                r"(?:aux|prn|con|nul|com[1-9]|lpt[1-9])",
                part.split(".")[0],
                re.IGNORECASE,
            )
            for part in parts
        ),
        "reserved path",
    )
    require("\r" not in before + after and after.strip(), "use normalized LF text")
    if path.lower().endswith(".json"):
        import json

        json.loads(after)
    require(
        all(
            re.fullmatch(r"[\w-][\w.-]*", part) and not part.endswith(".")
            for part in parts
        )
        and path.lower().endswith((".md", ".mdx", ".html", ".txt", ".json", ".rst")),
        "content paths only",
    )
    require(
        re.fullmatch("[A-Za-z0-9_-][A-Za-z0-9_/-]*", branch)
        and not branch.endswith("/")
        and "//" not in branch
        and branch.lower() not in ("main", "master", "head", p["base"].lower()),
        "feature branch required",
    )
    require(
        before != after
        and (not before or before.endswith("\n"))
        and after.endswith("\n")
        and "\x00" not in before + after,
        "expected changed text with final newline",
    )
    initial, proposed = frontmatter(before), frontmatter(after)
    require(
        set(initial) <= set(proposed)
        and set(p.get("required_keys", [])) <= set(proposed),
        "frontmatter keys missing",
    )
    for key in p.get("preserve", ["slug", "layout", "lang"]):
        if key in initial:
            require(initial[key] == proposed[key], "protected frontmatter changed")
    patch = "".join(
        unified_diff(
            before.splitlines(keepends=True),
            after.splitlines(keepends=True),
            fromfile="a/" + path if before else "/dev/null",
            tofile="b/" + path,
        )
    )
    return {
        "branch": branch,
        "base": p["base"],
        "path": path,
        "patch": patch,
        "before_digest": digest(before),
        "after_digest": digest(after),
        "pr": {"title": p["title"], "body": p.get("summary", ""), "draft": True},
        "separate_approvals": ["push", "open_pr"],
        "readback": "unknown"
        if "readback" not in p
        else "match"
        if p["readback"] == after
        else "mismatch",
    }


def wp_draft(p):
    site = root(p["site"])
    before = p["before"]
    fields = p["fields"]
    require(
        fields
        and set(fields) <= {"title", "slug", "excerpt", "content"}
        and all(isinstance(x, str) for x in fields.values()),
        "unsupported draft field",
    )
    draft = dict(fields, status="draft")
    read = p.get("readback")

    def raw(post, key):
        value = post.get(key)
        return value.get("raw") if isinstance(value, dict) else value

    changed = {k: [raw(before, k), v] for k, v in draft.items() if raw(before, k) != v}
    verdict = "unknown"
    if read:
        if (
            read.get("status") != "draft"
            or before.get("id")
            and before["id"] != read.get("id")
        ):
            verdict = "mismatch"
        elif (
            not read.get("id")
            or not read.get("link")
            or any(raw(read, k) is None for k in draft)
        ):
            verdict = "unknown"
        else:
            verdict = (
                "match"
                if root(read["link"]) == site
                and all(raw(read, k) == v for k, v in draft.items())
                else "mismatch"
            )
    return {
        "site": site,
        "draft": draft,
        "changes": changed,
        "before_digest": digest(before),
        "verdict": verdict,
        "review_required": True,
        "hold": before.get("status") in ("publish", "future", "private")
        or "current" in p
        and digest(p["current"]) != digest(before),
    }


def ai_evidence(p):
    results = []
    for row in table(p["rows"]):
        url = urlkey(row["url"])
        if any(
            str(item.get("dry_run")).strip().lower() in ("true", "1", "yes")
            for item in (p, row)
        ):
            # Keep rehearsal context isolated from evidence of an actual observation.
            results.append(
                {
                    "url": url,
                    "source_ref": row.get("source_ref"),
                    "version": row.get("version"),
                    "observed_at": None,
                    "dry_run": True,
                    "readiness": "simulated",
                    "rendered_ref": None,
                    "webmcp": "simulated",
                    "tool_names": [],
                    "registration_ref": None,
                    "citation_url": None,
                    "citation": "simulated",
                    "quote": None,
                    "task": "simulated",
                    "task_ref": None,
                }
            )
            continue
        confirmed = bool(
            row.get("source_ref") and row.get("version") and row.get("observed_at")
        )
        if confirmed:
            instant(row["observed_at"])
        quote = row.get("quote") or ""
        cited = bool(
            confirmed
            and quote.strip()
            and quote in (row.get("answer") or "")
            and row.get("citation_url")
            and urlkey(row["citation_url"]) == url
        )
        task = "unknown"
        if (
            confirmed
            and row.get("read_only") is True
            and row.get("task_ref")
            and row.get("task") in ("completed", "failed")
        ):
            task = row["task"]
        # Recorded browser evidence only. A script mention in HTML does not show a registered tool.
        tools = row.get("registered_tools")
        valid_tools = (
            isinstance(tools, list)
            and bool(tools)
            and all(isinstance(t, str) and t.strip() for t in tools)
        )
        rendered = confirmed and row.get("rendered") is True
        results.append(
            {
                "url": url,
                "source_ref": row.get("source_ref"),
                "version": row.get("version"),
                "observed_at": row.get("observed_at"),
                "readiness": row.get("readiness"),
                "rendered_ref": row.get("dom_ref") if rendered else None,
                "webmcp": "observed"
                if rendered
                and row.get("dom_ref")
                and valid_tools
                and row.get("registration_ref")
                else "unknown",
                "tool_names": tools if rendered and valid_tools else [],
                "registration_ref": row.get("registration_ref")
                if rendered and valid_tools
                else None,
                "citation_url": url if cited else None,
                "citation": "observed" if cited else "unknown",
                "quote": quote if cited else None,
                "task": task,
                "task_ref": row.get("task_ref"),
            }
        )
    return {"rows": results}


def template_review(p):
    groups = defaultdict(list)
    intents = defaultdict(list)
    reasons = defaultdict(set)
    for row in table(p["rows"]):
        url = urlkey(row["url"])
        city = row.get("city", "").strip()
        text = unicodedata.normalize("NFC", row["text"]).casefold()
        if city:
            text = text.replace(unicodedata.normalize("NFC", city).casefold(), "<city>")
        normalized = " ".join(text.split())
        groups[digest(normalized)].append(url)
        if row.get("intent") and row.get("audience"):
            intents[row["intent"], row["audience"]].append(url)
        if not normalized or not row.get("specific_fact") or not row.get("source_ref"):
            reasons[url].add("missing_local_evidence")
    duplicates = []
    for typ, sets in (
        ("city_or_exact_duplicate", groups),
        ("intent_collision", intents),
    ):
        for urls in sets.values():
            if len(set(urls)) > 1:
                if typ == "city_or_exact_duplicate":
                    duplicates.append(sorted(set(urls)))
                for url in urls:
                    reasons[url].add(typ)
    return {
        "duplicates": duplicates,
        "hold": {k: sorted(v) for k, v in reasons.items()},
        "review_required": True,
    }


def migration_review(p):
    rows = table(p["rows"])
    mapping = {urlkey(row["source"]): urlkey(row["target"]) for row in rows}
    require(len(rows) == len(mapping), "duplicate source in mapping")
    checks = []
    for row in rows:
        source = urlkey(row["source"])
        target = mapping[source]
        chain = []
        at = source
        while at in mapping and at not in chain and len(chain) < 50:
            chain.append(at)
            at = mapping[at]
        actual = urlkey(row["location"], source) if row.get("location") else None
        if at in chain:
            verdict = "loop"
        elif len(chain) == 50 and at in mapping:
            verdict = "chain_limit"
        elif len(chain) > 1:
            verdict = "chain"
        elif not row.get("status"):
            verdict = "unknown"
        elif int(row["status"]) not in (301, 308):
            verdict = "not_permanent"
        elif actual != target:
            verdict = "wrong_target"
        elif (
            not row.get("target_status")
            or not row.get("canonical")
            or row.get("noindex") is None
            or not row.get("source_ref")
        ):
            verdict = "unknown"
        elif (
            int(row["target_status"]) != 200
            or urlkey(row["canonical"], target) != target
            or str(row["noindex"]).lower() != "false"
        ):
            verdict = "destination_issue"
        else:
            verdict = "verified"
        checks.append(
            {
                "source": source,
                "target": target,
                "actual": actual,
                "chain": chain + [at],
                "observed_at": row.get("observed_at"),
                "verdict": verdict,
                "source_ref": row.get("source_ref"),
            }
        )
    return {
        "rows": checks,
        "review_required": not checks
        or any(row["verdict"] != "verified" for row in checks),
    }


def experiment_review(p):
    changed, control = (
        set(map(urlkey, values)) for values in (p["changed"], p["control"])
    )
    require(changed and control and not changed & control, "control contamination")
    by_url = {}
    seen = set()
    require(
        not control.intersection(map(urlkey, p.get("other_changes", []))),
        "control edited",
    )
    for row in table(p.get("rows", [])):
        url = urlkey(row["url"])
        require(
            url in changed | control and url not in seen, "unknown or duplicate URL"
        )
        seen.add(url)
        require(
            url not in control or str(row.get("edited")).lower() != "true",
            "control changed",
        )
        if row.get("canonical"):
            canonical = urlkey(row["canonical"], url)
            require(
                canonical not in (control if url in changed else changed),
                "cross-group canonical",
            )
        if all(
            row.get(k) not in ("", None)
            for k in ("before", "after", "metric", "window", "source_ref")
        ):
            by_url[url] = row
    scope = {(row["metric"], row["window"]) for row in by_url.values()}
    missing = sorted((changed | control) - set(by_url))
    if missing or len(scope) != 1:
        return {"status": "partial", "missing": missing, "change_difference": None}

    def delta(group):
        values = [
            Decimal(str(by_url[url]["after"])) - Decimal(str(by_url[url]["before"]))
            for url in sorted(group)
        ]
        require(all(v.is_finite() for v in values), "invalid measurements")
        return sum(values) / len(values)

    return {
        "status": "measured",
        "changed": len(changed),
        "control": len(control),
        "change_difference": str(delta(changed) - delta(control)),
        "metric": next(iter(scope))[0],
        "causal_claim": False,
    }
