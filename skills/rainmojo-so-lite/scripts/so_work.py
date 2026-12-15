"""Local SO work dispatcher. Project material comes from stdin or a local JSON file."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from so_build import EDITION, FILES, VERSION
from so_contract import RULE_VERSION, Workspace, evidence, render, verify

OUTCOMES = [
    ("ค้นหาเครื่องมือ", "find tools", "capabilities"),
    ("ความพร้อมเอเจนต์", "agent readiness", "agent_web"),
    ("ตรวจทั้งเว็บ", "site audit", "crawl"),
    ("แหล่งลิงก์", "backlinks", "link_review"),
    ("ตรวจ Bing", "IndexNow", "index_plan"),
    ("จัดกลุ่มคำค้น", "keyword clustering", "overlap"),
    ("เทียบคู่แข่ง", "competitor", "competitor"),
    ("ปรับเนื้อหา", "check content", "content_review"),
    ("วางบรีฟ", "content brief", "content_review"),
    ("ประเมินราคา", "estimate cost", "capabilities"),
    ("หลังแก้เว็บ", "change detection", "compare"),
    ("ตรวจสินค้า", "product audit", "catalog"),
    ("หาปัญหา", "remediation", "postcheck"),
    ("การถูกอ้างอิง", "AI Search", "ai_evidence"),
    ("ข้อมูล Google", "Google data", "gsc"),
    ("ตรวจหลายภาษา", "hreflang", "crawl"),
    ("ส่งมอบภาพ", "image brief", "content_review"),
    ("ตรวจไฟล์ภาพ", "image audit", "content_review"),
    ("ธุรกิจท้องถิ่น", "local business", "local_grid"),
    ("อันดับรอบสาขา", "map rank", "local_grid"),
    ("เจาะลึกทีละหน้า", "page audit", "screen"),
    ("กลยุทธ์ตามเป้าหมาย", "goal strategy", "page_plan"),
    ("พฤติกรรมเสริม", "web analytics", "web_analytics"),
    ("หน้าจำนวนมาก", "programmatic pages", "template_review"),
    ("เตรียมเผยแพร่", "publication draft", "wp_draft"),
    ("โครงสร้างข้อมูล", "structured data", "schema"),
    ("วิเคราะห์ Shopify", "Shopify review", "reconcile"),
    ("แผนผังเว็บ", "sitemap", "crawl"),
    ("หลังคลิก", "conversion funnel", "funnel"),
    ("ตรวจเชิงเทคนิค", "technical audit", "crawl"),
]
GOOGLE = "gsc inspect sitemaps ga4 bigquery psi crux crux_history ads youtube language compare_google join".split()
SITE = "crawl compare monitor overlap page_plan catalog reconcile competitor sync_plan simulate rollback_plan".split()
UX = "screen journey offer shop postcheck funnel trial blind prototype".split()
MORE = "link_review index_plan local_grid web_analytics content_review wp_draft ai_evidence template_review migration_review experiment_review".split()
FULL = "catalog_live crawl_live connection bing_read google_saved git_draft plan local".split()


def _delivery_dependencies():
    # The distribution dependency scanner visits static imports in all branches.
    import page_analyzer, scope_gate, robots_generator, sitemap_parser, so_ux_browser

    return (
        page_analyzer,
        scope_gate,
        robots_generator,
        sitemap_parser,

        so_ux_browser,
    )


def capabilities():
    return dict(
        edition=EDITION,
        version=VERSION,
        rules=RULE_VERSION,
        modes=["file", "api"] if EDITION == "full" else ["file"],
        operations=GOOGLE
        + SITE
        + UX
        + MORE
        + ["report", "schema", "route", "capabilities", "pipeline", "agent_web"]
        + (FULL if EDITION == "full" else []),
        wordpress="draft_only" if EDITION == "lite" else "approved_plan",
        budget="disabled unless locally configured",
        location="user",
        remote_analysis=False,
    )


def route(q):
    if not isinstance(q, str):
        raise ValueError("Text is required")
    if any(term in q.casefold() for term in ("webmcp", "modern web guidance", "ai-ready web", "เว็บพร้อมสำหรับ ai", "ตรวจเว็บสำหรับ ai", "เว็บสมัยใหม่", "ai agent readiness")):
        q += " agent readiness"
    matched = [(f"U{i:02d}", op) for i, (th, en, op) in enumerate(OUTCOMES, 1)
               if any(v.casefold() in q.casefold() for v in (th, en))]
    if len(matched) > 1:
        from so_work_pipeline import DEPS, SKILLS
        required = set()
        for _, op in matched:
            required.update([op, *DEPS.get(op, ())])
        extra = sorted(required - set(SKILLS))
        return dict(status="clarify" if extra else "suggested",
                    op="route" if extra else "pipeline", outcomes=[k for k, _ in matched],
                    tasks=[k for k in SKILLS if k in required], separate=extra,
                    requires="Local files for one site. Review external permissions separately.",
                    mode="file", live=False, edition=EDITION)
    for n, (th, en, op) in enumerate(OUTCOMES, 1):
        if (
            any(k.casefold() in q.casefold() for k in (th, en))
            or q.upper() == f"U{n:02d}"
        ):
            text = q.casefold()
            needs = []
            if op == "gsc" and any(word in text for word in ("api", "เชื่อม", "บัญชี", "ดึง")):
                needs.append("Google read access for the selected property and local quota")
            if op == "index_plan" and any(word in text for word in ("ส่ง", "submit", "push")):
                needs.append("verified site ownership, IndexNow key and approval for this URL list")
            if op in ("catalog", "reconcile") and any(word in text for word in ("เขียน", "ปรับ", "แก้", "sync", "update", "write")):
                needs.append("store write access, verified source and approved plan per field")
            if op == "wp_draft" and any(word in text for word in ("เผยแพร่", "publish")):
                needs.append("WordPress publish rights and approval for this draft")
            if needs and EDITION == "lite":
                needs.insert(0, "Full required for external operations. Lite is file and draft only")
            return dict(
                status="suggested",
                outcome=f"U{n:02d}",
                op=op,
                edition=EDITION,
                mode="file",
                requires=", ".join(needs) or "local evidence",
                fallback="local file for review only",
                external_request=bool(needs),
                live=False,
            )
    return dict(status="clarify", choices=[r[0] for r in OUTCOMES])


def run(p, space=None):
    if not isinstance(p, dict) or not isinstance(p.get("op"), str):
        raise ValueError("One local request is required")
    op = p["op"]
    if EDITION not in ("full", "lite") or op not in capabilities()["operations"]:
        raise ValueError("Unavailable in this edition")
    if EDITION == "lite" and p.get("mode", "file") != "file":
        raise ValueError("Use local files in Lite")
    if space is not None and (
        p.get("workspace_id", space.team) != space.team
        or p.get("site_id", space.site) != space.site
    ):
        raise ValueError("Different project")
    if op == "capabilities":
        return capabilities()
    if op == "route":
        return route(p["query"])
    if op == "pipeline":
        from so_work_pipeline import pipeline
        return pipeline(p, run, EDITION, space)
    if op == "agent_web":
        from agent_web import measure
        from agent_readiness_lite import inspect_static
        return measure(p, inspect_static)
    if op == "schema":
        import schema_validator

        return {"results": schema_validator.validate_document(p["jsonld"])}
    if op == "report":
        rows = evidence(p["audit"], p["source"], p["timezone"], p.get("window"))
        return render(rows, p.get("lang", "th"))
    if op == "plan" and space is not None:
        if p["action"] not in (
            "indexnow",
            "google_indexing",
            "bing_submit",
            "git_push",
            "git_pr",
            "experiment",
        ):
            raise ValueError("Use the dedicated approval path for this operation")
        return space.plan(p["action"], p["target"], p["operations"], p["before"])
    if op == "local":
        import so_local

        return so_local.run(p["request"])
    if op in GOOGLE or op in ("google_saved", "connection"):
        if op == "google_saved":
            import so_google_auth as adapter

            p = p["request"]
            if not space or (p.get("workspace_id"), p.get("site_id")) != (
                space.team,
                space.site,
            ):
                raise ValueError("Bind the saved account to this project")
        else:
            import so_google as adapter

            if op == "compare_google":
                p = dict(p, op="compare")
        return adapter.run(p, reserve=space.reserve if space else None)
    if op in SITE + ["crawl_live", "catalog_live"]:
        import so_site

        if space is not None:
            p = dict(p, workspace_id=space.team, site_id=space.site)
        return so_site.run(p)
    if op in UX:
        import so_ux

        return so_ux.run(p)
    if op in MORE + ["git_draft", "bing_read"]:
        import so_extend

        return so_extend.run(p)
    raise ValueError("Explicit workspace required")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("file", nargs="?", type=Path)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--workspace", type=Path)
    cli.add_argument("--team")
    cli.add_argument("--site")
    cli.add_argument("--host")
    cli.add_argument("--actor")
    cli.add_argument("--export", type=Path)
    actions = cli.add_mutually_exclusive_group()
    actions.add_argument("--set-limit", nargs=2, metavar=("PROVIDER", "USD_MICROS"))
    actions.add_argument("--approve")
    actions.add_argument("--submit-index", action="store_true")
    actions.add_argument("--plan-store", action="store_true")
    actions.add_argument("--submit-store", action="store_true")
    args = cli.parse_args()
    if args.check:
        bad = verify(ROOT, FILES)
        print(json.dumps(dict(capabilities(), missing_or_changed=bad)))
        return int(bool(bad))
    if verify(ROOT, FILES):
        sys.exit("Incomplete delivery. Run --check and restore the matching package.")
    space = (
        Workspace(args.workspace, args.team, args.site, args.host, args.actor)
        if args.workspace
        else None
    )
    if (
        args.set_limit
        or args.approve
        or args.submit_index
        or args.plan_store
        or args.submit_store
    ):
        if not space or EDITION != "full":
            raise ValueError("Requires bound full workspace")
    if args.set_limit:
        space.set_limit(args.set_limit[0], int(args.set_limit[1]))
        return 0
    raw = args.file.read_bytes() if args.file else sys.stdin.buffer.read(33554433)
    if len(raw) > 33554432:
        raise ValueError("Input exceeds 32 MiB")
    p = json.loads(raw.decode("utf-8-sig"))
    if args.approve:
        p = p.get("plan", p)
        space.approve(p, args.approve)
        result = {"approved": p["plan_hash"]}
    elif args.plan_store or args.submit_store:
        import so_store

        result = (
            so_store.prepare(p, space) if args.plan_store else so_store.submit(p, space)
        )
    elif args.submit_index:
        import so_extend_index

        result = so_extend_index.submit(p["plan"], p["current"], space)
    else:
        result = run(p, space)
    if args.export:
        if p.get("op") not in ("report", "pipeline") or args.export.exists():
            raise ValueError("Only a report can create a new export directory")
        import so_export

        payload = result.get("report") if p["op"] == "pipeline" else result
        if not payload:
            raise ValueError("No report generated")
        so_export.export(payload, args.export)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    if result.get("status") in ("unavailable", "failed", "blocked", "unknown"):
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OSError, ImportError):
        sys.exit(
            "Request incomplete. Check edition, file format, scope, approval and optional dependencies."
        )
