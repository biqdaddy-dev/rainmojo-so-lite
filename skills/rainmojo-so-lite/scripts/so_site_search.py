"""Search result evidence, independent of the existing semantic clustering rules."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401


import itertools
import re
from collections import defaultdict
from urllib.parse import unquote, urlsplit

from so_site_common import require, table, urlkey

CONTEXT = (
    "engine",
    "country",
    "location",
    "language",
    "device",
    "date",
    "type",
    "depth",
)


def overlap(p):
    results = defaultdict(lambda: defaultdict(list))
    for row in table(p["rows"]):
        context = tuple(str(row.get(k) or "") for k in CONTEXT)
        results[row["query"]][context].append(row)
    require(
        len(results) <= 500 or p.get("pairs"),
        "provide explicit pairs for large datasets",
    )
    selected = p.get("pairs") or itertools.combinations(sorted(results), 2)
    pairs = []
    for a, b in selected:
        left, right = results[a], results[b]
        for ctx in sorted(set(left) | set(right)) or [("",) * len(CONTEXT)]:
            context = dict(zip(CONTEXT, ctx))
            item = {
                "queries": [a, b],
                "context": context,
                "reason": None,
                "jaccard": None,
                "shared": [],
                "sources": [],
            }
            pairs.append(item)
            if not all(
                v for k, v in context.items() if k not in ("country", "location")
            ) or not any(ctx[1:3]):
                item["reason"] = "missing_context"
                continue
            if ctx not in left or ctx not in right:
                item["reason"] = "different_context"
                continue
            depth = int(context["depth"])
            urls = []
            ranks = []
            kinds = []
            for group in (left[ctx], right[ctx]):
                seen = set()
                positions = {}
                types = set()
                for row in group:
                    try:
                        rank = int(row["rank"])
                        require(
                            1 <= rank <= depth and row.get("source_ref"),
                            "missing rank or source",
                        )
                        url = urlkey(row["url"])
                        if rank in positions and positions[rank] != url:
                            item["reason"] = "conflicting_rank"
                        positions[rank] = url
                        seen.add(url)
                        if row.get("page_type"):
                            types.add(row["page_type"])
                    except (ValueError, TypeError, KeyError):
                        item["reason"] = "missing_evidence"
                ranks.append(positions)
                urls.append(seen)
                kinds.append(types)
            x, y = urls
            domains = [{urlsplit(url).hostname for url in group} for group in urls]
            item.update(
                sources=sorted(
                    {
                        r["source_ref"]
                        for r in left[ctx] + right[ctx]
                        if r.get("source_ref")
                    }
                ),
                shared=sorted(x & y),
                unique=[sorted(x - y), sorted(y - x)],
                counts=[len(x), len(y)],
                shared_domains=sorted(domains[0] & domains[1]),
                shared_types=sorted(kinds[0] & kinds[1]),
                type_conflict=bool(all(kinds) and not kinds[0] & kinds[1]),
                ranks=[sorted([[k, v] for k, v in pos.items()]) for pos in ranks],
            )
            if not item["reason"]:
                if min(len(x), len(y)) < max(3, int(p.get("minimum", 5))) or any(
                    len(pos) < depth for pos in ranks
                ):
                    item["reason"] = "shallow"
                else:
                    item["jaccard"] = len(x & y) / len(x | y)
    return {
        "pairs": pairs,
        "status": "partial"
        if not pairs or any(x["reason"] for x in pairs)
        else "measured",
    }


def property_contains(prop, page):
    """A GSC domain covers subdomains. A URL-prefix property keeps its path."""
    parsed = urlsplit(page)
    if prop.startswith("sc-domain:"):
        domain = prop.removeprefix("sc-domain:").lower().encode("idna").decode()
        return bool(
            domain
            and (parsed.hostname == domain or parsed.hostname.endswith("." + domain))
        )
    prefix = urlsplit(urlkey(prop))
    if (prefix.scheme, prefix.netloc) != (parsed.scheme, parsed.netloc) or prefix.query:
        return False
    for path in (prefix.path, parsed.path):
        if re.search(r"%(?:25|2f|5c)", path, re.IGNORECASE) or set(
            unquote(path).split("/")
        ) & {
            ".",
            "..",
        }:
            return False
    return parsed.path.startswith(prefix.path)


def page_plan(p):
    scope = ("workspace_id", "site_id", "property")
    require(
        all(
            k not in row or row[k] == p.get(k)
            for row in table(p["rows"])
            for k in scope
        ),
        "search export scope mismatch",
    )
    data = overlap(p)
    gsc = defaultdict(lambda: defaultdict(set))
    rejected = set()
    for row in table(p.get("gsc", [])):
        query = row["query"]
        if not all(
            isinstance(p.get(k), str) and p[k].strip() and p[k] == row.get(k)
            for k in scope
        ):
            rejected.add(query)
            continue
        try:
            page = urlkey(row["page"])
            if not property_contains(p["property"], page):
                rejected.add(query)
                continue
        except (KeyError, ValueError):
            rejected.add(query)
            continue
        if row.get("source_ref") and int(row.get("clicks", 0)) > 0:
            gsc[query][page].add(row["source_ref"])
    intent = p.get("intent", {})
    topics = p.get("topics", {})
    edges = []
    for item in data["pairs"]:
        a, b = item["queries"]
        item.update(
            decision="review",
            topic=[topics.get(a), topics.get(b)],
            intent=[intent.get(a), intent.get(b)],
        )
        if a in rejected or b in rejected:
            item.update(
                reason="gsc_scope_mismatch",
                landing_pages=[{}, {}],
                multiple_landing_pages=[False, False],
            )
            data["status"] = "partial"
            continue
        pages = [
            {
                page: sorted(refs - set(item["sources"]))
                for page, refs in gsc[q].items()
                if refs - set(item["sources"])
            }
            for q in [a, b]
        ]
        item["landing_pages"] = pages
        item["multiple_landing_pages"] = [len(group) > 1 for group in pages]
        if (
            item["reason"]
            or item["context"]["type"].lower() != "organic"
            or not all(item["intent"])
            or not all(pages)
        ):
            continue
        common = set(pages[0]) & set(pages[1])
        if intent[a] != intent[b]:
            item["decision"] = "separate_intents"
        elif item["type_conflict"] or any(item["multiple_landing_pages"]):
            continue
        elif common and item["jaccard"] >= 0.6:
            item.update(decision="same_page", target=min(common))
        elif not common and item["jaccard"] <= 0.2:
            item["decision"] = "separate_pages"
        if (
            item["decision"].startswith("separate")
            and all(len(x) == 1 for x in pages)
            and not common
        ):
            edges.append([next(iter(x)) for x in pages])
    # Never infer A-C from a chain A-B-C. Every edge refers to one examined pair.
    nodes = sorted({page for edge in edges for page in edge})
    matrix = [[int([u, v] in edges or [v, u] in edges) for v in nodes] for u in nodes]
    graph = ["graph LR"] + [
        f"  n{nodes.index(u)} --- n{nodes.index(v)}" for u, v in edges
    ]
    return dict(
        data,
        proposal_only=True,
        nodes=nodes,
        link_matrix=matrix,
        diagram="\n".join(graph),
        preserve="existing intent and landing pages pending review",
        recheck="Compare organic URLs and GSC query-page clicks on the same scope.",
    )
