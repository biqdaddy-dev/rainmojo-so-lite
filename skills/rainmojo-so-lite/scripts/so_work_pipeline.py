"""Local handoffs only. All edges are fixed, never read paths from an upstream result."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401

from so_contract import fingerprint
from so_site_common import root, require
from so_site_search import property_contains

SKILLS = {
    "baseline": "technical-audit",
    "crawl": "technical-audit",
    "agent_web": "aiso-agent-readiness",
    "compare": "compare",
    "gsc": "seo-website-overview",
    "page_plan": "seo-keyword-clustering",
    "overlap": "seo-keyword-clustering",
    "catalog": "seo-content-audit",
    "funnel": "seo-experiment",
    "report": "report",
}
DEPS = {"compare": ("baseline", "crawl"), "page_plan": ("gsc",)}
LOCKED = {"op", "site", "workspace_id", "site_id", "before", "after", "gsc",
          "mode", "api_key", "token", "live", "approval", "credentials", "checkpoint"}


def aggregate(key, result):
    if key == "agent_web":
        return result["metrics"]
    if key in ("baseline", "crawl"):
        return {"checked": result["checked"], "pending": result["pending"]}
    if key == "compare":
        return result["counts"]
    if key == "gsc":
        return {"clicks": result["value"]["row_clicks"], "gap": result["value"]["click_gap"]}
    if key == "funnel":
        return {"rate_pct": result.get("rate_pct"), "orders": result.get("orders")}
    if key == "catalog":
        return {"items": len(result["rows"])}
    values = {"pairs": len(result["pairs"])}
    if key == "page_plan":
        for name, decision in (("merge", "same_page"), ("review", "review")):
            values[name] = sum(row["decision"] == decision for row in result["pairs"])
    return values


def pipeline(p, run, edition, space):
    require(p.get("mode", "file") == "file" and set(p) <= {
        "op", "tasks", "site", "site_id", "workspace_id", "timezone", "lang", "mode"
    }, "Only local inputs are permitted")
    binding = {key: p.get(key) for key in ("workspace_id", "site_id", "site", "timezone")}
    require(all(isinstance(v, str) and v.strip() for v in binding.values()), "Missing binding")
    site = root(p["site"])
    tasks = p.get("tasks")
    require(isinstance(tasks, dict) and tasks and set(tasks) <= set(SKILLS) - {"report"},
            "Unsupported task. Report is automatic.")
    require("baseline" not in tasks or "compare" in tasks, "Baseline needs comparison")
    for key, args in tasks.items():
        require(isinstance(args, dict) and not LOCKED.intersection(args), "Reserved input")
        require(all(dep in tasks for dep in DEPS.get(key, ())), "Missing upstream input")
    if "catalog" in tasks:
        require(isinstance(tasks["catalog"].get("store"), str) and tasks["catalog"]["store"].strip(),
                "An explicit store binding is required")
    for key, args in tasks.items():
        for bucket in ("rows", "events"):
            for row in args.get(bucket, []) or []:
                if isinstance(row, dict):
                    require(all(row.get(k, p[k]) == p[k] for k in ("workspace_id", "site_id")),
                            "Row outside the project")
    if "gsc" in tasks:
        prop = tasks["gsc"].get("property")
        require(isinstance(prop, str) and property_contains(prop, p["site"]), "Wrong property")
        if "page_plan" in tasks:
            require({"query", "page"} <= set(tasks["gsc"].get("dimensions", ())),
                    "Supply query and page dimensions")
    steps, results, scalars = [], {}, {}
    output = dict(status="measured", steps=steps, results=results, release_authorized=False,
                  live=False, scope=binding)
    suffix = "-lite" if edition == "lite" else ""
    for key, skill in SKILLS.items():
        if key not in tasks:
            continue
        deps = DEPS.get(key, ())
        args = dict(tasks[key], op="crawl" if key == "baseline" else key)
        if key in ("baseline", "crawl", "compare", "gsc", "page_plan", "overlap", "catalog"):
            args.update(workspace_id=p["workspace_id"], site_id=p["site_id"])
        if key == "page_plan":
            require("property" not in args or args["property"] == prop, "Wrong property")
        if key in ("baseline", "crawl", "compare"):
            args["site"] = site
        if key == "agent_web":
            args.update(workspace_id=binding["workspace_id"], site_id=binding["site_id"], site=site)
            if "pages" not in args:
                require("crawl" in results and tasks["crawl"].get("pages"), "Supply local HTML snapshots")
                deps = ("crawl",)
                args["pages"] = tasks["crawl"]["pages"]
        if key == "compare":
            args.update(before=results["baseline"], after=results["crawl"])
        if key == "page_plan":
            source = results["gsc"]
            args.update(property=prop, gsc=[
                dict(row, workspace_id=p["workspace_id"], site_id=p["site_id"],
                     property=prop, source_ref=source["evidence_id"])
                for row in source["value"]["rows"]
            ])
        result = run(args, space)
        state = result.get("status")
        if key == "page_plan" and results["gsc"]["status"] == "partial":
            result["source_limits"] = results["gsc"]["reasons"]
            if state == "measured":
                result["status"] = state = "partial"
        receipt = dict(op=key, skill=skill + suffix, status=state, uses=list(deps),
                       digest=fingerprint([binding, key, result]))
        steps.append(receipt)
        if state not in ("measured", "partial", "observed", "complete", "ok", "descriptive"):
            output.update(status="blocked", failed_step=key)
            return output
        if state == "partial":
            output["status"] = "partial"
            # A query export represents the visible rows only. It is never the property total.
            usable_subset = (key == "gsc" and result["value"]["click_gap"] == 0
                             and set(result["reasons"]) <= {"top_rows_only", "totals_not_reconciled"})
            if not usable_subset and any(key in DEPS.get(k, ()) for k in tasks):
                output.update(status="blocked", failed_step=key)
                return output
        results[key] = result
        for field, value in aggregate(key, result).items():
            coverage = "unavailable" if value is None else "partial" if state == "partial" else "measured"
            scalars[key + "." + field] = dict(value=value, coverage=coverage)
    report = run(dict(op="report", audit=dict(scalars=scalars), timezone=p["timezone"],
                      source=fingerprint(steps), lang=p.get("lang", "th")), space)
    steps.append(dict(op="report", skill="report" + suffix, uses=list(results),
                      status=output["status"], digest=report["digest"]))
    output["report"] = report
    return output
