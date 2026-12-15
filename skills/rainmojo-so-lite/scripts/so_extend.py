"""Local evidence, import and draft adapters. One UTF-8 JSON request on stdin."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401


import json
import re
from collections import defaultdict
from urllib.parse import unquote, urlsplit

from so_extend_review import (
    ai_evidence,
    content_review,
    experiment_review,
    git_draft,
    migration_review,
    template_review,
    wp_draft,
)
from so_site_common import digest, instant, require, root, table, urlkey


def link_review(p):
    from bs4 import BeautifulSoup

    by_link = defaultdict(list)
    for row in table(p["rows"]):
        source, target = urlkey(row["source"]), urlkey(row["target"])
        require(row.get("source_ref") and row.get("observed_at"), "unattributed link")
        instant(row["observed_at"])
        status = int(row.get("status") or 0)
        finding = "unknown"
        matches = []
        redirect = None
        if status in (301, 302, 303, 307, 308) and row.get("location"):
            finding = "redirect"
            redirect = urlkey(row["location"], source)
        elif status == 200 and row.get("html", "").strip():
            soup = BeautifulSoup(row["html"], "html.parser")
            base = soup.find("base", href=True)
            origin = urlkey(base["href"], source) if base else source
            for tag in soup.find_all("a", href=True):
                try:
                    if urlkey(tag["href"], origin) != target:
                        continue
                except ValueError:
                    continue
                matches.append(
                    {
                        "anchor": tag.get_text(" ", strip=True),
                        "rel": [t.lower() for t in tag.get("rel", [])],
                    }
                )
            document_nofollow = any(
                "nofollow" in m.get("content", "").lower().replace(",", " ").split()
                for m in soup.find_all("meta", attrs={"name": "robots"})
            )
            if matches:
                finding = (
                    "nofollow"
                    if document_nofollow or all("nofollow" in m["rel"] for m in matches)
                    else "found"
                )
            elif str(row.get("complete", True)).lower() == "true":
                finding = "missing"
        elif status in (404, 410):
            finding = "source_removed"
        by_link[source, target].append(
            {
                "observed_at": row["observed_at"],
                "source_ref": row["source_ref"],
                "finding": finding,
                "links": matches,
                "redirect": redirect,
                "status": status or None,
            }
        )
    ledger = []
    decisions = {}
    for item in p.get("decisions", []):
        key = urlkey(item["source"]), urlkey(item["target"])
        require(
            key in by_link
            and item.get("reviewer")
            and item.get("reason")
            and item.get("decision")
            and item.get("reviewed_at"),
            "invalid review",
        )
        instant(item["reviewed_at"])
        require(key not in decisions, "ambiguous reviews")
        decisions[key] = {
            k: item[k] for k in ("reviewer", "reason", "decision", "reviewed_at")
        }
    for (source, target), history in sorted(by_link.items()):
        history.sort(key=lambda h: (instant(h["observed_at"]), digest(h)))
        seen = [h["observed_at"] for h in history if h["links"]]
        latest = [
            x
            for x in history
            if instant(x["observed_at"]) == instant(history[-1]["observed_at"])
        ]
        decision = decisions.get((source, target))
        stale = decision is not None and instant(decision["reviewed_at"]) < instant(
            history[-1]["observed_at"]
        )
        ledger.append(
            {
                "source": source,
                "target": target,
                "last_seen": seen[-1] if seen else None,
                "history": history,
                "latest": latest[0]["finding"]
                if len(
                    {digest([x["finding"], x["links"], x["redirect"]]) for x in latest}
                )
                == 1
                else "conflict",
                "human_review": decision,
                "review_stale": stale,
                "evidence_id": digest([source, target, history]),
                "changed": len(
                    {
                        digest([x["finding"], x["links"], x["redirect"]])
                        for x in history
                        if x["finding"] != "unknown"
                    }
                )
                > 1,
            }
        )
    return {"ledger": ledger, "review_required": True}


def scoped(url, site, prefix):
    require(
        isinstance(prefix, str)
        and prefix.startswith("/")
        and prefix.endswith("/")
        and not re.search(r"[?#%\\]|//|/\.{1,2}/", prefix),
        "invalid scope",
    )
    require(
        url == url.strip() and "#" not in url and not any(c.isspace() for c in url),
        "invalid URL",
    )
    require(not re.search(r"%(?![0-9A-Fa-f]{2})", url), "invalid escapes")
    path = urlsplit(url).path or "/"
    decoded = unquote(path, errors="strict")
    require(
        not re.search(r"%(?:2f|5c|25|00)", path, re.IGNORECASE)
        and not re.search(r"[\\\x00-\x1f]|//", decoded)
        and not set(decoded.split("/")) & {".", ".."}
        and decoded.startswith(prefix),
        "outside prefix",
    )
    require(root(url) == site and urlsplit(url).port is None, "outside site")
    return urlkey(url)


def index_plan(p):
    action = p["action"]
    limits = {"google_indexing": 1, "indexnow": 10000, "bing_submit": 500}
    require(action in limits, "unsupported index action")
    site = root(p["site"])
    require(
        site == p["site"]
        and site.startswith("https://")
        and urlsplit(site).port is None
        and re.fullmatch(r"[a-z0-9.-]+", urlsplit(site).hostname),
        "explicit TLS site root required",
    )
    prefix = p.get("prefix", "/")
    eligible = {}
    held = []
    for row in table(p["rows"]):
        try:
            url = scoped(row["url"], site, prefix)
            require(
                row.get("source_ref") and row.get("observed_at"), "missing provenance"
            )
            instant(row["observed_at"])
            schema = row.get("schema") or {}
            if action == "google_indexing":
                require(
                    isinstance(schema, dict)
                    and (
                        schema.get("@type") == "JobPosting"
                        or (
                            schema.get("@type") == "VideoObject"
                            and isinstance(schema.get("publication"), dict)
                            and schema["publication"].get("@type") == "BroadcastEvent"
                        )
                    ),
                    "unsupported Google type",
                )
                schema = {"@type": schema["@type"]}
                if schema["@type"] == "VideoObject":
                    schema["publication"] = {"@type": "BroadcastEvent"}
            else:
                schema = {}
            eligible.setdefault(
                url,
                {
                    "url": url,
                    "source_ref": row["source_ref"],
                    "observed_at": row["observed_at"],
                    "schema": schema,
                },
            )
        except (TypeError, ValueError, KeyError, AttributeError) as exc:
            safe_reasons = {
                "invalid scope",
                "invalid URL",
                "outside prefix",
                "outside site",
                "missing provenance",
                "unsupported Google type",
                "invalid escapes",
            }
            reason = str(exc) if str(exc) in safe_reasons else "invalid evidence"
            held.append({"ref": row.get("source_ref"), "reason": reason})
    ordered = [eligible[url] for url in sorted(eligible)]
    for item in ordered[limits[action] :]:
        held.append({"ref": item["source_ref"], "reason": "requires_new_batch"})
    return {
        "action": action,
        "target": site,
        "operations": ordered[: limits[action]],
        "held": held,
        "approval_required": True,
        "indexed": None,
    }


def local_grid(p):
    branches = {}
    for b in table(p["branches"]):
        require(
            b["id"]
            and b["id"] not in branches
            and b.get("name")
            and b.get("source_ref"),
            "unidentified branch",
        )
        if b.get("observed_at"):
            instant(b["observed_at"])
        branches[b["id"]] = {
            k: b.get(k)
            for k in ("name", "address", "phone", "hours", "source_ref", "observed_at")
        }
    points = []
    maps = defaultdict(dict)
    for row in table(p["rows"]):
        branch = row["branch"]
        require(branch in branches and row["query"], "unregistered branch or query")
        lat, lng = float(row["lat"]), float(row["lng"])
        require(-90 <= lat <= 90 and -180 <= lng <= 180, "invalid coordinate")
        rank = int(row["rank"]) if row.get("rank") not in ("", None) else None
        depth = int(row.get("depth") or 0)
        require(
            rank is None or rank > 0 and (not depth or rank <= depth), "invalid rank"
        )
        complete = str(row.get("complete")).lower() == "true"
        state = "unknown"
        if row.get("source_ref") and row.get("observed_at"):
            instant(row["observed_at"])
            state = (
                "ranked"
                if rank
                else "not_ranked"
                if depth > 0 and complete
                else "unknown"
            )
        point = {
            "branch": branch,
            "query": row["query"],
            "lat": lat,
            "lng": lng,
            "status": state,
            "rank": rank if state == "ranked" else None,
            "depth": depth,
            "source_ref": row.get("source_ref"),
            "observed_at": row.get("observed_at"),
        }
        grid = maps[branch, row["query"], row.get("window") or row.get("observed_at")]
        require((lat, lng) not in grid, "duplicate coordinate within run")
        grid[lat, lng] = point["rank"] or state
        points.append(point)
    grids = []
    for (branch, q, window), grid in maps.items():
        lats = sorted({k[0] for k in grid}, reverse=True)
        lngs = sorted({k[1] for k in grid})
        require(len(lats) * len(lngs) <= 100000, "use smaller grids")
        grids.append(
            {
                "branch": branch,
                "query": q,
                "window": window,
                "lat": lats,
                "lng": lngs,
                "cells": [
                    [grid.get((lat, lng), "unknown") for lng in lngs] for lat in lats
                ],
            }
        )
    return {"branches": branches, "points": points, "grids": grids}


def web_analytics(p):
    definitions = {
        "matomo": {
            "nb_visits": "visits",
            "nb_uniq_visitors": "unique visitors in supplied window",
            "nb_actions": "actions",
            "nb_pageviews": "page views",
        },
        "posthog": {
            "$pageview": "pageview events",
            "events": "event occurrences",
            "unique_users": "distinct persons under project identity settings",
            "sessions": "project sessions",
        },
    }
    datasets = defaultdict(list)
    seen = set()
    for row in table(p["rows"]):
        provider = row["provider"].lower()
        metric = row["metric"]
        require(
            provider in definitions and metric in definitions[provider],
            "unsupported metric",
        )
        require(
            all(
                row.get(k)
                for k in ("site", "window", "timezone", "source_ref", "observed_at")
            ),
            "missing scope",
        )
        instant(row["observed_at"])
        value = row.get("value")
        if value in (None, ""):
            value = None
        else:
            require(str(value).isdecimal(), "invalid aggregate count")
            value = int(value)
        item = {
            k: row[k]
            for k in (
                "site",
                "metric",
                "window",
                "timezone",
                "observed_at",
                "source_ref",
            )
        }
        item.update(
            value=value,
            definition=definitions[provider][metric],
            status="measured" if value is not None else "unavailable",
        )
        key = digest([provider, item])
        if key not in seen:
            datasets[provider].append(item)
        seen.add(key)
    return {"datasets": dict(datasets), "combined_total": None}


def run(payload):
    if payload["op"] == "bing_read":
        from so_extend_index import bing_read

        return bing_read(payload)
    for handler in (
        link_review,
        index_plan,
        local_grid,
        web_analytics,
        content_review,
        git_draft,
        wp_draft,
        ai_evidence,
        template_review,
        migration_review,
        experiment_review,
    ):
        if handler.__name__ == payload["op"]:
            return handler(payload)
    raise ValueError("unsupported operation")


if __name__ == "__main__":
    try:
        data = sys.stdin.buffer.read(64 * 1024**2 + 1)
        require(len(data) <= 64 * 1024**2, "request too large")
        print(json.dumps(run(json.loads(data.decode("utf-8-sig"))), allow_nan=False))
    except Exception as exc:  # noqa: BLE001 - CLI boundary redacts input
        print(json.dumps({"status": "failed", "reason": type(exc).__name__}))
        sys.exit(2)
