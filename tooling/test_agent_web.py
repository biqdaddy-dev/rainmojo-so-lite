"""Synthetic owner-side web guidance, without any site, login or browser requests."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/rainmojo-so-lite/scripts"))
import so_work
import agent_readiness_lite as readiness

SITE = "https://tea.example/"
BODY = '<main><h1>Tea</h1><p>Find tea</p><p>Buy tea</p><div onclick="go()">Find</div><a href="/cart"><svg></svg></a><form toolname="find" tooldescription="private_sample"><input placeholder="Search"><button><svg></svg></button></form></main>'


class AgentWeb(unittest.TestCase):
    def test_signals(self):
        for source, expected in [
            (BODY, True), ("<form toolname='find'></form>", False),
            ("<p>document.modelContext</p>", False),
            ("<script>// document.modelContext.registerTool({})</script>", False),
            ("<script>const name='document.modelContext.registerTool({})'</script>", False),
            ("<script type='application/json'>document.modelContext.registerTool({})</script>", False),
            ("<template>" + BODY + "</template>", False),
            ("<script type='module'>navigator.modelContext?.registerTool({})</script>", True),
            ("<script>document.modelContext.provideContext({})</script>", True),
        ]:
            with self.subTest(source=source):
                self.assertIs(readiness.inspect_static(source, SITE)["webmcp_signal"], expected)

    def test_dispatch_and_export(self):
        self.assertEqual(so_work.route("agent readiness")["op"], "agent_web")
        self.assertEqual(so_work.route("AI Search")["op"], "ai_evidence")
        self.assertIn("agent_web", so_work.route("site audit + WebMCP")["tasks"])
        p = dict(op="pipeline", workspace_id="sample", site_id="demo", site=SITE, timezone="UTC",
                 tasks={"agent_web": {"pages": {SITE: BODY}}})
        with patch("socket.socket.connect", side_effect=AssertionError("network")):
            result = so_work.run(p)
        self.assertEqual(result["report"]["card"]["agent_web.forms"], 1)
        self.assertEqual(result["report"]["card"]["agent_web.unnamed_controls"], 2)
        self.assertIn("ยังไม่ได้ทดลอง", result["report"]["html"])
        self.assertNotIn("private_sample", json.dumps(result))
        self.assertNotIn("score", result["results"]["agent_web"])
        self.assertFalse(result["results"]["agent_web"]["tools_executed"])
        p["tasks"] = {"crawl":{"seeds":[SITE],"pages":{SITE: BODY}},"agent_web":{}}
        linked = so_work.run(p)
        self.assertEqual(linked["steps"][1]["uses"], ["crawl"])
        self.assertEqual(linked["report"]["card"]["agent_web.forms"],1)
        for invalid in ({"https://wrong.example/":BODY}, {SITE:{"html":BODY}}, {SITE:BODY,SITE+"#a":BODY}):
            with self.assertRaises(ValueError):
                so_work.run(dict(p,tasks={"agent_web":{"pages":invalid}}))
        empty = so_work.run(dict(p,tasks={"agent_web":{"pages":{SITE:"<html></html>"}}}))
        self.assertNotIn("report", empty)

    def test_audit_report(self):
        report = readiness.audit(html=BODY, render="off", scope="homepage_only")
        self.assertIn("WebMCP", readiness.format_md(report))
        if hasattr(readiness,"to_audit_rows"):
            scalars = readiness.to_audit_rows(report)["scalars"]
            self.assertIn("WebMCP",scalars["AXR_TOOLS_LABEL"])
            self.assertIn("1",scalars["AXR_TOOLS_LABEL"])
            self.assertEqual(scalars["AXR_TCR_LABEL"], "not run")



    def test_no_markup_required_for_a_webmcp_hint(self):
        raw = "<script>navigator.modelContext.registerTool({})</script>"
        p = dict(op="pipeline", workspace_id="demo", site_id="example", site=SITE,
                 timezone="UTC", tasks={"agent_web": {"pages": {SITE: raw}}})
        for mixed in (False, True):
            if mixed:
                p["tasks"]["agent_web"]["pages"][SITE+"other"] = "<button>OK</button>"
            r = so_work.run(p)
            self.assertEqual(r["status"], "partial")
            card = r["report"]["card"]
            self.assertEqual(card["agent_web.skipped"], 1)
            self.assertEqual(card["agent_web.inspected"], int(mixed))
            self.assertEqual(card["agent_web.inline_scripts"], 1)
            if not mixed:
                self.assertIsNone(card["agent_web.unnamed_controls"])
            self.assertFalse(r["results"]["agent_web"]["tools_executed"])

    def test_js_regular_expressions_not_tool_registrations(self):
        api = "navigator.modelContext.registerTool"
        samples = ["/"+api+"()/i", "const pattern = /"+api+"()/;",
                   r"let x = /[a/b]\/"+api+"()/g", "if (check) /"+api+"()/.test(v)",
                   "function f(){ return /*test*/ /"+api+"()/ }",
                   "const rules = [/"+api+"()/, /x/];", "const s = '"+api+"()';"]
        for code in samples:
            with self.subTest(code=code):
                signal = readiness.inspect_static("<script>"+code+"</script>", SITE)
                self.assertFalse(signal["webmcp_signal"])
        for code in ("a / "+api+"({}) / 2", "const x=/abc/; "+api+"({})",
                     "document /*hint*/ .modelContext?.provideContext({})"):
            self.assertTrue(readiness.inspect_static("<script>"+code+"</script>", SITE)["webmcp_signal"])

    def test_report_labels_and_evidence_are_separate(self):
        import so_contract
        import so_export
        for lang, label in (("th", "ช่องกรอกที่ไม่มีป้ายกำกับ"), ("en", "Fields without labels")):
            fields = {"agent_web.unlabelled_fields": 0, "crawl.checked": 1,
                      "agent_web.inline_scripts": None, "gsc.clicks": 9, "compare.unexpected": 2}
            rows = so_contract.evidence({"scalars": fields}, "0"*64, "UTC")
            r = so_contract.render(rows,lang)
            self.assertEqual(r["card"], fields)
            self.assertEqual(r["evidence"], rows)
            self.assertEqual(r["rows"][0][0], "agent_web.unlabelled_fields")
            self.assertIn(label, r["html"])
            for raw in [*fields, "0"*64, ">unavailable<", ">measured<"]:
                self.assertNotIn(raw, r["html"])
            self.assertEqual(so_export.validate(r)[1][0][0], label)
            with self.assertRaises(ValueError):
                so_export.validate(dict(r, html=r["html"].replace(label, "bad")))


if __name__ == "__main__":
    unittest.main()
