"""Owner-side records only. No network, telemetry, automatic approvals or default spend."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401

import hashlib
import html
import json
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager, closing
from datetime import datetime, timezone
from pathlib import Path

RULE_VERSION = "2026.12.15.1"


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fingerprint(value):
    return digest(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    )


def source_text(path):
    # Compare original code, retaining all three license lines in the distributed file.
    lines = path.read_text("utf8").splitlines(keepends=True)
    for i, line in enumerate(lines[:3]):
        if (
            line.startswith("# Daddy Dock licensed copy: ")
            and len(lines) > i + 2
            and lines[i + 1].startswith("# issued to ")
            and lines[i + 2].startswith("# daddydock-watermark: ")
        ):
            return "".join(lines[:i] + lines[i + 3 :])
    return "".join(lines)


def verify(root, spec):
    bad = []
    for name, expected in spec.items():
        path = Path(root) / name
        if (
            Path(name).name != name
            or path.is_symlink()
            or not path.is_file()
            or digest(source_text(path)) != expected
        ):
            bad.append(name)
    return sorted(bad)


def evidence(audit, source, zone, window=None, now=None):
    """Keep every old dataset intact. This projection only reads its scalar layer."""
    if not isinstance(audit.get("scalars"), dict) or not source:
        raise ValueError("Supply the audit scalars and their source")
    instant = datetime.fromtimestamp(
        time.time() if now is None else now, timezone.utc
    ).isoformat()
    run = secrets.token_hex(12)
    rows = []
    for key, raw in audit["scalars"].items():
        item = raw if isinstance(raw, dict) else {"value": raw}
        coverage = item.get(
            "coverage", "unavailable" if item.get("value") is None else "measured"
        )
        if coverage not in {
            "measured",
            "partial",
            "failed",
            "unavailable",
            "not_applicable",
        }:
            raise ValueError("Unsupported coverage")
        value = item.get("value") if coverage in {"measured", "partial"} else None
        if value is None and coverage == "measured":
            raise ValueError("A measured metric requires a value")
        rows.append(
            dict(
                evidence_id=fingerprint([run, key]),
                run_id=run,
                metric=key,
                input_kind="audit",
                source_ref=source,
                fetched_at=item.get("fetched_at", instant),
                timezone=zone,
                window=window,
                dimensions=item.get("dimensions", []),
                unit=item.get("unit"),
                coverage=coverage,
                value=value,
                reason=item.get("reason")
                or (coverage if coverage != "measured" else None),
            )
        )
    return rows


# Stable evidence IDs remain in the data contract. Translate only the visible grid.
_METRICS = {
    "baseline.checked": ("หน้าที่ตรวจก่อนแก้", "Pages checked before changes"),
    "baseline.pending": ("หน้าที่ยังไม่ได้ตรวจก่อนแก้", "Pages pending before changes"),
    "crawl.checked": ("หน้าที่ตรวจแล้ว", "Pages checked"),
    "crawl.pending": ("หน้าที่รอตรวจ", "Pages pending"),
    "agent_web.inspected": ("หน้าที่ตรวจปุ่มและช่องกรอกได้", "Pages assessed for controls"),
    "agent_web.skipped": ("หน้าที่ตรวจปุ่มและช่องกรอกไม่ได้", "Pages without assessable controls"),
    "agent_web.unnamed_controls": ("ปุ่มหรือลิงก์ที่ไม่มีชื่อ", "Buttons or links without names"),
    "agent_web.unlabelled_fields": ("ช่องกรอกที่ไม่มีป้ายกำกับ", "Fields without labels"),
    "agent_web.clickable_non_buttons": ("จุดที่คลิกได้แต่ไม่ได้ใช้ปุ่มหรือลิงก์", "Clickable elements without a button or link"),
    "agent_web.forms": ("ฟอร์มที่ระบุชื่อและคำอธิบายให้ AI ครบ", "Forms with a name and description for AI"),
    "agent_web.incomplete_forms": ("ฟอร์มที่ระบุข้อมูลให้ AI ไม่ครบ", "Forms missing details for AI"),
    "agent_web.inline_scripts": ("สคริปต์ที่อาจเปิดให้ AI ใช้เครื่องมือ", "Scripts that may offer tools to AI"),
    "compare.expected": ("หน้าที่เปลี่ยนตามแผน", "Pages changed as planned"),
    "compare.unexpected": ("หน้าที่เปลี่ยนนอกแผน", "Pages with unexpected changes"),
    "compare.unchanged": ("หน้าที่ไม่เปลี่ยน", "Unchanged pages"),
    "compare.unknown": ("หน้าที่ยังเปรียบเทียบไม่ได้", "Pages that could not be compared"),
    "gsc.clicks": ("ยอดคลิกจากผลค้นหาที่อ่านได้", "Clicks in search results reviewed"),
    "gsc.gap": ("ยอดคลิกที่ต่างจากยอดรวม", "Difference from total search clicks"),
    "page_plan.pairs": ("คู่คำค้นที่ใช้วางแผนหน้า", "Keyword pairs considered for page planning"),
    "page_plan.merge": ("คู่คำค้นที่แนะนำให้ใช้หน้าเดียวกัน", "Keyword pairs suited to one page"),
    "page_plan.review": ("คู่คำค้นที่ต้องตรวจเพิ่ม", "Keyword pairs needing review"),
    "overlap.pairs": ("คู่คำค้นที่เปรียบเทียบผลค้นหา", "Keyword pairs compared by search results"),
    "catalog.items": ("รายการสินค้า", "Products"),
    "funnel.rate_pct": ("อัตราทำรายการสำเร็จ (%)", "Completion rate (%)"),
    "funnel.orders": ("จำนวนคำสั่งซื้อ", "Orders"),
}
_COVERAGE = {
    "measured": ("ตรวจแล้ว", "Measured"),
    "partial": ("ข้อมูลบางส่วน", "Partial data"),
    "failed": ("ตรวจไม่สำเร็จ", "Check failed"),
    "unavailable": ("ไม่มีข้อมูล", "No data"),
    "not_applicable": ("ไม่เกี่ยวข้อง", "Not applicable"),
}
_UNITS = {
    "ms": ("มิลลิวินาที", "milliseconds"), "seconds": ("วินาที", "seconds"),
    "pages": ("หน้า", "pages"), "items": ("รายการ", "items"),
    "clicks": ("ครั้ง", "clicks"), "sessions": ("ครั้งที่เข้าชม", "sessions"),
    "percent": ("เปอร์เซ็นต์", "percent"), "THB": ("บาท", "THB"),
}


def display_rows(grid, lang):
    index = {"th": 0, "en": 1}[lang]
    output = []
    for key, value, unit, status, source in grid:
        title = _METRICS.get(key, (key, key))[index]
        if isinstance(source, str) and re.fullmatch("[0-9a-f]{64}", source):
            source = ("ชุดข้อมูล " if lang == "th" else "Data set ") + source[:12]
        output.append([title, value, _UNITS.get(unit, (unit, unit))[index],
                       _COVERAGE.get(status, (status, status))[index], source])
    return output


def render(rows, lang):
    labels = {
        "th": ("รายการ", "ค่า", "หน่วย", "สถานะ", "ที่มา"),
        "en": ("Metric", "Value", "Unit", "Coverage", "Source"),
    }

    def cells(values, tag):
        return (
            "<tr>"
            + "".join(
                f"<{tag}>" + html.escape(str(v) if v is not None else "-") + f"</{tag}>"
                for v in values
            )
            + "</tr>"
        )

    grid = [
        [r[k] for k in ("metric", "value", "unit", "coverage", "source_ref")]
        for r in rows
    ]
    body = "".join(cells(row, "td") for row in display_rows(grid, lang))
    notice = ""
    if any(str(row[0]).startswith("agent_web.") for row in grid):
        notice = ("ตรวจความพร้อมสำหรับ AI จาก HTML ที่ให้มา ยังไม่ได้ทดลองทำรายการจริง "
                  "ควรตั้งชื่อปุ่มและช่องกรอกให้ชัดเจน การไม่พบ WebMCP ไม่ทำให้เสียคะแนน"
                  if lang == "th" else "Local HTML only. Label controls and fields. "
                  "Agent actions have not been tested. WebMCP is optional.")
        notice = "<p>" + notice + "</p>"
        advice = {
            "unnamed_controls": ("ใส่ชื่อที่สื่อความหมายให้ปุ่มและลิงก์", "Name each control and link"),
            "unlabelled_fields": ("ใส่ป้ายกำกับช่องกรอกที่ผูกกับช่องนั้น", "Associate each input with its label"),
            "clickable_non_buttons": ("ใช้ปุ่มหรือลิงก์ที่กดด้วยแป้นพิมพ์ได้", "Use keyboard-operable buttons or links"),
            "incomplete_forms": ("ตรวจชื่อและคำอธิบายฟอร์ม WebMCP ที่ยังไม่ครบ", "Review incomplete WebMCP form declarations"),
        }
        for key, value, *_ in grid:
            label = advice.get(str(key).removeprefix("agent_web.")) if str(key).startswith("agent_web.") else None
            if label and type(value) is int and value > 0:
                notice += f"<p>{label[lang != 'th']} ({value})</p>"
    title = "หลักฐานการวัดผล" if lang == "th" else "Measurement evidence"
    header = cells(labels[lang], "th")
    doc = (
        f'<!DOCTYPE html><html lang="{lang}"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        f"<title>{title}</title><style>body{{margin:5%;font:16px/1.6 system-ui;color:#132e33}}"
        "table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:.7rem;border-bottom:1px solid #ccd}"
        "th{background:#123941;color:white}main{overflow:auto}@media print{main{overflow:visible}tr{break-inside:avoid}}"
        f"</style><h1>{title}</h1>{notice}<main><table><thead>{header}</thead><tbody>{body}</tbody></table></main></html>"
    )
    return {
        "card": {r["metric"]: r["value"] for r in rows},
        "html": doc,
        "rows": grid,
        "display_language": lang,
        "columns": list(labels[lang]),
        "evidence": rows,
        "digest": fingerprint(grid),
    }


def writable_state_dir(folder):
    """Never place operational databases at a client root or in its upload tree."""
    path = Path(folder).absolute()
    for part in (path, *path.parents):
        if part.is_symlink() or getattr(part, "is_junction", lambda: False)():
            raise ValueError("Workspace must use a plain directory")
    path = path.resolve(strict=True)
    for part in (path, *path.parents):
        if (part / "workspace-routing.json").is_file():
            relative = path.relative_to(part)
            if not relative.parts or relative.parts[0].casefold() != "work" or len(relative.parts) < 3:
                raise ValueError("Use the registered client work subdirectory for operational state")
            from client_workspace import WorkspaceError, route_novel_work
            try:
                route = route_novel_work(part, relative.parts[1], "/".join(relative.parts[2:]))
            except (WorkspaceError, OSError) as exc:
                raise ValueError("Unregistered workspace state directory") from exc
            if Path(route["directory"]).resolve(strict=True) != path:
                raise ValueError("Unexpected workspace destination")
            break
    return path


class Workspace:
    """The local directory, actor and host come from the caller, not a saved plan."""

    def __init__(self, root, team, site, host, actor):
        if not all(isinstance(s, str) and s.strip() for s in (team, site, host, actor)):
            raise ValueError("Explicit workspace, site, host and actor are required")
        self.root = writable_state_dir(root)
        self.team, self.site, self.host, self.actor = team, site, host, actor
        self.db = self.root / ".so-ledger.sqlite3"

    def scope(self):
        return dict(
            workspace=self.team, site=self.site, actor=self.actor, host=self.host
        )

    @contextmanager
    def transaction(self):
        if self.db.is_symlink():
            raise ValueError("Invalid ledger path")
        with closing(sqlite3.connect(self.db, timeout=15)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "CREATE TABLE IF NOT EXISTS approvals (id TEXT PRIMARY KEY, state TEXT, receipt TEXT)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS budget (bucket TEXT PRIMARY KEY, cap INTEGER NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS costs (bucket TEXT, request TEXT, amount INTEGER, actual INTEGER, PRIMARY KEY(bucket,request))"
            )
            yield db

    def bucket(self, provider):
        if not isinstance(provider, str) or not provider:
            raise ValueError("Unknown provider")
        return fingerprint(
            [
                self.team,
                self.site,
                provider,
                "USD",
                datetime.now(timezone.utc).strftime("%Y-%m"),
            ]
        )

    def set_limit(self, provider, cap_micros):
        if type(cap_micros) is not int or not 0 <= cap_micros < 2**60:
            raise ValueError("Explicit nonnegative USD micros required")
        with self.transaction() as db:
            db.execute(
                "INSERT OR REPLACE INTO budget VALUES (?,?)",
                (self.bucket(provider), cap_micros),
            )

    def reserve(self, provider, request_id, cost_micros):
        if (
            not isinstance(request_id, str)
            or not request_id
            or type(cost_micros) is not int
            or not 0 < cost_micros < 2**60
        ):
            raise ValueError("Missing price or request identifier")
        key = self.bucket(provider)
        with self.transaction() as db:
            limit = db.execute(
                "SELECT cap FROM budget WHERE bucket=?", (key,)
            ).fetchone()
            used = db.execute(
                "SELECT COALESCE(SUM(COALESCE(actual,amount)),0) FROM costs WHERE bucket=?",
                (key,),
            ).fetchone()[0]
            if not limit or used + cost_micros > limit[0]:
                raise ValueError("Local monthly limit exceeded or not configured")
            try:
                db.execute(
                    "INSERT INTO costs VALUES (?,?,?,NULL)",
                    (key, digest(request_id), cost_micros),
                )
            except sqlite3.IntegrityError:
                raise ValueError(
                    "Already reserved. Reconcile with the provider before retrying."
                ) from None
        return True

    def plan(self, action, target, operations, before, now=None):
        if not action or not target or not operations or not before:
            raise ValueError(
                "An explicit action, destination, prior state and operations are required"
            )
        stamp = int(time.time() if now is None else now)
        p = dict(
            **self.scope(),
            operation_id=secrets.token_hex(16),
            action=action,
            target=target,
            before_digest=fingerprint(before),
            operations=operations,
            created=stamp,
            expires=stamp + 900,
        )
        p["plan_hash"] = fingerprint(p)
        with self.transaction() as db:
            db.execute(
                "INSERT INTO approvals VALUES (?,'planned',NULL)", (p["plan_hash"],)
            )
        return p

    def _check(self, p, now, expiry=True):
        stamp = int(time.time() if now is None else now)
        expected = fingerprint({k: v for k, v in p.items() if k != "plan_hash"})
        if (
            p.get("plan_hash") != expected
            or any(p.get(k) != v for k, v in self.scope().items())
            or (expiry and not p["created"] <= stamp < p["expires"])
        ):
            raise ValueError("Changed, expired or foreign plan")
        return stamp

    def _transition(self, p, old, new, receipt=None):
        with self.transaction() as db:
            if (
                db.execute(
                    "UPDATE approvals SET state=?,receipt=? WHERE id=? AND state=?",
                    (new, json.dumps(receipt), p["plan_hash"], old),
                ).rowcount
                != 1
            ):
                raise ValueError("Unknown plan, approval missing or already used")

    def approve(self, p, typed_hash, now=None):
        self._check(p, now)
        if typed_hash != p["plan_hash"]:
            raise ValueError("Approval must name the exact hash")
        self._transition(p, "planned", "approved")

    def begin(self, p, current, now=None):
        self._check(p, now)
        if fingerprint(current) != p["before_digest"]:
            raise ValueError("Source changed. Create a new plan.")
        self._transition(p, "approved", "pending_readback")

    def finish(self, p, result, ref, now=None):
        stamp = self._check(p, now, expiry=False)
        if result not in {"accepted", "verified", "unknown", "failed"} or not ref:
            raise ValueError("Receipt requires a status and reference")
        receipt = dict(
            plan_hash=p["plan_hash"],
            operation_id=p["operation_id"],
            result=result,
            readback_ref=ref,
            recorded_at=stamp,
            verified_at=stamp if result == "verified" else None,
            recovery_ref="Check current state first. Any new action requires a new plan.",
        )
        self._transition(p, "pending_readback", result, receipt)
        return receipt
