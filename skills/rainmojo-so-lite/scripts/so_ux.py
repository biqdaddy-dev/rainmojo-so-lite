"""Local UX inspection. No network, persistence, transaction or publishing adapter."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401


import argparse
import json
import math
import re
from datetime import datetime
from pathlib import Path

import so_ux_design as design
import so_ux_metrics as metrics

WIDTHS = [320, 390, 768, 1440]
JOURNEY = {
    "menu": "Expose the next step from navigation",
    "search": "Offer a way out of empty results",
    "filter": "Retain filters on return",
    "back": "Restore selection on return",
    "keyboard_focus": "Tab to the last control with the sticky panel open. Keep focus visible",
    "touch": "Check actual target and spacing on the device",
    "dialog": "Trap and restore focus",
    "label": "Bind a persistent accessible name",
    "error": "Link the error to its field",
    "preserve_fields": "Submit invalid data and retain other fields",
    "retry": "Offer a non-destructive retry",
    "duplicate": "Ignore repeated submission",
    "success": "Announce the confirmation once",
    "first_view": "Ask a new visitor what happens next",
    "reader": "Verify names and announcements with a screen reader",
}
OFFER = {
    "value": "Ask visitors to explain the offer",
    "price": "Show complete pricing before action",
    "terms": "Show mandatory terms beside the decision",
    "action": "Use a specific action verb",
    "hierarchy": "Make the main action distinguishable",
    "destination": "Match the action to the destination",
    "contact": "Give a verified support route",
    "review": "Request evidence or omit the review",
    "cancellation": "Explain cancellation before confirmation",
    "urgency": "Remove unverified scarcity",
    "fees": "Show fees before confirmation",
    "consent": "Remove preselected extras",
}
POST = (
    "target",
    "neighbor",
    "visual",
    "brand",
    "flow",
    "accessibility",
    "price",
    "store",
    "seo",
    "links",
    "canonical",
    "robots",
    "schema",
    "redirect",
    "no_cloaking",
    "events_unique",
    "lab_speed",
    "field_speed",
    "restoration",
)
VISUAL = {
    "clipped": "Inspect Thai marks and mixed units at the recorded zoom with fallback font",
    "overflow": "Wrap text and prices without hiding their units",
    "small_target": "Verify spacing or exception",
    "contrast": "Verify effective foreground and background in this state",
    "brand_match": "Check the approved guide",
    "grid": "Check column edges against the guide",
    "alignment": "Compare reading start points",
    "spacing": "Compare within and between groups",
    "hierarchy": "Test reading order",
    "balance": "Check visual weight",
    "consistency": "Check repeated controls",
}


def require(value):
    if not value:
        raise ValueError()


def label(value):
    require(
        isinstance(value, str)
        and re.fullmatch(r"[A-Za-z0-9_#.:-]{1,80}", value)
        and not re.search(r"\d{9}", value)
    )
    return value


def number(value):
    require(type(value) in (int, float) and math.isfinite(value))
    return value


def location(row):
    position = {"evidence": label(row["evidence"])}
    if "selector" in row:
        position["selector"] = label(row["selector"])
    if "box" in row:
        box = row["box"]
        require(
            isinstance(box, list)
            and len(box) == 4
            and all(number(x) is not None for x in box)
            and min(box[2:]) > 0
        )
        position["box"] = box
    require(len(position) > 1)
    return position


def screen(data):
    if data.get("redacted") is not True:
        return {"status": "blocked", "reason": "redacted measurements required"}
    context = {
        key: label(data[key])
        for key in (
            "client",
            "goal",
            "device",
            "lang",
            "font",
            "theme",
            "state",
            "source",
        )
    }
    context.update({key: number(data[key]) for key in ("zoom", "width", "height")})
    require(min(context[k] for k in ("zoom", "width", "height")) > 0)
    time = datetime.fromisoformat(data["time"].replace("Z", "+00:00"))
    require(time.utcoffset() is not None)
    context["time"] = time.isoformat()
    require(context["source"] in ("image", "dom"))
    image = context["source"] == "image"
    issues, checked = [], set()
    for row in data["items"]:
        pos = location(row)
        fails = []
        for key in (
            "clipped",
            "overflowing",
            "brand_match",
            "grid",
            "alignment",
            "spacing",
            "hierarchy",
            "balance",
            "consistency",
        ):
            if key in row:
                require(type(row[key]) is bool)
                checked.add(key)
                if row[key] == (key in ("clipped", "overflowing")):
                    fails.append("overflow" if key == "overflowing" else key)
        if not image and "box" in pos:
            x, _y, width, height = pos["box"]
            checked.add("bounds")
            if (
                x < -1
                or x + width > context["width"] + 1
                or number(row.get("scroll_width", width)) > width + 1
            ):
                fails.append("overflow")
            if (
                row.get("interactive")
                and min(width, height) < 24
                and not row.get("spacing_exception")
            ):
                fails.append("small_target")
            if "color" in row and "background" in row:
                ratio = design.contrast(row["color"], row["background"])
                if ratio < (3 if row.get("large_text") is True else 4.5):
                    fails.append("contrast")
                    pos["ratio"] = round(ratio, 2)
        issues.extend(dict(pos, code=k, fix=VISUAL[k]) for k in dict.fromkeys(fails))
    return {
        "status": "review" if issues else "KEEP" if checked else "unknown",
        "issues": issues,
        "count": len(issues),
        "context": context,
        "checked": sorted(checked),
        "pending_widths": [w for w in WIDTHS if w != context["width"]],
        "unverified": ["tap", "scroll", "keyboard", "human"]
        + (["dom", "computed_font"] if image else []),
    }


def inspect_steps(data):
    offer = data["op"] == "offer"
    checklist = OFFER if offer else JOURNEY
    issues, seen, evidence = [], set(), []
    for row in data.get("steps", []):
        key = row["check"]
        require(key in checklist and type(row["passed"]) is bool)
        pos = location(row)
        if "action" in row:
            pos["action"] = label(row["action"])
        seen.add(key)
        evidence.append(dict(pos, check=key, passed=row["passed"]))
        if not row["passed"]:
            issues.append(dict(pos, code=key, fix=checklist[key]))
    pending = sorted(set(checklist) - seen)
    blocked = offer and any(
        i["code"] in ("terms", "price", "fees", "consent", "urgency", "review")
        for i in issues
    )
    result = {
        "status": "blocked"
        if blocked
        else "review"
        if issues
        else "unknown"
        if pending
        else "KEEP",
        "pending": pending,
        "issues": issues,
        "count": len(issues),
        "observations": evidence,
    }
    if offer:
        result["test"] = (
            "Ask for price, obligations and next step, then measure verified completions per entrant"
        )
    else:
        result["agent_ready"] = (
            data.get("agent_ready") is True if "agent_ready" in data else None
        )
        result["human"] = "unknown"
        if "human" in data:
            human = data["human"]
            require(type(human["passed"]) is bool)
            result["human"] = dict(location(human), passed=human["passed"])
            if not human["passed"]:
                result["status"] = "review"
        result["manual"] = [
            "real device",
            "screen reader",
            "WCAG 2.2 AA exceptions",
            "comprehension",
        ]
    return result


def shop(data):
    require(data["platform"] in ("shopify", "woocommerce"))
    sku = label(data["sku"])
    variants = {label(v["sku"]): v for v in data["variants"]}
    require(len(variants) == len(data["variants"]) and sku in variants)
    variant = variants[sku]
    count = metrics.integer(data["quantity"])
    require(count > 0)
    price = metrics.integer(variant["price"])
    issues = []
    if (
        min(
            metrics.integer(variant["stock"]),
            metrics.integer(data.get("current_stock", variant["stock"])),
        )
        < count
    ):
        issues.append("stock_changed")
    if (
        data.get("displayed_price") != price
        or data.get("current_price", price) != price
    ):
        issues.append("price_changed")
    if data.get("terms_visible") is not True:
        issues.append("terms")
    if data.get("promo_expired"):
        issues.append("expired")
    if data.get("addon_preselected"):
        issues.append("consent")
    total = None
    if data.get("shipping") is None or data.get("fees") is None:
        issues.append("unknown_cost")
    else:
        total = (
            price * count
            + metrics.integer(data["shipping"])
            + metrics.integer(data["fees"])
        )
        if data.get("addon_selected") is True:
            total += metrics.integer(data["addon"])
        if data.get("displayed_total", total) != total:
            issues.append("cart_mismatch")
    for name in (
        "category",
        "filter",
        "gallery",
        "cart",
        "refund",
        "retry",
        "checkout",
    ):
        if data.get(name) is False:
            issues.append(name)
    return {
        "status": "blocked" if issues else "simulation",
        "platform": data["platform"],
        "issues": issues,
        "count": len(issues),
        "total": total,
        "order_created": False,
        "missing_rights": [
            k for k in ("checkout", "theme") if data.get(k + "_right") is not True
        ],
        "pending": [
            k
            for k in (
                "category",
                "filter",
                "gallery",
                "cart",
                "refund",
                "retry",
                "checkout",
                "current_stock",
                "current_price",
                "displayed_total",
            )
            if k not in data
        ],
    }


REQUIRED_CHANNELS = (
    ("codex", "full"),
    ("claude-code", "full"),
    ("cowork", "full"),
    ("antigravity", "full"),
    ("lite", "lite"),
    ("claude-web", "connector"),
)


def matrix(rows):
    require(isinstance(rows, list) and rows and all("receipts" not in r for r in rows))
    indexed = {(label(r["host"]), label(r["edition"])) for r in rows}
    require(len(indexed) == len(rows))
    pending = sorted(set(REQUIRED_CHANNELS) - indexed)
    missing = sorted({edition for host, edition in pending})
    results = [postcheck(row) for row in rows]
    states = {r["status"] for r in results}
    status = (
        "blocked"
        if states & {"blocked", "stale"}
        else "unknown"
        if missing or states != {"passed"}
        else "passed"
    )
    return {
        "status": status,
        "technical": status,
        "business": "see_receipts",
        "receipts": results,
        "pending_editions": missing,
        "pending_channels": [{"host": h, "edition": e} for h, e in pending],
        "release_authorized": False,
        "rollback_executed": False,
    }


def postcheck(data):
    if "receipts" in data:
        return matrix(data["receipts"])
    result = {
        "release_authorized": False,
        "rollback_executed": False,
        "business": "pending",
        "technical": "unknown",
        "review_on": None,
    }
    if ("approved_hash" in data or "current_hash" in data) and (
        not re.fullmatch("[0-9a-f]{64}", data.get("approved_hash", ""))
        or data.get("approved_hash") != data.get("current_hash")
    ):
        return dict(result, status="stale", next="Obtain a new scoped diff approval")
    before, after = data["before"], data["after"]
    keys = set(before) | set(after) | set(POST)
    for k in keys:
        label(k)
        require(
            all(v is None or type(v) is bool for v in (before.get(k), after.get(k)))
        )
    lost = sorted(k for k in keys if before.get(k) is True and after.get(k) is not True)
    failed = sorted(k for k in keys if after.get(k) is False)
    pending = sorted(k for k in keys if after.get(k) is None or before.get(k) is None)
    if "review_on" in data:
        result["review_on"] = metrics.day(data["review_on"]).isoformat()
    if "business_trial" in data:
        result["business"] = metrics.trial(data["business_trial"])
    state = "blocked" if lost or failed else "unknown" if pending else "passed"
    return dict(
        result,
        status=state,
        technical=state,
        regressions=lost,
        failures=failed,
        pending=pending,
        host=label(data.get("host", "unknown")),
        edition=label(data.get("edition", "unknown")),
        next="Verify restore point and affected IDs with owner"
        if lost or failed
        else "Review independent evidence",
    )


OPS = {
    "screen": screen,
    "journey": inspect_steps,
    "offer": inspect_steps,
    "shop": shop,
    "postcheck": postcheck,
    "funnel": metrics.funnel,
    "trial": metrics.trial,
    "blind": metrics.blind,
    "prototype": design.prototype,
}


PRIVATE = frozenset(
    [
        "video",
        "clip",
        "replay",
        "screenshot",
        "token",
        "password",
        "session_token",
        "api_key",
        "authorization",
        "cookie",
        "phone",
        "email",
        "address",
        "form_data",
        "url",
    ]
)


def private_fields(value):
    if isinstance(value, dict):
        return any(
            key.lower() in PRIVATE or private_fields(child)
            for key, child in value.items()
        )
    if isinstance(value, list):
        return any(private_fields(child) for child in value)
    return False


def run(payload: dict) -> dict:
    op = None
    try:
        if not isinstance(payload, dict) or payload.get("op") not in OPS:
            raise ValueError()
        op = payload["op"]
        if private_fields(payload):
            return {
                "op": op,
                "status": "blocked",
                "live": False,
                "reason": "Remove private fields or use aggregate counts",
            }
        if payload.get("write") or payload.get("publish") or payload.get("launch"):
            return {
                "op": op,
                "status": "blocked",
                "live": False,
                "reason": "offline only, separate scoped approval required",
            }
        return dict(OPS[op](payload), op=op, live=False)
    except (
        AttributeError,
        TypeError,
        ValueError,
        KeyError,
        IndexError,
        ArithmeticError,
        RecursionError,
    ):
        return {
            "op": op,
            "status": "invalid",
            "live": False,
            "reason": "Check input schema and redaction",
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", help="UTF-8 JSON file, defaults to stdin")
    args = parser.parse_args()
    try:
        raw = Path(args.input).read_bytes() if args.input else sys.stdin.buffer.read()
        result = run(json.loads(raw.decode("utf-8-sig")))
    except (OSError, ValueError, RecursionError):
        result = run({})
    sys.stdout.buffer.write(
        (json.dumps(result, ensure_ascii=False, allow_nan=False) + "\n").encode()
    )
    return int(result["status"] == "invalid")


if __name__ == "__main__":
    raise SystemExit(main())
