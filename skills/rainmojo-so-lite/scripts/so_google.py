"""Direct Google read adapters and offline equivalents. See reference/so-google.md."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401


import csv
import hashlib
import io
import itertools
import json
import math
import re
from contextvars import ContextVar
from datetime import date, datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

LIMIT = 32 * 1024 * 1024
_lease = ContextVar("so_google_lease", default=None)


def _token():
    credential = _lease.get()
    return credential() if credential is not None else os.environ.get("SO_GOOGLE_TOKEN")


class Missing(Exception):
    """Only constant public reasons, never exception text or provider bodies."""


def require(ok, reason="invalid_input"):
    if not ok:
        raise Missing(reason)


def canonical(x):
    return json.dumps(
        x, sort_keys=True, allow_nan=False, separators=(",", ":"), ensure_ascii=False
    )


def digest(x):
    return hashlib.sha256(canonical(x).encode()).hexdigest()


def required(p, keys):
    out = {}
    for k in keys.split():
        require(isinstance(p.get(k), str) and p[k].strip() and len(p[k]) <= 4096)
        out[k] = p[k]
    return out


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Session:
    def __init__(self, p, reserve):
        self.scope = required(p, "workspace_id site_id op")
        if "account" in p:
            self.scope.update(required(p, "account"))
        self.notes = []
        self.live = False  # Lite accepts local exports only
        require(self.live or p.get("mode", "file") == "file")
        self.reserve = reserve
        self.calls = 0
        self.meta = {}
        if self.live:
            self.profile = os.environ.get("SO_GOOGLE_BINDING", "{}")
            self.binding = json.loads(self.profile)
            self.bind(p, "workspace_id site_id account")
            require(
                self.binding.get("enabled") is True
                and isinstance(self.binding.get("ops"), list)
                and p["op"] in self.binding["ops"],
                "not_authorized",
            )
            self.token = _token()
            require(self.token, "connect_account")
            identity = self.call("openidconnect.googleapis.com/v1/userinfo")
            require(identity.get("sub") == p["account"], "wrong_account")

    def bind(self, p, keys):
        fields = required(p, keys)
        if self.live:
            require(
                all(self.binding.get(k) == v for k, v in fields.items()),
                "binding_mismatch",
            )
        self.scope.update(fields)

    def charge(self, p, cost):
        require(self.calls < min(self.binding.get("quota", 0), 50), "quota")
        request_id = required(p, "request_id")["request_id"]
        require(re.fullmatch(r"[A-Za-z0-9._-]{1,64}", request_id))
        require(self.reserve and type(cost) is int and cost > 0, "budget_required")
        try:
            allowed = self.reserve(p["op"], request_id, cost)
        except ValueError:
            allowed = False
        require(allowed is True, "budget_denied")
        self.meta["reserved_micros"] = cost

    def call(self, path, body=None, key=False, ads=False):
        require(
            self.live
            and os.environ.get("SO_GOOGLE_BINDING") == self.profile
            and _token() == self.token,
            "revoked",
        )
        require(self.calls < min(self.binding.get("quota", 0), 50), "quota")
        self.calls += 1
        headers = {"Content-Type": "application/json"}
        if key:
            require(os.environ.get("SO_GOOGLE_KEY"), "api_key_required")
            headers["X-Goog-Api-Key"] = os.environ["SO_GOOGLE_KEY"]
        else:
            headers["Authorization"] = "Bearer " + self.token
        if ads:
            require(os.environ.get("SO_GOOGLE_DEVELOPER_TOKEN"), "ads_not_configured")
            headers["developer-token"] = os.environ["SO_GOOGLE_DEVELOPER_TOKEN"]
        req = Request(
            "https://" + path,
            canonical(body).encode() if body is not None else None,
            headers,
        )
        with build_opener(Direct()).open(req, timeout=30) as response:
            data = response.read(LIMIT + 1)
        require(len(data) <= LIMIT, "size_limit")
        res = json.loads(data)
        require(isinstance(res, dict) and "error" not in res, "provider_error")
        return res


def connection(s, p):
    require(s.live, "connect_account")
    return {"identity_verified": True}


OPS = {"connection": connection}


def run(payload, *, reserve=None):
    """Read a single scoped report. Billable reads require an external atomic reservation."""
    try:
        require(isinstance(payload, dict) and len(canonical(payload).encode()) <= LIMIT)
        require(
            not {
                "sql",
                "query",
                "token",
                "access_token",
                "refresh_token",
                "client_secret",
                "developer_token",
                "api_key",
                "credentials",
                "authorization",
            }
            & {k.lower() for k in payload}
        )
        s = Session(payload, reserve)
        value = OPS[payload["op"]](s, payload)
        result = {
            "scope": s.scope,
            "value": value,
            "status": "partial" if s.notes else "measured",
            "reasons": sorted(set(s.notes)),
            "input_kind": "api" if s.live else "file",
            "meta": s.meta,
            "calls": s.calls,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "evidence_id": digest([s.scope, value]),
        }
        if s.live:
            encoded = canonical(result)
            require(s.token not in encoded, "private_result")
            for name in (
                "SO_GOOGLE_TOKEN",
                "SO_GOOGLE_KEY",
                "SO_GOOGLE_DEVELOPER_TOKEN",
            ):
                secret = os.environ.get(name)
                require(not secret or secret not in encoded, "private_result")
        return result
    except Missing as e:
        reason = str(e)
    except HTTPError as e:
        reason = {
            401: "revoked",
            403: "permission_or_quota",
            404: "not_found",
            429: "quota",
        }.get(e.code, "provider_error")
    except OSError:
        reason = "connection_error"
    except (
        KeyError,
        TypeError,
        ValueError,
        IndexError,
        AttributeError,
        OverflowError,
        RecursionError,
        csv.Error,
    ):
        reason = "invalid_input"
    return {"status": "unavailable", "value": None, "reasons": [reason]}


def file_rows(p):
    if "csv" in p:
        require("rows" not in p)
        reader = csv.DictReader(io.StringIO(p["csv"].lstrip("\ufeff")), strict=True)
        require(
            reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames)
        )
        rows = list(reader)
    else:
        rows = p["rows"]
    require(isinstance(rows, list) and len(rows) <= 250000)
    for row in rows:
        require(isinstance(row, dict) and None not in row)
        extra = {"youtube": ("channel", "country"), "ads": ("customer", "geo", "language"),
                 "ga4": ("origin",)}.get(p["op"], ())
        for label in extra:
            if label in row:
                require(row[label] == p.get(label), "mixed_scope")
        if p["op"] in ("ads", "youtube"):
            for k in ("start", "end"):
                if k in row:
                    require(row[k] == p[k], "mixed_scope")
            if "date" in row:
                day = date.fromisoformat(row["date"]).isoformat()
                require(p["start"] <= day <= p["end"], "outside_window")
        if p["op"] == "ga4":
            for label in ("hostName", "hostname", "host"):
                if label in row:
                    require(str(row[label]).casefold() == checked_url(p["origin"]).hostname, "mixed_scope")
        if p["op"] == "gsc":
            continue  # GSC validates both detail and total against resolved defaults.
        for key in (
            "workspace_id",
            "site_id",
            "property",
            "stream",
            "account",
            "timezone",
            "platform",
        ):
            if key in row:
                require(row[key] == p.get(key), "mixed_scope")
    return rows


def window(s, p, tz=None):
    if tz:
        require(p.get("timezone", tz) == tz, "timezone_mismatch")
    else:
        tz = required(p, "timezone")["timezone"]
    begin, end = map(date.fromisoformat, (p["start"], p["end"]))
    require(
        begin.isoformat() == p["start"]
        and end.isoformat() == p["end"]
        and 0 <= (end - begin).days <= 730
    )
    s.scope.update(start=p["start"], end=p["end"], timezone=tz)
    return {
        (begin + timedelta(days=n)).isoformat() for n in range((end - begin).days + 1)
    }


def number(x, integer=True):
    require(not isinstance(x, bool))
    if integer:
        require(
            isinstance(x, (int, float, str))
            and (not isinstance(x, float) or x.is_integer())
        )
        n = int(x)
    else:
        n = float(x)
    require(math.isfinite(n) and n >= 0)
    return n


def checked_url(url, site=None):
    require(not re.search(r"[\x00-\x20\\#]", url))
    u = urlsplit(url)
    require(u.scheme in ("http", "https") and u.hostname and u.username is None)
    if site:
        if site.startswith("sc-domain:"):
            d = site[10:].lower()
            require(u.hostname == d or u.hostname.endswith("." + d), "outside_property")
        else:
            a = urlsplit(site)
            require(
                not re.search(
                    r"\\|(?:^|/)\.{1,2}(?:/|$)|%[0-9a-fA-F]{2}", unquote(u.path)
                ),
                "unsafe_path",
            )
            require(
                (a.scheme, a.netloc) == (u.scheme, u.netloc)
                and (u.path or "/").startswith(a.path or "/"),
                "outside_property",
            )
    return u


def site_path(s, p):
    s.bind(p, "property")
    prop = p["property"]
    if prop.startswith("sc-domain:"):
        require(re.fullmatch(r"sc-domain:[\w.-]+", prop))
    else:
        require(not checked_url(prop).query)
    return "www.googleapis.com/webmasters/v3/sites/" + quote(prop, safe="")


def _gsc_check(session, record, grouped=None):
    """Reject conflicting scope labels and preserve uncertainty for unlabelled exports."""
    require(isinstance(record, dict))
    scope = session.scope
    for key in (
        "workspace_id",
        "site_id",
        "property",
        "stream",
        "account",
        "timezone",
        "platform",
        "type",
        "scope",
        "start",
        "end",
        "total_aggregation",
    ):
        if key in record:
            require(record[key] == scope.get(key), "mixed_scope")
    aggregation = scope["total_aggregation" if grouped is None else "aggregation"]
    require(
        record.get("aggregation", aggregation) == aggregation, "aggregation_mismatch"
    )
    declared = record.get("filters", {})
    filters = scope["filters"]
    require(
        isinstance(declared, dict) and set(declared) <= set(filters), "filter_mismatch"
    )
    for name, expected in filters.items():
        values = [
            part[name] for part in (record, grouped or {}, declared) if name in part
        ]
        if not values and not session.live:
            session.notes.append("filter_unverified")
        for observed in values:
            if name in ("country", "device"):
                require(
                    isinstance(observed, str)
                    and observed.casefold() == expected.casefold(),
                    "filter_mismatch",
                )
            else:
                require(observed == expected, "filter_mismatch")


def gsc(s, p):
    days = window(s, p, "America/Los_Angeles")
    typ = p.get("type", "web")
    social = typ == "social"
    if social:
        require(not s.live, "file_only")
        s.bind(p, "property platform")
    else:
        path = site_path(s, p) + "/searchAnalytics/query"
    scope = p.get("scope", "overall")
    require(
        typ
        in (
            "web",
            "webMultimodal",
            "discover",
            "googleNews",
            "image",
            "news",
            "video",
            "social",
        )
    )
    ai = scope == "generativeAi"
    require(
        scope == "overall"
        or (
            ai
            and typ in ("web", "webMultimodal", "discover")
            and p["start"] >= "2026-05-18"
        ),
        "unsupported_scope",
    )
    dims = p.get("dimensions", ["date"])
    allowed = {"country", "date", "page"}
    if not social:
        allowed.add("device")
    if not ai and typ in ("web", "image", "news", "video"):
        allowed.add("query")
    require(
        isinstance(dims, list)
        and len(dims) == len(set(dims))
        and dims
        and set(dims) <= allowed,
        "unsupported_dimension",
    )
    filters = p.get("filters", {})
    require(isinstance(filters, dict) and set(filters) <= allowed - {"date"})
    body = {
        "startDate": p["start"],
        "endDate": p["end"],
        "type": typ,
        "scope": scope,
        "aggregationType": "auto",
    }
    if filters:
        f = []
        for k, v in sorted(filters.items()):
            require(isinstance(v, str) and 0 < len(v) <= 4096)
            if k == "page" and not social:
                checked_url(v, p["property"])
            f.append({"dimension": k, "operator": "equals", "expression": v})
        body["dimensionFilterGroups"] = [{"groupType": "and", "filters": f}]
    page = "page" in dims or "page" in filters or typ in ("discover", "googleNews")
    detail = "social" if social else ("byPage" if page else "byProperty")
    agg = (
        "byPage"
        if "page" in filters
        else (
            "byProperty"
            if detail == "byPage" and typ not in ("discover", "googleNews")
            else detail
        )
    )
    s.scope.update(
        type=typ,
        scope=scope,
        dimensions=dims,
        filters=filters,
        aggregation=detail,
        total_aggregation=agg,
    )
    if s.live:
        totals = s.call(path, body)
        require(
            totals.get("responseAggregationType", agg) == agg, "aggregation_mismatch"
        )
        total = next(iter(totals.get("rows", [])), None)
        rows = []
        while True:
            response = s.call(
                path, dict(body, dimensions=dims, rowLimit=25000, startRow=len(rows))
            )
            require(
                response.get("responseAggregationType", detail) == detail,
                "aggregation_mismatch",
            )
            batch = response.get("rows", [])
            require(len(batch) <= 25000)
            rows.extend(batch)
            if len(batch) < 25000:
                break
            if len(rows) >= 250000:
                s.notes.append("row_limit")
                break
    else:
        rows = file_rows(p)
        total = p.get("total")
    require(rows or total, "no_data")
    if total is not None:
        _gsc_check(s, total)

    def metrics(row):
        data = {
            "clicks": number(row["clicks"]),
            "impressions": number(row["impressions"]),
        }
        if (
            "position" in row
            and not ai
            and typ not in ("discover", "googleNews", "social")
        ):
            data["position"] = number(row["position"], False)
        if "ctr" in row:
            data["ctr"] = number(row["ctr"], False)
        return data

    indexed = {}
    for row in rows:
        keys = row["keys"] if "keys" in row else [row[k] for k in dims]
        require(
            isinstance(keys, list)
            and len(keys) == len(dims)
            and all(isinstance(x, str) for x in keys)
        )
        item = dict(zip(dims, keys), **metrics(row))
        _gsc_check(s, row, item)
        if "date" in item:
            require(item["date"] in days, "outside_window")
        if "page" in item and not social:
            checked_url(item["page"], p["property"])
        require(tuple(keys) not in indexed, "duplicate_keys")
        indexed[tuple(keys)] = item
    if "date" not in dims:
        missing = None
        s.notes.append("day_coverage_unknown")
    else:
        missing = sorted(days - {v["date"] for v in indexed.values()})
        if missing:
            s.notes.append("days_without_rows")
    total = metrics(total) if total else None
    summed = sum(x["clicks"] for x in indexed.values()) if indexed else None
    gap = total["clicks"] - summed if total and summed is not None else None
    if gap != 0 or detail != agg:
        s.notes.append("totals_not_reconciled")
    if not social and ("query" in dims or "page" in dims):
        s.notes.append("top_rows_only")
    return {
        "rows": [indexed[k] for k in sorted(indexed)],
        "row_count": len(indexed),
        "total": total,
        "row_clicks": summed,
        "click_gap": gap,
        "missing_days": missing,
        "subset_of_overall": ai,
    }


OPS["gsc"] = gsc


def search_resource(s, p):
    path = site_path(s, p)
    if p["op"] == "inspect":
        checked_url(p["url"], p["property"])
        s.scope["url"] = p["url"]
        raw = (
            s.call(
                "searchconsole.googleapis.com/v1/urlInspection/index:inspect",
                {"siteUrl": p["property"], "inspectionUrl": p["url"]},
            )
            if s.live
            else p["raw"]
        )
        data = raw["inspectionResult"]["indexStatusResult"]
        require(data.get("verdict"), "no_verdict")
        return {
            k: data[k]
            for k in (
                "verdict",
                "coverageState",
                "indexingState",
                "lastCrawlTime",
                "pageFetchState",
                "googleCanonical",
                "userCanonical",
                "robotsTxtState",
            )
            if k in data
        }
    raw = s.call(path + "/sitemaps") if s.live else p["raw"]
    rows = []
    for row in raw.get("sitemap", []):
        checked_url(row["path"])
        info = {
            k: row[k]
            for k in (
                "path",
                "lastSubmitted",
                "lastDownloaded",
                "isPending",
                "isSitemapsIndex",
                "type",
            )
            if k in row
        }
        for k in ("errors", "warnings"):
            if k in row:
                info[k] = number(row[k])
        rows.append(info)
    return {"rows": rows, "row_count": len(rows)}


METRICS = {
    "sessions": "session",
    "totalUsers": "user",
    "eventCount": "event",
    "keyEvents": "key_event",
}


def traffic(s, p):
    days = window(s, p)
    s.bind(p, "property stream origin timezone")
    u = checked_url(p["origin"])
    require(
        not u.query and not u.path and p["stream"].isdigit() and p["property"].isdigit()
    )
    dims = ["date", "landingPage"]
    s.scope.update(dimensions=dims)
    if s.live:
        path = (
            "analyticsdata.googleapis.com/v1beta/properties/"
            + p["property"]
            + ":runReport"
        )
        rows = []
        while True:
            data = s.call(
                path,
                {
                    "dimensions": [{"name": k} for k in dims],
                    "metrics": [{"name": k} for k in METRICS],
                    "dateRanges": [{"startDate": p["start"], "endDate": p["end"]}],
                    "dimensionFilter": {
                        "andGroup": {
                            "expressions": [
                                {"filter": {"fieldName": field,
                                            "stringFilter": {"matchType": "EXACT", "value": value}}}
                                for field, value in (("streamId", p["stream"]), ("hostName", u.hostname))
                            ]
                        }
                    },
                    "orderBys": [{"dimension": {"dimensionName": k}} for k in dims],
                    "offset": str(len(rows)),
                    "limit": "25000",
                    "returnPropertyQuota": True,
                },
            )
            meta = data.get("metadata", {})
            require(meta.get("timeZone") == p["timezone"], "timezone_mismatch")
            if any(
                meta.get(k)
                for k in (
                    "subjectToThresholding",
                    "samplingMetadatas",
                    "dataLossFromOtherRow",
                )
            ):
                s.notes.append("threshold_or_sampling")
            quota = data.get("propertyQuota", {})
            s.meta["remaining"] = {k: v.get("remaining", 0) for k, v in quota.items()}
            batch = data.get("rows", [])
            for item in batch:
                values = [
                    v["value"] for v in item["dimensionValues"] + item["metricValues"]
                ]
                require(len(values) == 6)
                rows.append(dict(zip(dims + list(METRICS), values)))
            if len(rows) == data.get("rowCount", 0):
                break
            if (
                not batch
                or len(rows) >= 250000
                or not quota
                or any(
                    v <= 0
                    for k, v in s.meta["remaining"].items()
                    if k.startswith("tokens")
                )
            ):
                s.notes.append("incomplete_page")
                break
    else:
        rows = file_rows(p)
    require(rows, "no_data")
    s.scope["host_verified"] = s.live or all(
        any(row.get(label) for label in ("hostName", "hostname", "host")) for row in rows
    )
    if not s.scope["host_verified"]:
        s.notes.append("unverified_host")
    index = {}
    for row in rows:
        date_text = row["date"]
        if re.fullmatch(r"[0-9]{8}", date_text):
            date_text = f"{date_text[:4]}-{date_text[4:6]}-{date_text[6:]}"
        day = date.fromisoformat(date_text).isoformat()
        require(day in days, "outside_window")
        path = row["landingPage"]
        key = day, path
        require(key not in index, "duplicate_keys")
        if path.startswith("/") and not path.startswith("//"):
            checked_url(p["origin"] + path, p["origin"])
        else:
            s.notes.append("unmatched_landing")
        index[key] = dict(
            date=day,
            landingPage=path,
            **{k: number(row[k], k != "keyEvents") for k in METRICS},
        )
    missing = sorted(days - {d for d, path in index})
    if missing:
        s.notes.append("days_without_rows")
    return {
        "rows": [index[k] for k in sorted(index)],
        "units": dict(METRICS),
        "row_count": len(index),
        "missing_days": missing,
    }


OPS.update(inspect=search_resource, sitemaps=search_resource, ga4=traffic)


def warehouse(s, p):
    days = window(s, p)
    s.bind(p, "view timezone")
    require(
        re.fullmatch(
            r"[a-z][a-z0-9-]{4,28}[a-z0-9]\.[A-Za-z0-9_]+\.[A-Za-z0-9_]+", p["view"]
        )
    )
    s.scope["dimensions"] = ["date", "page"]
    if s.live:
        b = s.binding
        project = b["billing_project"]
        require(re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", project))
        limit = number(b["max_bytes"])
        require(limit > 0, "byte_limit")
        path = "bigquery.googleapis.com/bigquery/v2/projects/" + project + "/queries"
        body = {
            "location": b["location"],
            "useLegacySql": False,
            "parameterMode": "NAMED",
            "maxResults": 25000,
            "query": f"SELECT report_date, page, clicks, impressions FROM `{p['view']}`"
            + " WHERE site_id = @site_id AND report_date BETWEEN @start AND @end ORDER BY report_date, page",
            "queryParameters": [
                {
                    "name": k,
                    "parameterType": {"type": t},
                    "parameterValue": {"value": p[k]},
                }
                for k, t in [("site_id", "STRING"), ("start", "DATE"), ("end", "DATE")]
            ],
        }
        dry = s.call(path, dict(body, dryRun=True))
        require(not dry.get("errors"), "estimate_failed")
        estimate = number(dry["totalBytesProcessed"])
        require(estimate <= limit, "byte_limit")
        s.meta.update(estimated_bytes=estimate, max_bytes=limit)
        if p.get("execute") is not True:
            s.scope["dry_run"] = True
            return {"estimated_bytes": estimate}
        rate = number(b["micros_per_tib"])
        s.charge(p, (rate * limit + 2**40 - 1) // 2**40)
        data = s.call(
            path,
            dict(
                body,
                maximumBytesBilled=str(limit),
                requestId=digest([s.scope, p["request_id"]])[:36],
            ),
        )
        require(data.get("jobComplete") and not data.get("errors"), "job_unconfirmed")
        rows = [
            dict(
                zip(
                    ["date", "page", "clicks", "impressions"],
                    [x["v"] for x in row["f"]],
                )
            )
            for row in data.get("rows", [])
        ]
        if data.get("pageToken") or len(rows) != number(data["totalRows"]):
            s.notes.append("incomplete_page")
    else:
        rows = file_rows(p)
    require(rows, "no_data")
    result = {}
    for r in rows:
        key = r["date"], r["page"]
        require(key not in result and key[0] in days, "duplicate_or_outside_window")
        checked_url(key[1])
        result[key] = {
            "date": key[0],
            "page": key[1],
            "clicks": number(r["clicks"]),
            "impressions": number(r["impressions"]),
        }
    missing = sorted(days - {k[0] for k in result})
    if missing:
        s.notes.append("days_without_rows")
    return {
        "rows": [result[k] for k in sorted(result)],
        "missing_days": missing,
        "row_count": len(result),
    }


def perf(s, p):
    s.bind(p, "origin")
    origin = checked_url(p["origin"])
    require(not origin.path and not origin.query)
    device = p["device"]
    require(device in ("PHONE", "DESKTOP"))
    level = "url" if p.get("url") else "origin"
    if level == "url":
        checked_url(p["url"], p["origin"])
    target = p[level]
    s.scope.update(level=level, target=target, device=device)
    if p["op"] == "psi":
        require(level == "url")
        strategy = "mobile" if device == "PHONE" else "desktop"
        path = "www.googleapis.com/pagespeedonline/v5/runPagespeed?" + urlencode(
            {"url": target, "strategy": strategy}
        )
        data = s.call(path, key=True) if s.live else p["raw"]
        lh = data["lighthouseResult"]
        require(
            not lh.get("runtimeError")
            and lh["requestedUrl"] == target
            and lh["configSettings"]["formFactor"] == strategy,
            "lab_mismatch",
        )
        audits = lh["audits"]
        parts = {}
        for name in ("lcp-breakdown-insight", "largest-contentful-paint-element"):
            for table in audits.get(name, {}).get("details", {}).get("items", []):
                for row in table.get("items", [table]):
                    label = row.get("subpart") or row.get("phase") or row.get("label")
                    ms = row.get("duration", row.get("timing"))
                    if label and ms is not None:
                        parts[label] = number(ms, False)
        if not parts:
            s.notes.append("breakdown_missing")
        return {
            "source": "lab",
            "measured_at": lh["fetchTime"],
            "final_url": lh.get("finalDisplayedUrl", lh.get("finalUrl")),
            "lcp_ms": number(audits["largest-contentful-paint"]["numericValue"], False),
            "parts_ms": parts,
        }
    history = p["op"] == "crux_history"
    route = "queryHistoryRecord" if history else "queryRecord"
    body = {level: target, "formFactor": device}
    data = (
        s.call("chromeuxreport.googleapis.com/v1/records:" + route, body, key=True)
        if s.live
        else p["raw"]
    )
    require(data.get("record"), "no_field_data")
    r = data["record"]
    require(
        r["key"].get(level) == target and r["key"]["formFactor"] == device,
        "field_scope_mismatch",
    )

    def iso(d):
        return date(d["year"], d["month"], d["day"]).isoformat()

    periods = r["collectionPeriods"] if history else [r["collectionPeriod"]]
    results = []
    for i, period in enumerate(periods):
        start, end = iso(period["firstDate"]), iso(period["lastDate"])
        require(start <= end)
        values = {}
        for k, v in r["metrics"].items():
            seq = (
                v.get("percentilesTimeseries", {}).get("p75s", [])
                if history
                else [v.get("percentiles", {}).get("p75")]
            )
            if seq:
                val = seq[i] if i < len(seq) else None
                if val is None or val == "NaN":
                    s.notes.append("missing_p75")
                else:
                    values[k] = number(val, False)
        if not values:
            s.notes.append("no_period_data")
        results.append({"start": start, "end": end, "p75": values})
    require(any(x["p75"] for x in results), "no_field_data")
    results.sort(key=lambda x: x["start"])
    return {
        "source": "field",
        "periods": results,
        "overlap": any(a["end"] >= b["start"] for a, b in itertools.pairwise(results)),
    }


OPS.update(bigquery=warehouse, psi=perf, crux=perf, crux_history=perf)


MONTHS = [
    "JANUARY",
    "FEBRUARY",
    "MARCH",
    "APRIL",
    "MAY",
    "JUNE",
    "JULY",
    "AUGUST",
    "SEPTEMBER",
    "OCTOBER",
    "NOVEMBER",
    "DECEMBER",
]


def ads(s, p):
    days = window(s, p, "account_month")
    s.bind(p, "customer")
    s.scope.update(required(p, "geo language"))
    require(
        re.fullmatch(r"\d{10}", p["customer"])
        and p["geo"].isdigit()
        and p["language"].isdigit()
    )
    require(
        p["start"].endswith("-01")
        and (date.fromisoformat(p["end"]) + timedelta(days=1)).day == 1,
        "use_whole_months",
    )
    expected = {d[:7] for d in days}
    keywords = p["keywords"]
    require(
        isinstance(keywords, list)
        and 1 <= len(keywords) <= 1000
        and all(isinstance(k, str) and 0 < len(k) <= 80 for k in keywords)
    )
    s.scope["keywords"] = sorted(set(keywords))
    if s.live:

        def ym(k):
            d = date.fromisoformat(p[k])
            return {"year": str(d.year), "month": MONTHS[d.month - 1]}

        body = {
            "keywords": keywords,
            "language": "languageConstants/" + p["language"],
            "geoTargetConstants": ["geoTargetConstants/" + p["geo"]],
            "keywordPlanNetwork": "GOOGLE_SEARCH",
            "historicalMetricsOptions": {
                "yearMonthRange": {"start": ym("start"), "end": ym("end")}
            },
        }
        path = (
            "googleads.googleapis.com/v26/customers/"
            + p["customer"]
            + ":generateKeywordHistoricalMetrics"
        )
        response = s.call(path, body, ads=True)
        rows = []
        for r in response.get("results", []):
            metrics = r.get("keywordMetrics", {})
            months = {
                f"{x['year']}-{1 + MONTHS.index(x['month']):02d}": x.get(
                    "monthlySearches"
                )
                for x in metrics.get("monthlySearchVolumes", [])
            }
            rows.append(
                {
                    "keyword": r["text"],
                    "average": metrics.get("avgMonthlySearches"),
                    "months": months,
                }
            )
    else:
        rows = file_rows(p)
    require(rows, "no_keyword_data")
    output = []
    for r in rows:
        item = required(r, "keyword")
        for k in ("average", "low", "high"):
            item[k] = number(r[k]) if r.get(k) not in (None, "") else None
        lo, hi = item["low"], item["high"]
        require(
            (lo is None and hi is None)
            or (lo is not None and hi is not None and lo <= hi)
        )
        months = r.get("months", {})
        require(set(months) <= expected, "outside_window")
        item["months"] = {
            k: number(v) if v is not None else None for k, v in months.items()
        }
        if set(months) != expected or None in months.values():
            s.notes.append("months_unconfirmed")
        if item["average"] is None and lo is None:
            s.notes.append("average_unavailable")
        output.append(item)
    missing = sorted(set(keywords) - {r["keyword"] for r in output})
    if missing:
        s.notes.append("unmatched_or_grouped_variants")
    return {
        "rows": sorted(output, key=lambda x: x["keyword"]),
        "row_count": len(output),
        "unmatched": missing,
        "unit": "estimated_monthly_searches",
    }


def youtube(s, p):
    window(s, p, "America/Los_Angeles")
    s.bind(p, "channel")
    require(
        re.fullmatch(r"UC[\w-]+", p["channel"])
        and re.fullmatch("[A-Z]{2}", p["country"])
    )
    s.scope.update(country=p["country"], dimensions=["video"])
    if s.live:
        params = {
            "ids": "channel==" + p["channel"],
            "startDate": p["start"],
            "endDate": p["end"],
            "dimensions": "video",
            "metrics": "views,estimatedMinutesWatched",
            "sort": "-views",
            "filters": "country==" + p["country"],
            "maxResults": 200,
        }
        report = s.call(
            "youtubeanalytics.googleapis.com/v2/reports?" + urlencode(params)
        )
        rows = [
            {"video": v, "views": n, "minutes": m} for v, n, m in report.get("rows", [])
        ]
    else:
        rows = file_rows(p)
    require(rows, "no_video_data")
    output = {}
    for row in rows:
        video = required(row, "video")["video"]
        require(video not in output, "duplicate_keys")
        output[video] = {
            "video": video,
            "views": number(row["views"]),
            "minutes": number(row["minutes"], False),
        }
    s.notes.append("top_videos_only")
    return {"rows": [output[k] for k in sorted(output)], "row_count": len(output)}


def language(s, p):
    txt = required(p, "text")["text"]
    s.scope["text_digest"] = digest(txt)
    result = {
        "thai_chars": len(re.findall("[\u0e01-\u0e5b]", txt)),
        "characters": len(txt),
    }
    if s.live:
        s.charge(p, len(txt) * number(s.binding["micros_per_char"]))
        data = s.call(
            "translation.googleapis.com/language/translate/v2/detect", {"q": txt}
        )
    else:
        data = p.get("raw")
    if data is not None:
        lang = data["data"]["detections"][0][0]["language"]
        require(re.fullmatch(r"[a-zA-Z-]{2,20}", lang), "no_language")
        result["language"] = lang
    else:
        s.notes.append("script_counts_only")
    return result


def pair(s, p):
    require(not s.live)
    a, b = p["left"], p["right"]
    for report in (a, b):
        require(report["status"] in ("measured", "partial"))
        require(
            all(p[k] == report["scope"][k] for k in ("workspace_id", "site_id")),
            "binding_mismatch",
        )
        require(
            report["evidence_id"] == digest([report["scope"], report["value"]]),
            "changed_report",
        )
        if report["status"] == "partial":
            s.notes.append("partial_input")
    x, y = a["scope"], b["scope"]
    s.scope.update(left=a["evidence_id"], right=b["evidence_id"])
    if p["op"] == "compare":
        require(x == y, "scope_mismatch")
        return {
            "equal": a["value"] == b["value"],
            "coverage_equal": a["reasons"] == b["reasons"],
        }
    require(
        x["op"] == "gsc"
        and y["op"] == "ga4"
        and set(x["dimensions"]) == {"date", "page"}
        and y["dimensions"] == ["date", "landingPage"]
        and x["type"] == "web"
        and x["scope"] == "overall"
        and not x["filters"],
        "grain_mismatch",
    )
    require(
        all(x.get(k) == y.get(k) for k in ("start", "end", "timezone", "account")),
        "scope_mismatch",
    )

    require(y.get("host_verified") is True, "unverified_host")

    def unique(rows, key):
        result = {}
        for r in rows:
            k = key(r)
            require(k not in result, "ambiguous_join")
            result[k] = r
        return result

    left = unique(a["value"]["rows"], lambda r: (r["date"], r["page"]))
    right = unique(
        b["value"]["rows"], lambda r: (r["date"], y["origin"] + r["landingPage"])
    )
    if left.keys() != right.keys():
        s.notes.append("unmatched_rows")
    return {
        "matched": [
            {"gsc": left[k], "ga4": right[k]}
            for k in sorted(left.keys() & right.keys())
        ],
        "gsc_only": [left[k] for k in sorted(left.keys() - right.keys())],
        "ga4_only": [right[k] for k in sorted(right.keys() - left.keys())],
        "attribution": False,
    }


OPS.update(ads=ads, youtube=youtube, language=language, compare=pair, join=pair)

if __name__ == "__main__":
    try:
        raw = sys.stdin.buffer.read(LIMIT + 1)
        output = run(json.loads(raw)) if len(raw) <= LIMIT else run(None)
    except (ValueError, RecursionError):
        output = run(None)
    sys.stdout.buffer.write((canonical(output) + "\n").encode())
    sys.exit(2 if output["status"] == "unavailable" else 0)
