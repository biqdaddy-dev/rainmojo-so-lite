"""Read-only commerce evidence and deterministic in-memory simulations."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401


import csv
import io
import json
from collections import defaultdict
from copy import deepcopy
from decimal import Decimal
from html import escape

from so_site_common import digest, instant, require, table, urlkey, utc

KEY = ("store", "platform", "product", "variant", "location", "channel", "currency")

# Only these scalar inventory fields may leave a file or native export adapter.
CATALOG_FIELDS = frozenset(KEY) | {
    "sku",
    "unit",
    "tax",
    "stock",
    "stock_owner",
    "inventory_item",
    "availability",
    "price",
    "regular_price",
    "sale_price",
    "promo_start",
    "promo_end",
    "updated_at",
    "observed_at",
    "source_ref",
    "source_kind",
}


def identity(row):
    require(all(row.get(k) not in (None, "") for k in KEY), "incomplete inventory key")
    return tuple(str(row[k]) for k in KEY)


def number(value):
    amount = Decimal(str(value))
    require(amount.is_finite() and abs(amount) <= Decimal("1e15"), "invalid amount")
    return amount


def numeric(field, value):
    v = number(value)
    if field == "stock":
        require(v == int(v), "fractional stock")
        return int(v)
    require(v >= 0 and v.as_tuple().exponent >= -6, "invalid price")
    return format(v, "f")


def shopify_rows(context, variants):
    for v in variants:
        require(
            v.get("store", context.get("store")) == context.get("store"),
            "catalog store mismatch",
        )
        item = v.get("inventoryItem") or {}
        levels = (item.get("inventoryLevels") or {}).get("nodes") or [{}]
        for level in levels:
            stock = next(
                (
                    q["quantity"]
                    for q in level.get("quantities", [])
                    if q["name"] == "available"
                ),
                None,
            )
            if item.get("tracked") is False:
                stock = None
            regular = v.get("compareAtPrice")
            promo = regular and number(regular) > number(v["price"])
            yield dict(
                context,
                platform="shopify",
                product=v["product"]["id"],
                variant=v["id"],
                sku=v.get("sku"),
                inventory_item=item.get("id"),
                location=level.get("location", {}).get("id", "unknown"),
                price=v["price"],
                regular_price=regular if promo else v["price"],
                sale_price=v["price"] if promo else None,
                stock=stock,
                stock_owner="variant" if item.get("tracked") else "unknown",
                updated_at=v.get("updatedAt"),
                availability="unknown"
                if stock is None
                else "in_stock"
                if stock > 0
                else "backorder"
                if v.get("inventoryPolicy") == "CONTINUE"
                else "out_of_stock",
            )


def bulk_rows(context, data):
    records = [json.loads(line) for line in data.splitlines() if line.strip()]
    variants = {}
    parents = {}
    for r in records:
        if "/ProductVariant/" in r["id"]:
            r.setdefault("product", {"id": r.get("__parentId")})
            item = r.get("inventoryItem") or {}
            if item.get("id"):
                parents[item["id"]] = r
            variants[r["id"]] = r
    for r in records:
        if "/InventoryLevel/" in r["id"]:
            parent = r["__parentId"]
            v = parents.get(parent) or variants.get(parent)
            require(v is not None, "inventory parent missing")
            v["inventoryItem"].setdefault("inventoryLevels", {"nodes": []})[
                "nodes"
            ].append(r)
    require(variants, "missing bulk variants")
    return shopify_rows(context, variants.values())


def woo_rows(context, products):
    for product in products:
        require(
            product.get("store", context.get("store")) == context.get("store"),
            "catalog store mismatch",
        )
        variable = product["type"] == "variable"
        children = product.get("variant_rows", []) if variable else [product]
        require(
            not variable
            or set(product.get("variations", [])) == {v["id"] for v in children},
            "variation coverage",
        )
        for v in children:
            require(
                v.get("store", context.get("store")) == context.get("store"),
                "catalog store mismatch",
            )
            own = v.get("manage_stock") is True
            parent = variable and not own and product.get("manage_stock") is True
            status = v.get("stock_status")
            yield dict(
                context,
                platform="woocommerce",
                product=product["id"],
                variant=v["id"],
                sku=v.get("sku"),
                location="aggregate",
                price=v.get("price"),
                regular_price=v.get("regular_price"),
                sale_price=v.get("sale_price"),
                promo_end=(v.get("date_on_sale_to_gmt") or "") + "Z"
                if v.get("date_on_sale_to_gmt")
                else None,
                promo_start=(v.get("date_on_sale_from_gmt") or "") + "Z"
                if v.get("date_on_sale_from_gmt")
                else None,
                stock=v.get("stock_quantity")
                if own
                else product.get("stock_quantity")
                if parent
                else None,
                stock_owner="parent" if parent else "variant" if own else "unmanaged",
                updated_at=v.get("date_modified_gmt"),
                availability={
                    "instock": "in_stock",
                    "outofstock": "out_of_stock",
                    "onbackorder": "backorder",
                }.get(status, "unknown"),
            )


def catalog(p):
    fmt = p.get("format", "rows")
    context = p.get("context", {})
    stores = set()
    for scope in (p, context):
        if "store" in scope:
            require(
                isinstance(scope["store"], str) and scope["store"].strip(),
                "store required",
            )
            stores.add(scope["store"])
    require(len(stores) <= 1, "catalog store mismatch")
    if fmt == "shopify_jsonl":
        data = bulk_rows(context, p["data"])
    elif fmt == "shopify":
        data = shopify_rows(context, p["data"])
    elif fmt == "woocommerce":
        data = woo_rows(context, p["data"])
    else:
        require(fmt == "rows", "unknown export")
        data = table(p["rows"])
    now = instant(p.get("now", utc()))
    seen = set()
    rows = []
    skus = defaultdict(set)
    for raw in data:
        row = {k: v for k, v in raw.items() if k in CATALOG_FIELDS}
        require(
            all(v is None or isinstance(v, (str, float, int)) for v in row.values()),
            "expected scalar catalog fields",
        )
        key = identity(row)
        stores.add(key[0])
        require(len(stores) == 1, "catalog store mismatch")
        require(key not in seen, "duplicate inventory key")
        seen.add(key)
        row.update(zip(KEY, key))
        require(
            row.get("observed_at") and row.get("source_ref"),
            "missing inventory provenance",
        )
        instant(row["observed_at"])
        for fld in ("stock", "price", "regular_price", "sale_price"):
            row[fld] = None if row.get(fld) in (None, "") else numeric(fld, row[fld])
        if row.get("sku"):
            skus[key[0], row["sku"]].add(key[1:4])
        row["issues"] = [
            k
            for k in ("unit", "tax", "stock", "price")
            if row.get(k) in ("unknown", "", None)
        ]
        if row.get("sale_price") is not None:
            if row.get("promo_end") and instant(row["promo_end"]) <= now:
                row["issues"].append("expired_sale")
            if row.get("promo_start") and instant(row["promo_start"]) > now:
                row["issues"].append("future_sale")
        rows.append(row)
    return {
        "rows": rows,
        "ambiguous_skus": [list(k) for k, v in skus.items() if len(v) > 1],
        "status": "partial"
        if not rows or any(row["issues"] for row in rows)
        else "measured",
    }


def schema_rows(data):
    if isinstance(data, list):
        for d in data:
            yield from schema_rows(d)
    elif isinstance(data, dict):
        for k in ("@graph", "hasVariant"):
            if k in data:
                yield from schema_rows(data[k])
        if "offers" in data:
            offers = data["offers"]
            for o in offers if isinstance(offers, list) else [offers]:
                yield {
                    "sku": data.get("sku"),
                    "price": o.get("price"),
                    "currency": o.get("priceCurrency"),
                    "availability": {
                        "InStock": "in_stock",
                        "OutOfStock": "out_of_stock",
                        "BackOrder": "backorder",
                    }.get(str(o.get("availability")).split("/")[-1]),
                }


def reconcile(p):
    from bs4 import BeautifulSoup
    from so_site_crawl import extract

    rows = catalog(p)["rows"]
    index = {identity(r): r for r in rows}
    sources = {name: list(table(data)) for name, data in p.get("sources", {}).items()}
    page_checks = []
    for page in p.get("pages", []):
        url = urlkey(page["url"])
        fields, _ = extract(page["html"], url)
        page_checks.append(
            {
                "url": url,
                "canonical": fields["canonical"],
                "noindex": fields["robots"],
                "filtered": "?" in url,
                "category": page.get("category"),
                "canonical_matches": fields["canonical"]
                == [urlkey(page.get("expected_canonical", url))],
            }
        )
        if page.get("category"):
            continue
        soup = BeautifulSoup(page["html"], "html.parser")
        for node in soup.select("[data-sku]"):
            price = node.select_one("[itemprop=price]")
            sources.setdefault("storefront", []).append(
                {
                    "sku": node["data-sku"],
                    "price": price.get_text(strip=True) if price else None,
                    "currency": node.get("data-currency"),
                    "source_ref": url,
                }
            )
        for record in schema_rows(fields["schema"]):
            sources.setdefault("jsonld", []).append(dict(record, source_ref=url))
    diffs = []
    for name, data in sources.items():
        matched = set()
        for record in table(data):
            candidates = (
                [identity(record)]
                if all(record.get(k) not in (None, "") for k in KEY)
                else [
                    k
                    for k, row in index.items()
                    if record.get("sku")
                    and row.get("sku") == record["sku"]
                    and all(
                        str(record[key]) == row[key]
                        for key in ("store", "platform", "product", "variant", "location", "channel")
                        if record.get(key)
                    )
                ]
            )
            ref = record.get("source_ref", name)
            # A location-free offer can describe a single variant across warehouses.
            # Only compare common price attributes. Never pool inventory quantities.
            if len(candidates) > 1 and len({k[:4] + k[5:] for k in candidates}) == 1:
                common = ("price", "regular_price", "sale_price", "currency", "unit", "tax")
                fields = [f for f in common if record.get(f) is not None]

                def comparable(key, field):
                    value = index[key].get(field)
                    if field in ("price", "regular_price", "sale_price") and value not in (None, ""):
                        return number(value)
                    return value

                if fields and all(len({comparable(k, f) for k in candidates}) == 1 for f in fields):
                    matched.update(candidates)
                    if any(record.get(f) is not None for f in ("stock", "availability")):
                        diffs.append({"source": name, "source_ref": ref, "field": "ambiguous",
                                      "reason": "location_required", "sku": record["sku"]})
                    record = {f: record[f] for f in fields}
                    candidates = [min(candidates)]
            if len(candidates) != 1 or candidates[0] not in index:
                diffs.append(
                    {
                        "source": name,
                        "source_ref": ref,
                        "field": "ambiguous" if len(candidates) > 1 else "unmatched",
                        "sku": record.get("sku"),
                    }
                )
                continue
            key = candidates[0]
            matched.add(key)
            row = index[key]
            for field in (
                "price",
                "stock",
                "currency",
                "availability",
                "tax",
                "unit",
                "sale_price",
                "regular_price",
            ):
                if field not in record:
                    continue
                a, b = row.get(field), record[field]
                if a == b and a is not None:
                    continue
                if (
                    field in ("price", "stock", "sale_price", "regular_price")
                    and a not in (None, "")
                    and b not in (None, "")
                    and number(a) == number(b)
                ):
                    continue
                diffs.append(
                    {
                        "source": name,
                        "source_ref": ref,
                        "key": list(key),
                        "field": field,
                        "catalog": a,
                        "observed": b,
                        "reason": "unknown" if a is None or b is None else "mismatch",
                    }
                )
        for key in sorted(set(index) - matched):
            diffs.append({"source": name, "key": list(key), "field": "missing"})
    return {
        "status": "measured" if sources else "unavailable",
        "differences": diffs,
        "page_checks": page_checks,
    }


def competitor(p):
    now = instant(p.get("now", utc()))
    observations = []
    channels = defaultdict(set)
    proposals = []
    for row in table(p["rows"]):
        require(
            row["source_ref"]
            and row.get("match")
            and row["channel"] in ("organic", "shopping", "amazon", "storefront"),
            "missing source or channel",
        )
        age = now - instant(row["observed_at"])
        reason = None
        if age < 0 or age > int(p.get("max_age", 86400)):
            reason = "stale"
        elif (
            not row.get("unit")
            or not row.get("currency")
            or row.get("tax") != "included"
            or any(row.get(k) in ("", None) for k in ("price", "quantity", "shipping"))
        ):
            reason = "missing_terms"
        elif (
            number(row["quantity"]) <= 0
            or min(number(row["price"]), number(row["shipping"])) < 0
        ):
            reason = "invalid_terms"
        amount = (
            None
            if reason
            else format(
                (number(row["price"]) + number(row["shipping"]))
                / number(row["quantity"]),
                ".2f",
            )
        )
        facts = {
            k: row.get(k)
            for k in (
                "store",
                "match",
                "channel",
                "price",
                "quantity",
                "unit",
                "currency",
                "shipping",
                "tax",
                "terms",
                "observed_at",
                "source_ref",
                "url",
                "rank",
                "asin",
            )
        }
        facts.update(
            unit_price=amount,
            reason=reason,
            source_kind="competitor" if row["store"] != p["store"] else "observation",
            comparable_group=[
                row["match"],
                row.get("unit"),
                row.get("currency"),
                row.get("terms"),
            ],
        )
        facts["evidence"] = {
            k: row.get("refs", {}).get(k, row["source_ref"]) for k in facts
        }
        observations.append(facts)
        if reason != "stale":
            channels[row["match"], row["channel"]].add(row["store"])
        if (
            not reason
            and row["store"] == p["store"]
            and row.get("visible") is True
            and row.get("url")
            and row.get("name")
        ):
            proposals.append(
                {
                    "@context": "https://schema.org",
                    "@type": "Product",
                    "name": row["name"],
                    "offers": {
                        "@type": "Offer",
                        "price": str(row["price"]),
                        "priceCurrency": row["currency"],
                        "url": urlkey(row["url"]),
                    },
                }
            )
    gaps = [
        {
            "match": k[0],
            "channel": k[1],
            "observed": sorted(v),
            "reason": "owner_not_observed_in_sample",
        }
        for k, v in channels.items()
        if p["store"] not in v
    ]
    fields = [
        "match",
        "store",
        "channel",
        "unit_price",
        "currency",
        "unit",
        "terms",
        "observed_at",
        "source_ref",
        "reason",
    ]
    buf = io.StringIO()
    writer = csv.writer(buf)
    html = "<table>"
    for cells in [fields] + [
        ["" if item[f] is None else str(item[f]) for f in fields]
        for item in observations
    ]:
        writer.writerow(
            [
                "'" + c if c.lstrip().startswith(("=", "+", "-", "@")) else c
                for c in cells
            ]
        )
        html += "<tr>" + "".join("<td>" + escape(c) + "</td>" for c in cells) + "</tr>"
    return {
        "observations": observations,
        "gaps": gaps,
        "proposal_only": True,
        "jsonld": proposals,
        "html": html + "</table>",
        "csv": buf.getvalue(),
    }


# No mutating transport exists. A hash binds the dry run to one review, not a credential.
def seal(p, ops, held, rollback_of=None):
    require(
        all(p[k] for k in ("actor", "workspace_id", "store"))
        and instant(p["expires_at"]) > instant(p["now"]),
        "plan scope or expiry",
    )
    plan = {
        "actor": p["actor"],
        "workspace_id": p["workspace_id"],
        "store": p["store"],
        "issued": p["now"],
        "expires_at": p["expires_at"],
        "simulation_only": True,
        "operations": ops,
        "held": held,
        "rollback_of": rollback_of,
    }
    return dict(plan, plan_hash=digest(plan))


def indexed(rows, store):
    indexed_rows = {identity(row): row for row in rows}
    require(
        len(indexed_rows) == len(rows)
        and all(k[0] == store for k in indexed_rows)
        and len({k[1] for k in indexed_rows}) <= 1,
        "store mismatch or duplicate",
    )
    return indexed_rows


def operation(row, field, value, ref, observed, reason, limit, source=None):
    op = {
        "key": list(identity(row)),
        "field": field,
        "before": row[field],
        "before_digest": digest(row),
        "proposed": value,
        "source_ref": ref,
        "observed_at": observed,
        "reason": reason,
        "limit": limit,
    }
    if source is not None:
        for k in ("promo_start", "promo_end"):
            if source.get(k):
                op[k] = source[k]
    return dict(op, id=digest(op))


def promotion_active(source, now):
    return (
        not source.get("promo_start") or instant(source["promo_start"]) <= now
    ) and (not source.get("promo_end") or now < instant(source["promo_end"]))


def sync_plan(p):
    rows = indexed(table(p["rows"]), p["store"])
    candidates = defaultdict(list)
    held = []
    now = instant(p["now"])
    for change in table(p["changes"]):
        key = identity(change)
        for field in ("stock", "price"):
            if field in p["authority"] and change.get(field) is not None:
                candidates[key, field].append(change)
    ops = []
    for (key, field), changes in candidates.items():
        change = changes[0]
        row = rows.get(key)
        ref = change.get("source_ref")
        reason = None
        if len(changes) != 1:
            reason = "conflicting_sources"
        elif (
            not row
            or row.get(field) is None
            or key[1] not in ("shopify", "woocommerce")
        ):
            reason = "unknown_target"
        elif (
            not ref
            or ref != p["authority"][field]
            or change.get("source_kind") not in ("warehouse", "erp", "approved_file")
        ):
            reason = "unapproved_source"
        elif any(
            not row.get(k) or row[k] == "unknown" or row[k] != change.get(k)
            for k in ("tax", "unit")
        ):
            reason = "terms"
        elif field == "stock" and (
            row.get("stock_owner") != "variant" or key[4] == "unknown"
        ):
            reason = "stock_ownership"
        elif any(
            not x.get("observed_at")
            or not 0 <= now - instant(x["observed_at"]) <= int(p.get("max_age", 3600))
            for x in [row, change]
        ):
            reason = "stale"
        elif not promotion_active(change, now) or (
            field == "price" and not promotion_active(row, now)
        ):
            reason = "promotion_window"
        else:
            value = numeric(field, change[field])
            delta = abs(number(value) - number(row[field]))
            if delta == 0:
                continue
            if number(value) < 0 or delta > number(p["limits"][field]):
                reason = "limit"
            else:
                ops.append(
                    operation(
                        row,
                        field,
                        value,
                        ref,
                        change["observed_at"],
                        "approved " + field,
                        p["limits"][field],
                        source=change,
                    )
                )
        if reason:
            held.append({"key": list(key), "field": field, "reason": reason})
    # A variant price is shared between warehouse positions. Ambiguous
    # per-location writes must go through a single reviewed pricing record.
    groups = defaultdict(list)
    for op in ops:
        if op["field"] == "price":
            k = op["key"]
            groups[tuple(k[:4] + k[5:])].append(op)
    conflicts = {
        op["id"] for items in groups.values() if len(items) > 1 for op in items
    }
    for op in ops:
        if op["id"] in conflicts:
            held.append(
                {"key": op["key"], "field": "price", "reason": "shared_variant_price"}
            )
    return seal(p, [op for op in ops if op["id"] not in conflicts], held)


def verify(p):
    plan = p["plan"]
    require(
        plan["simulation_only"]
        and p["approval"]
        == plan["plan_hash"]
        == digest({k: v for k, v in plan.items() if k != "plan_hash"}),
        "plan changed",
    )
    require(
        all(plan[k] == p[k] for k in ("workspace_id", "actor", "store")),
        "scope mismatch",
    )
    return plan


def simulate(p):
    plan = verify(p)
    require(
        instant(plan["issued"]) <= instant(p["now"]) < instant(plan["expires_at"]),
        "expired plan",
    )
    rows = deepcopy(table(p["current"]))
    index = indexed(rows, p["store"])
    prior = p.get("prior")
    if prior:
        require(prior["plan_hash"] == plan["plan_hash"], "different review")
        return dict(prior, rows=rows, replayed=True, attempts=0)
    receipts = []
    versions = {k: digest(row) for k, row in index.items()}
    attempts = 0
    for op in plan["operations"]:
        key = tuple(op["key"])
        oid = op["id"]
        field = op["field"]
        row = index.get(key)
        expected = op["proposed"]
        if not row or versions[key] != op["before_digest"]:
            result = "stale"
        elif field == "stock" and row.get("stock_owner") != "variant":
            result = "stock_ownership"
        elif not promotion_active(op, instant(p["now"])) or (
            field == "price" and not promotion_active(row, instant(p["now"]))
        ):
            result = "promotion_window"
        elif p.get("conditional") is not True:
            result = "supervised_only"
        elif oid in p.get("fail", []):
            result = "failed"
            attempts += 1
        else:
            attempts += 1
            row[field] = expected
            result = "verified" if row.get(field) == expected else "mismatch"
            if oid in p.get("readback_unavailable", []):
                result = "unknown"
        receipts.append(
            {
                "id": oid,
                "key": list(key),
                "result": result,
                "field": field,
                "before": op["before"],
                "proposed": expected,
                "verified_at": p["now"],
                "current": row.get(field) if row and result != "unknown" else None,
                "ack_lost": oid in p.get("lost_ack", []),
            }
        )
    for receipt in receipts:
        if receipt["result"] == "verified":
            receipt["readback_ref"] = digest(index[tuple(receipt["key"])])
    ok = (
        receipts
        and all(r["result"] == "verified" for r in receipts)
        and not plan["held"]
    )
    return {
        "simulation_only": True,
        "plan_hash": plan["plan_hash"],
        "rows": rows,
        "receipts": receipts,
        "attempts": attempts,
        "status": "verified" if ok else "partial",
    }


def rollback_plan(p):
    plan = verify(p)
    prior = p["prior"]
    require(plan["plan_hash"] == prior["plan_hash"], "receipt mismatch")
    index = indexed(table(p["current"]), p["store"])
    ops = []
    held = []
    receipts = {r["id"]: r for r in prior["receipts"]}
    for op in plan["operations"]:
        receipt = receipts[op["id"]]
        if receipt["result"] != "verified":
            continue
        row = index.get(tuple(op["key"]))
        if (
            not row
            or digest(row) != receipt["readback_ref"]
            or row[op["field"]] != op["proposed"]
        ):
            held.append({"key": op["key"], "reason": "changed_since_readback"})
        else:
            ops.append(
                operation(
                    row,
                    op["field"],
                    op["before"],
                    receipt["readback_ref"],
                    receipt["verified_at"],
                    "rollback",
                    op["limit"],
                )
            )
    return seal(p, ops, held, plan["plan_hash"])
