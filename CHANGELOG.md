# Changelog

## 2.12.0 (2026-12-18)

### สิ่งที่ผู้ใช้จะเห็น

- ก่อนสร้างหน้าหลายสาขาหรือหลายรุ่น ระบบบอกว่าหน้าไหนควรมีหน้าเอง ควรรวม หรือควรเป็นแค่ตัวกรอง
- รายงานตรวจเนื้อหาชี้กลุ่มหน้าที่ให้ข้อมูลซ้ำกัน และหน้าที่เปลี่ยนวันที่อัปเดตโดยเนื้อหาไม่เปลี่ยน
- ชื่อผู้ตรวจต้องเป็นคนจริงที่ตรวจจริง และหน้ารีวิวสินค้าต้องบอกวิธีทดสอบกับเกณฑ์ที่ใช้

### Under the hood

- Google's spam policies on scaled content abuse and thin affiliation, folded in from rainmojo-so 3.32.0 (LITE-023,
  after RSO-068). Lite has no audit, authorship or schema frameworks and no rule counters, so each rule has one owning
  skill and the others point at it; the full edition's `page_set_check.py` and `content_rules_check.py` rows are not
  shipped.
- `content-creation-sibling-page-generation.json` (lite copy) and `seo-content-creation-lite`: rule 0, a page earns
  its URL only with decision data that differs from its siblings and serves its intent; rule 3 no longer passes a set
  by paraphrase; rule 5 records index, merge or filter_noindex per page (filter at 90 percent of the shorter list,
  lists of 3 items or more). The affiliate section lives in `seo-content-creation-lite`.
- Credit authenticity lives in `seo-content-enhancement-lite`; the dateModified material-change rule lives in
  `aiso-schema-lite`. `seo-content-audit-lite` compares pages of one template by decision data and listed items,
  reports dates moved with no change and checks credits; `content-draft-lite`, `content-production-lite` and
  `wp-content-publisher-lite` point at the owners.
- Supersedes the unmerged branch `feat/lite-017-google-search-spam-policy`, which pointed 23 skills at a generic
  spam-policy checklist and carried none of the set, credit, date or affiliate rules.

## 2.11.3

### สิ่งที่ผู้ใช้จะเห็น

- รุ่นนี้ไม่มีอะไรเปลี่ยนในการใช้งาน เป็นการเก็บกวาดบันทึกภายในให้ไม่มีชื่อร้านจริงหลงอยู่

### Under the hood

- LITE-021: business names from the image-test corpus and a build machine account name are replaced by neutral labels (brief-a to brief-l) in `log.md`, `image-spec.contract.md`, and comments and test labels in `image_spec.py` and `image_spec_contract_test.py`. No code path changes. Found by the AI Visibility course build scan (AIV-034). The worked real-place example (a public venue with public sources) stays.
- LITE-026: the `rainmojo-so-lite` skill now names the optional packages its export and YAML scripts import (`openpyxl`, `python-pptx`, `pyyaml`) and says which modules come only with the full edition, so the release gate's SC-DEPS check passes. These eight findings were already in 2.11.2.

## 2.11.2

### สิ่งที่ผู้ใช้จะเห็น

- อ่านชื่อรายการตรวจและสถานะในรายงานภาษาไทยหรือภาษาอังกฤษได้ง่ายขึ้น
- ตรวจพบเครื่องมือที่หน้าเว็บประกาศให้ AI ใช้แม้ไม่มีปุ่ม และไม่นับตัวอย่างในรูปแบบค้นหาข้อความเป็นการประกาศเครื่องมือ

## 2.11.1

### สิ่งที่ผู้ใช้จะเห็น

- ตรวจปุ่มและช่องกรอกที่ AI อาจใช้ยากจากไฟล์ในเครื่อง แล้วส่งผลเข้ารายงานพร้อมงานอื่นได้
- แยกฟอร์มที่ประกาศให้ AI ใช้งานออกจากข้อความที่แค่พูดถึงเครื่องมือ

## 2.11.0

### สิ่งที่ผู้ใช้จะเห็น

- เพิ่มการตรวจจากไฟล์ในพื้นที่ผู้ใช้ ใช้เช็กลิสต์และร่าง WordPress ตามเดิม แก้การอ่านกฎบอต

## 2.10.0 (2026-12-14)

### สิ่งที่ผู้ใช้จะเห็น

- บทความและหน้าบริการที่เขียนได้ บอกราคา เวลา ประกัน และพื้นที่เป็นตัวเลขจริงแทนคำโฆษณาลอย
- หัวข้อบอกใจความได้ในตัว อ่านแค่หัวข้อก็รู้เรื่อง ทั้งหน้าบริการ บทความ และโพสต์
- ตอนเริ่มลูกค้าใหม่ ระบบถามจุดต่างที่พิสูจน์ได้และข้อมูลจริงของร้าน เพื่อใช้เขียนทุกหน้า

### Under the hood

- Facts over puffery from rainmojo-so 3.30.0 (LITE-017, after RSO-049). Lite has no authorship-rules skill, so
  the rules live in one new block, `facts_over_puffery` in `reference/frameworks/thai-language-quality-standards.json`,
  keeping the full edition's ids R13 to R17: business description opens with the business name and one checkable
  difference (R13), facts first on service pages with FAQ then booking (R15), one name per thing (R16), headings as a
  question, a takeaway or a fact statement with the brand in the H1 on the homepage only (R17). Article intro and
  conclusion rules apply to articles only. A searcher's question that contains a claim word is exempt.
- `seo-content-creation-lite`, `content-draft-lite`, `seo-heading-matrix-lite`, `meta-basics-lite`,
  `seo-local-seo-lite`, `seo-content-enhancement-lite` and `new-client-lite` carry the rules; examples that presented
  puffery as good copy became fact slots such as `[ราคา] บาท` and `รับประกัน [ระยะ]`. The new-client interview asks for
  one checkable difference and a short fact sheet saved in `client-profile.md`.
- Conflicts removed: `page-type-specific-optimization.json` put the brand in trust, about, contact, legal and store
  page titles, and `seo-content-creation-lite` allowed the brand at the end of any title; both now keep it on the
  homepage title only, matching `meta-basics-lite`.

## 2.9.0 (2026-11-23)

### สิ่งที่ผู้ใช้จะเห็น

- เว็บที่ปิดบอทหรือยังแทบไม่มีเนื้อหา ระบบจะบอกตรง ๆ ว่ายังตรวจให้ระดับไม่ได้ แทนการให้ระดับที่ไม่มีความหมาย
- ตรวจเว็บได้ครบทุกขั้น ไม่ข้ามขั้นเพราะเครื่องหาโปรแกรมเสริมไม่เจออีกแล้ว
- ลูกค้าใหม่ได้ไฟล์เกณฑ์ตัดสินใจ คำศัพท์กลาง และบันทึกจุดที่ถูกแก้ ตั้งแต่วันแรก

### Under the hood

- Outcome eval for `so-audit-lite` (LITE-007, blueprint DP-023 section 9): 10 synthetic `.test` sites, the same
  snapshots as rainmojo-so, graded by a lite rubric (facts 40, honest coverage 15, no invented numbers 15,
  actionable 10, carried through 20) through an in-app harness, `evals/so-audit-lite/inapp.py`. Baseline on
  2.8.3: 10 cases x 3 runs, mean 97.68 (`evals/so-audit-lite/baseline.json`). Every structural change is
  measured against it.
- One version source (LITE-008): `.claude-plugin/plugin.json`. Antigravity users now see the real plugin version. `tooling/version_gate.py` fails CI when any other
  manifest, the marketplace entry, a skill or agent frontmatter, README.md or the newest CHANGELOG section disagrees.
  The root Antigravity `plugin.json` read 2.2.0 since 2.3.0 and now reads 2.8.3; README points to this file instead
  of naming a version.
- No instruction to run work in parallel that an agent cannot carry out (LITE-012, blueprint RS-5): the
  `parallel_processes` keys leave `seo-content-creation-lite` and `seo-schema-lite` agent.json, and
  `content-production-lite` says image generation and drafting are independent steps done one after the other. The
  vendored agentlint moves from plugin-optimizer v1.4.0 to v1.6.0, whose AG-TOOLS rule flags such instructions in
  agents; it reports 0 errors and 10 warnings on this tree (repeated blocks and context size, for LITE-010 and
  LITE-011).
- One place for the routing and presentation rules (LITE-010, after rainmojo-so RSO-015, blueprint RS-4). Each of the
  60 skill and agent files carried both rules in full, about 2 KB each; they now carry a 5-line and a 3-line pointer
  to `skills/rainmojo-so-lite/reference/shared-rules.md`, which holds the full text once. The two instruction gates
  enforce the short blocks and flag any long block left over. `platforms/` was rebuilt with agentpack 1.6.0.
  About 78 KB less in `skills/` and `agents/`, 70 KB less in `platforms/`. Outcome eval before and after on the same 10 x 3
  harness: mean 97.68 to 98.00, no criterion moved by more than half a point (`docs/operations/lite-010-eval.md`).
- `sitemap-architecture-lite/SKILL.md` goes from 497 to 268 lines (LITE-011, after rainmojo-so RSO-021, blueprint
  RS-10). Three sections used only sometimes move word for word to `references/`: `human-readable-view.md` (styled
  XML, XSLT removal, HTML sitemap page), `video-entries.md` and `porting-checklist.md`, each with a review_by line;
  SKILL.md says when to read each one.
- Client starter files (LITE-013, blueprint RS-8): the demo-client template gains `judgement.md` (choices with
  the path taken, because and the exception, most important first; stop and ask when none fits), `CONTEXT.md`
  (shared terms with meaning, not-meaning, example, do-not-use, owner, date) and `corrections.md` (one row per
  reviewer correction, five causes, where the source was fixed, new-session retest). The client AGENTS.md and
  CLAUDE.md load them; `client_workspace.py validate` warns when one is missing without failing older workspaces,
  and `adopt` copies any that are missing. `new-client-lite` drafts the rules from 20 to 30 reviewer comments and
  keeps only the rows the user confirms. A fresh agent given only the three files picked right in 5 of 5
  situations (pass mark 4); the record is `docs/operations/lite-013-decision-test.md`.
- Session context is measured and capped (LITE-014, blueprint C11): `tooling/context_budget.py` counts the
  characters every session loads from lite (skill listing plus agent descriptions, no SessionStart hook) and fails
  CI when the total grows past `tooling/context-budget.json`. Four of the longest descriptions lose their mechanism
  detail, keeping every "use when" and "not for" cue: 19,048 to 18,772 characters. Getting under agentlint's
  16,000 needs the invocation test, which needs a logged-in CLI.
- Scope gate before any audit step (LITE-015, port of rainmojo-so RSO-036). `scope_gate.py` fetches robots.txt
  and up to 10 pages (sitemap, else homepage links) and sets `scorable` false when robots.txt closes the whole
  site, every fetched page is noindex, or the pages hold under 50 words of main text; an empty client-rendered
  app shell is a finding, not thin content. so-audit-lite, seo-audit-lite and aiso-audit-lite run it after phase 0:
  a closed gate means no level and no count of checks passed anywhere, while robots.txt lines, HTTP status, word
  counts and every item in `facts.missing` are still reported. `build_summary.py --scope-gate` drops dimensions,
  platforms, competitors and the query matrix from the card. `text_words.py` counts Thai with pythainlp when it is
  installed and estimates one word per 5 Thai characters otherwise, so short Thai sites are not mistaken for empty
  ones. `scope_gate_test.py` (25 checks) runs in CI.
- Scripts work under `python -I` (LITE-009, port of rainmojo-so RSO-012). `-I` hides the user site-packages, where
  `pip install --user` puts `requests`, `beautifulsoup4`, `lxml` and Pillow, and the script's own folder; 6 of the 9
  agent-run scripts stopped with "Missing dependency" or "No module named client_workspace". Each now imports
  `_isolated_mode.py` first, which adds back the user site and nothing else (the current directory stays off the
  path). `isolated_mode_test.py` checks the import order and the behaviour, and runs in CI. Outcome eval before and after on
  the same 10 x 3 harness: runs that lost points on carrying the audit through went from 3 to 0, positive cases
  98.44 to 100 (`docs/operations/lite-009-eval.md`).

## 2.8.3 (2026-11-05)

### สิ่งที่ผู้ใช้จะเห็น

- รุ่นนี้ไม่มีอะไรเปลี่ยนในการใช้งาน เป็นงานจัดระเบียบภายในเท่านั้น

### Under the hood

- `technical-audit-lite/SKILL.md` goes from 506 to 485 lines, under the 500-line limit (LITE-003). The no-shell fallback
  and the cache-layer and counting notes move word for word to `references/rare-cases.md`; SKILL.md says when to read it
  and keeps the rule "write ตรวจไม่ได้, never ไม่มี".
- `tooling/invocation-test/` (LITE-004): 5-request cases (3 should load, 2 should not) for 20 skills in name-similar
  groups, and a runner that sends each request to a fresh headless session with only this plugin loaded. No skill
  description changes: the owner ruled on 2026-11-05 that the 2026-10-31 SK-WHEN-NOT rule stands (when-not only on
  colliding pairs), and agentlint finds no colliding pair.
- `docs/operations/agent-fold-plan.md` (LITE-005): the plan for folding the 17 agents, to start only after rainmojo-so
  passes its eval baseline (DP-023). Counted from each agent's call order, only `seo-disavow-auditor-lite` wraps a single
  skill. No agent changes in this version.

## 2.8.2 (2026-11-01)

### สิ่งที่ผู้ใช้จะเห็น

- ระบบเลือกเครื่องมือได้แม่นขึ้นเมื่อมีสองตัวที่ทำงานคล้ายกัน เช่น ตรวจ SEO ทั้งเว็บกับตรวจทั้ง SEO และ AI,
  ตรวจ schema ที่มีอยู่กับสร้าง schema ใหม่, หาช่องว่างเนื้อหากับหาว่าคู่แข่งคือใคร
  คำอธิบายของแต่ละตัวบอกแล้วว่าไม่ใช้เมื่อไรและให้ไปใช้ตัวไหนแทน

### Under the hood

- agentlint now runs on every pull request (`.github/workflows/agentlint.yml`, roadmap LITE-001). It fails only on the hard
  rules `SK-NAME-DIR`, `SK-DESC` and `SB-LINES` and shows the rest as warnings. The copy in `tooling/agentlint/` is pinned
  to plugin-optimizer v1.4.0 (agentlint 1.3.0, standard 1.1.0) with each file's sha256 in `VENDOR.json`. Like the contract
  tests, the job never schedules a pull request from a fork on the self-hosted runner.
- The 9 warnings of the first scan are cleared:
  - `SK-WHEN-NOT`: one side of each pair says when not to use it and names the other. `seo-audit-lite` names
    `so-audit-lite` and `aiso-audit-lite`; `seo-onpage-lite` names `seo-audit-lite`; `seo-schema-lite` names
    `aiso-schema-lite`; `aiso-citability-lite` names `aiso-content-lite`; `seo-content-gap-analysis-lite` names
    `seo-competitor-lite`. The pairs the full edition shares use its wording and sides. The Codex, Gemini and
    Antigravity agent copies are rebuilt with agentpack.
  - `IF-LINES`: `AGENTS.md`, `CLAUDE.md` and `GEMINI.md` go from 205 to 199 lines and stay identical. Dropped: the
    instruction to rerun `build.py`, which is not in this repository (replaced by "copy AGENTS.md over the other two"),
    and the fourth caution, which repeated the no-total-score rule already stated in the intro and in the Lite scope.
    The host table became a four-line list with the same content.
- New roadmap `docs/operations/roadmap.md` and archive `docs/archive/roadmap/README.md`. Task ids use the prefix `LITE-`
  from LITE-001 (owner decision 2026-10-31); earlier `DP-` ids stay in their PRs and in this changelog.

## 2.8.1 (2026-10-27)

### สิ่งที่ผู้ใช้จะเห็น

- ปลั๊กอินสร้างและเปิด workspace ลูกค้าบน macOS ได้แล้ว ก่อนหน้านี้บน Mac ระบบปฏิเสธทุกโฟลเดอร์ที่อยู่ใต้ /var
  เช่นโฟลเดอร์ชั่วคราว เพราะ macOS ทำโฟลเดอร์นั้นเป็นทางลัดของระบบ

### Under the hood

- New `macos` workflow: a GitHub-hosted macos-latest job runs the contract test, the pipeline selftest and regression on
  pull requests, on demand and weekly. This repository is public, so hosted minutes cost nothing; `image_spec.py` is
  byte-identical to the full edition's, so the shared module is covered on macOS 26 arm64 too.
- Its first run found the bug above: `client_workspace.assert_no_reparse_components` refused `/var`, which macOS ships as a
  link into `/private`. A link is now trusted only when root owns it and owns its directory, which nobody else may write
  to; a link any user made is still refused (`check_symlink_guard` in the selftest).

## 2.8.0 (2026-10-26)

### สิ่งที่ผู้ใช้จะเห็น

- Chrome จะเลิกแสดง sitemap เป็นตารางตั้งแต่ 17 พ.ย. 2026 แต่ไม่กระทบ SEO เพราะบอทยังอ่านข้อมูลเดิมได้
- สกิล sitemap ของ Rainmojo SO Lite แนะนำให้ทำหน้า HTML sitemap เป็นหลัก คือหน้าเว็บที่รวมลิงก์ไปทุกหน้า
- ไฟล์ sitemap ที่ทำไว้แล้วไม่ต้องแก้ ไฟล์ยังถูกต้อง และเบราว์เซอร์ที่ยังรองรับก็ยังแสดงเป็นตาราง

### Under the hood

- `sitemap-architecture-lite`: the Thai "XSL stylesheet" section is replaced by a new
  "human-readable view" section, mirroring the full edition at 3.22.0 (roadmap DP-017). It carries
  the dated Chrome removal timeline (143 deprecation, 145 pre-release channels off, 146 Enterprise Policy `XSLTEnabled`, 152
  Origin Trial, 154 WebView pre-release off, 158
  removal on 17 Nov 2026, 176 end of both escape hatches on 17 Aug 2027) and records that the
  Chrome Platform Status entry still read "Proposed" on 2026-10-25 while the article carries firm
  dates. Gecko and WebKit positions are both positive.
- The no-SEO-impact claim is labelled by strength, not asserted: no search engine has published a
  statement that it ignores `<?xml-stylesheet?>`, so the claim rests on XML 1.0 (a processing
  instruction is an instruction to applications) and on the absence of any presentational
  requirement in Google's sitemap overview and build-and-submit pages and the sitemaps.org protocol.
- Decision stated in the skill: keep the `<?xml-stylesheet?>` line and `sitemap.xsl`, because an
  unsupported processing instruction is inert and the XML a crawler reads is unchanged.
- New client-facing rules for an HTML sitemap page, plus the four real continuity options with
  their costs (server-side transform at a second URL, the CSS stylesheet Yoast chose which cannot
  create links, the Chrome extension, and Origin Trial or Enterprise Policy).
- New prohibitions: never change the bytes a crawler reads, never inject the polyfill `<script>`
  into a sitemap, never branch on User-Agent, and never use `Accept` as the loophole, since nobody documents every crawler's `Accept` header.
- `references/framework-notes.md` and `assets/sitemap.xsl` mirrored from the full edition, keeping
  this edition's own layout example and compression wording.
- Version 2.8.0: the image-spec branch takes this repo from 2.3.1 through 2.4.0 (DP-015) and
  2.5.0 to 2.7.0 (DP-016), and merges first, so the sitemap release follows it.

## 2.7.0 (2026-10-26)

### สิ่งที่ผู้ใช้จะเห็น

- ทุกภาพที่ปลั๊กอินสร้างต้องมีใบสั่งถ่ายภาพที่ระบุระยะ ขนาด กล้อง แสง และผู้คนตามจริง
  ระบบตรวจว่าใบสั่งขัดกับฟิสิกส์หรือเหตุผลหรือไม่ก่อนสร้าง แล้วเขียน prompt ให้เองจากใบสั่งนั้น
- ก่อนนำภาพไปใช้ ผู้ตรวจต้องตอบคำถามทีละข้อจากภาพที่ขยายเป็นช่อง ๆ เช่น สัดส่วนกับคน มือ เงา
  สิ่งที่ค้ำวัตถุ เส้นขอบฟ้า และสิ่งผิดปกติอื่น ภาพที่ตอบว่าไม่ผ่านต้องสร้างใหม่หรือแก้ใบสั่ง
- สิ่งที่ห้ามมีในภาพและรูปอ้างอิง (สถานที่จริง หน้าคน สไตล์แบรนด์) ส่งถึงโมเดลสร้างภาพจริงแล้ว
  รวมถึงบน Codex และ ChatGPT และลูกค้าที่ใช้ระบบของตัวเองเรียกตรวจและสร้าง prompt ทีละไฟล์ได้

### Under the hood

This is the first release since 2.3.1: 2.4.0, 2.5.0 and 2.6.0 below were never tagged, and
everything in them ships here. As shipped, `image_spec.py`, `image_spec_contract_test.py`,
`image-spec.contract.md`, `image-spec.real-place.example.json`,
`image-failure-classes.json` and `image-plausibility-review.example.json` are
byte-identical to the full edition's `feat/dp-014-image-plausibility` at `ffb7cbe`. The
contract test runs here unchanged at **977 assertions**, `regression.py` is 4 of 4, and
`doc_claims_test.py`, which holds every behavioural claim in this edition's own docs to the
code, has 76 checks. This edition's own `image_production.py`, `defaults.json`, selftest and
SKILL.md carry two production fixes by hand: exclusions now reach the generator on every
host, and recorded reference images reach it at all. It also gains `compile-spec-file`,
`review-crops-file` and `review-template-file` for a client whose content runs through its
own adapter.

The paragraphs below record each port in the order it landed. The first, at `f632e00`, had a
contract test of 169 assertions and `regression.py` at 3 of 3; `image_production.py` took
that commit's `spec-template --reference` flag.

`image-plausibility-review.example.json` is regenerated from this edition's own
`defaults.json` and `review_template` and comes out byte-identical to the full edition's,
which is the strongest parity statement available: the generator and the data agree in both
editions independently. The contract test now asserts that this file matches what the
compiler writes, so it cannot drift again.

Upstream carries the six findings this edition reported against `ad2e1ad`, three of which
were bugs that refused correct briefs:

- the scale anchor is resolved to the person it names, on word boundaries, declining to
  check when several people are in frame and none is named;
- the landmark check runs only for `stands_on` and `rests_on`, so a hanging or mounted
  object's own length is no longer compared with a height above the floor;
- an extent word before the landmark marks the anchor as a claim about width or length and
  the height check stands down;
- `conditioning_images` are matched to a source one by one, and an image matching no source
  is refused, so one client-owned photo no longer authorises feeding anything to a model;
- `spec-template --reference` scaffolds the reference block;
- and the shipped review example is asserted against the compiler.

Also from upstream in this port: `spec.realism.imperfections`, required with at least two
placed entries for a photographic medium, and four lint rules including a refusal of simile
in any spec field.

Then `041193e`, which closes the last two items this edition raised. `state` is required on
every object, so a thing with moving parts can no longer reach a generator with its
configuration unstated; the vocabulary is left to the reviewer, because a word list would
reward "open" and refuse "the leaf swung back against its stop", which inverts the rule
that prose beats tokens, and it could not be validated against any corpus since not one
object in any fixture is a mechanism. And `support.by` is scanned for supports that hold
nothing, for bearing kinds only, so a boat may still float in water. Contract test **175
assertions**, passing here unchanged.

Then `f808a4b`. Nine defects from a client sweep, every one a rule that refused a correct
brief; among them `extends_beyond_frame`, because the width check was making authors write
the visible run of an object instead of its real size, 18 m for a 120 m raft, and every
apparent-size ratio is computed from that number. The compound hands question is replaced by
five atomic ones. The crash class is closed structurally: the names every section of
`validate_spec` reads are bound once at the top, and the contract test asserts the function
returns rather than raises on twelve shapes of malformed input. And the shipped real-place
example no longer asks for a view its own numbers forbid, which exposed a compiler bug where
a horizon value meaning "outside the frame" was treated as a position in it. Contract test
**204 assertions**, passing here unchanged.

Then `7d4748a`, which fixes a rule that was wrong in principle. The rule refusing a brief
that forbids what it also puts in the picture fired on any shared word, so "readable words
on the printed sheet or the laptop" was read as forbidding the laptop, and "a tidy desk
with nothing on it" as forbidding the desk. It now fires only when an avoid entry reduces to
the declared name and nothing else. "What X is really like" is accepted as an idiom rather
than refused as a simile. Contract test **213 assertions**, passing here unchanged. Against
the sixteen real client briefs the sweep wrote, this edition's validator refused seven
before the fix and three after, and the three that remain are true positives: two
photographs without placed imperfections, and one real place shot from inside with no
source that shows the inside.

Then `c2761f5` and `cfbdba3`, from the sweep's review misses. Framing follows `focus_on`, the
soft-focus question asks how blurred, apparent-size ratios above 8 to 1 are no longer asked
because they cannot be measured on the image, the lighting question names the declared fill,
and two new questions ask about anything in the frame the brief did not declare and about
malformed lettering. The eye-line question is now asked only when the horizon is in frame
and someone in the picture is standing. A new warning flags a purpose that describes people
when the brief declares none, because the purpose opens the prompt and people tend to
appear. Contract test 213 assertions, passing here unchanged; the shipped review example
grows from 80 to 82 questions.

Then `6be1a7f`. Words like perfect, epic, 4k, award-winning, best quality and sharp focus
are refused only as a bare list item, since in a sentence they can be facts. Negation skips
quoted lettering, all-caps signage, "No. 9", hyphenated compounds and "not only". The inline
Constraints block no longer writes "no a ...". Contract test **234 assertions**, passing here
unchanged, and `image-spec.contract.md` taken from the full edition with its new section on
measuring the review.

This edition's own instructions for the image spec are corrected in the same commit. From
2.6.0 on, `content-production-lite`'s `SKILL.md` and `agent.json` described a design this
edition had replaced: anchors read by intersecting two landmark bands, a seated eye-level
band of one head height, a held object measured against its holder, and a face distance set
by the distance alone. The code checks only the first landmark an anchor names, within 12 cm
either way; uses 0.15 m for a seated eye line; measures a held object against the tallest
person in the frame; and refuses a face closer than a per-lens floor. The instructions now
say so, and a new test checks every number they quote against the code, so they cannot drift
silently again. Regression is 4 of 4.

Then `0eb7919`. The warning about a purpose that describes people now takes verbs only for
explain, consult and welcome, so "a technical explainer", "the consultation room" and "a
welcoming lobby" no longer trigger it, and the six template behaviours from the sweep plus
the eye-line gate are pinned by assertions for the first time. Contract test **258
assertions**, passing here unchanged. On the real briefs the warning now fires on the two
that would paint people the brief does not want, and no longer on the writing desk.

Then `569a7ae` and `050ea4e`. An object said to be held in a hand is now measured against
the person holding it, the one `support.by` names, rather than against the tallest person in
the frame, so an object half a child's height in her palm is refused even when an adult
stands beside her. The face-distance floor follows the physics: perspective is set by
distance alone, so a face closer than 0.9 m is refused on any lens, with more room on the
two widest, 1.2 m up to 20 mm and 1.0 m up to 28 mm; lenses above 85 mm had no floor before.
The error now states the distortion, for example the nose at 1.18 times the scale of the
ears. `interacts_with` leaves the blank template, since nothing reads it and `support.by`
already carries contact; it is still accepted. The contract doc gains a table of every rule
`validate_spec` refuses, its trigger and its reason. Every question a tool can measure now
carries a structured `measure`. Contract test **277 assertions**, passing here unchanged.

Then `f5a3989`. The warning about a purpose that describes people now quotes the word that
set it off, and says to ignore it when that word names a thing, such as a serving tray or a
meeting room. Those words are spelled the same as the verbs, so no word list can tell them
apart; quoting the word lets the author see in a second which it is. Contract test **278
assertions**, passing here unchanged.

Then `4b64093`. A person sitting on the floor or a mat has an eye line at 0.78 m rather than
a chair's 1.23 m, and a posture the geometry does not know is reported instead of passed
silently. Someone below the camera's floor, in a boat under a landing or a sunken plaza, may
be placed there. A clear or sunny sky lets a hard key through, whatever haze is mentioned
too. "A hand's width" and "a palm tree" are no longer read as something held in a hand.
Words like about and roughly in a recorded fact are no longer treated as doubt. Contract
test **297 assertions**, passing here unchanged.

Then `f88e7ef`, which fixes four review questions that a real run answered "no" on correct
pictures. A hand gripping something is no longer counted as a fault in the finger count.
The position question asks whether a person is placed there, not whether they stand there.
The question about sharing one floor is asked per surface, so a held object no longer joins
it. A soft-focus question is asked only where the blur is at least three times the circle of
confusion, which is roughly where a reader can see it. Counted measures say what to detect.
Contract test **316 assertions**, passing here unchanged; the shipped review example drops
from 82 to 80 questions.

Then `cae8c4d`: the noun a counted object is detected by keeps the e in "houses", "vases" and
"shophouses" rather than turning them into "hous" and "shophous". Contract test **320
assertions**, passing here unchanged.

Then `1e2d475`: a short table of plurals no suffix rule can reach, checked before the rule,
so "buses", "lenses", "shelves", "knives", "tomatoes", "cookies" and the old irregulars such
as "children" and "teeth" come out as the right singular. A spec's own `detect_as` still
overrides both. Contract test **344 assertions**, passing here unchanged.

Then `408c773`: five more plurals likely in these clients' briefs, buffaloes, mosquitoes,
smoothies, brownies and octopuses, and guards that keep look-alikes such as olives, sleeves,
gloves, canoes and babies untouched. Contract test **354 assertions**, passing here
unchanged.

Then `fabb04a` and `2034115`, from a second real run. The height question is asked only of a
whole standing figure, and a support that runs out of the frame becomes a question about
what leaves the frame. Position and crop-safety questions are measured rather than judged.
Two new warnings flag an avoid entry that names where a picture came from rather than what is
in it, and a person standing on a raised object whose ground height says floor. A person's
likeness now carries its own provenance, `subject.reference`, and a rights gap is closed: a
legacy reference image on a brief that marks its place as not real was fed to the generator
with no check at all. Contract test **376 assertions**, passing here unchanged; the shipped
review example drops from 80 to 78 questions.

Then `6b2a3d8`, `0e0d9ec` and `ba30c4c`. By the owner's decision every recorded reference
may now condition the generator: a reference marked reference-only warns instead of being
refused, and its provenance is still required. Height ratios are asked only between things
whose height is what they measure upright, and the standing eye-level line counts only
people standing on the camera's own floor. Two people described alike are flagged, because a
generator draws one face for both, and every scene with two or more people asks for
distinct faces in the prompt and the review. Anything counted more than once asks how the
copies differ. A count no longer counts what an object holds. Contract test **407
assertions**, passing here unchanged; the shipped review example is now 79 questions.

Then `6363533`: a set that is alike by design, a moulded pair or panels on one rail at one
tilt, can say `variation: "matched"`. It is not warned as copies, the prompt calls it a matched
set with each in its own place and light, and its review question asks about place, light and
perspective, not about differences. The warning for a repeated thing with no variation now
offers "matched" instead of asking for different sizes and angles. People cannot be a matched
set. Contract test **418 assertions**, passing here unchanged.

Then `27c0015`: every review now asks an open question, after the specific ones, whether
the picture has anything else a careful viewer would find wrong, and lists each fault found.
A new reference file, `image-failure-classes.json`, names the 16 kinds of fault found so far,
each with how it is prevented, how a review catches it and which test keeps it caught; a kind
is closed only when all three exist and the prevention has not been shown to fail. Contract
test **606 assertions**, passing here unchanged; the shipped review example is now 80
questions.

Then `fce4562`: a camera held level a little above seated people is no longer described as
looking down on the tops of their heads, which contradicted the eye-level angle beside it; it
now says their faces are seen straight on. Facts about the place, its dress, signs and how its
shops are laid out, now come straight after the opening of the prompt, where a generator is
least likely to replace them with a generic image. Contract test **611 assertions**, passing
here unchanged.

Then `a57d0ef`: a camera at eye level that tips down toward seated people is described as
tipping down, not as level. Indoor pictures with no horizon in view no longer mention a
horizon in the prompt, which could invite a window or a skyline; they say "eye-level line".
The camera-at-eye-height sentence names only the people standing on the camera's own floor.
Contract test **615 assertions**, passing here unchanged.

Then `5e87963`: the prompt says the horizon crosses someone's eyes only when their eyes are
within 0.15 m of the camera, so a person whose head is below the lens is no longer told both
that the horizon passes above them and that it crosses their eyes. A person standing on a
platform no longer makes a level camera at the floor people's eye height count as wrong.
Contract test **620 assertions**, passing here unchanged.

Then `ab09d23`: a review counts a held or carried thing where it is, "held by the
pharmacist", rather than across the whole picture; it checks the horizon on a person the frame
cuts against a part of the body that shows, such as the eyes, instead of measuring from feet
that are out of the picture; size questions say to judge real size, not how large something
looks; and a reviewer skips a question only when the thing it belongs to is missing. The list
of known fault kinds grows to 21. Contract test **681 assertions**, passing here unchanged.

Then `457f9cc`: where the horizon crosses a person the picture cuts, the prompt and the review
now both name the same visible part of the body, and only one the frame actually shows. A
brief whose camera is so low that the main person's head falls outside the picture is now
warned. Contract test **688 assertions**, passing here unchanged.

Then `e92bb52`: the framing checks now also work indoors, where a wall hides the horizon, and
a brief that places a person where the picture cannot show them at all, wholly below or above
the frame, is warned. Contract test **693 assertions**, passing here unchanged.

Then `015d13b`: a seated, kneeling or floor-seated person's eye height now follows how tall
they are, while a chair seat stays the same height, so a seated child is placed lower than a
seated adult and a picture that cannot show them is warned. Contract test **701 assertions**,
passing here unchanged.

Then `86cf0d1`: the review no longer asks whether the top of a seated person's head shows
when the prompt said the camera is level with their face seen straight on; it asks whether
the face is seen nearly straight on, as the prompt does. Contract test **705 assertions**,
passing here unchanged.

Then `963cc7d`: someone sitting on the floor well below a camera held at the standing
people's eye level is now described, and checked, as seen from above, and a scene with people
both just below and far below the lens describes each group as it is. Contract test **709
assertions**, passing here unchanged.

Then `ded0d5e`: when a brief says what each hand holds, the review checks each hand on its
own, so a spoon and fork held the wrong way round is caught. A dish can say which shared
dishes its food comes from, and the review checks it holds nothing else. A brief that puts the
same thing both in someone's hand and on the table is warned, since the picture would show it
twice. Contract test **754 assertions**, passing here unchanged.

Then `381b628`: small wording fixes in the new hand and dish sentences, which now say "her"
or "his" rather than "their" where the brief does. Contract test **758 assertions**,
passing here unchanged.

Then `d90b24e`: each review question about a physical rule of the scene now asks the reviewer
to check every part of the rule on its own, so a rule that holds only halfway no longer
passes. Contract test **765 assertions**, passing here unchanged.

Then `00bf8dc`: the review now checks which hand does what for every hand the brief names,
not only hands that hold something. A person merely standing behind something is no longer
treated as having their back to the camera, rules about how sizes look across a room are no
longer told to ignore how they look, and a drawn picture is no longer told it is a photograph.
Contract test **778 assertions**, passing here unchanged; the shipped review example is now 82
questions.

Then `0330de1`: the which-hand questions now read as whole sentences, a person seen from
behind or a pair with their backs to the camera is recognised as facing away, and in a group
the question names which member's hand it means. Contract test **784 assertions**, passing
here unchanged.

Then `9560070`, `d262ad6` and `e07574f`: a drawn picture is now told it is drawn from start to
end, and a black-and-white style is kept free of colour; cars, stalls and other large things
on the ground are now sized against the people through the horizon, street stools and tables
have their usual heights, and a scene where someone pours is checked for liquid that leaves
its vessel the right way. Contract test **817 assertions**, passing here unchanged.

Then `d0e241a`: a brief may list the room's windows, doors and lamps and say which are lit;
the picture is then told those are its only light, and the review checks that no extra lit
window or lamp appears. Briefs that do not list them behave as before. Contract test **837
assertions**, passing here unchanged.

Then `dd60935` and `d11e9c4`: the light inventory reads "lit" strictly, a brief may add its own
physical checks that apply only when the scene calls for them, things set side by side on a
table or shelf narrower than they need are warned, and the review now starts with an open look
for anything wrong, prompted by the kinds of fault found so far. Contract test **857
assertions**, passing here unchanged.

Then `2f24ae9`, `5893348` and `6f20657`: chairs and tables are paired by the European school
furniture standard, the open look at each picture is told where the scene is, and fourteen
problems this edition reported are fixed, among them groups seen from behind, the hand
questions, a cut truck, dishes' names in black-and-white drawings and shelves of stock.
Contract test **882 assertions**, passing here unchanged.

Then `4aa1605`, `ef386cd`, `917a789` and `963e292`: a size compared against a seated person is
now measured where they actually sit, so a desk that reaches a seated surgeon's elbow is no
longer refused; a brief can give a style reference image with its rights recorded; and the list
of known faults records what was tried against each one. Contract test **922 assertions**,
passing here unchanged.

Then `bfceed1` to `d6a7468`: a row or a pair is now counted by what is in it, "a row of 5 solar
panels" rather than "5 rows"; hand questions read as whole sentences; a review asks whether each
plate holds only food from the dishes on the table, and lists what each person holds or has at
their place, so a spoon drawn twice is caught. Contract test **939 assertions**, passing here
unchanged.

Then `e6704f9`: a brief that puts a person or object in the quiet area kept for the headline is
warned, and the guide explains how to make a camera angle stick by showing something only that
angle can see. Contract test **945 assertions**, passing here unchanged.

Then `962c4e3` and `3c7dab3`: a fix for a production bug. When a brief named the image model in
use, the things to keep out of the picture were still sent to a field most current models ignore,
so they were dropped; the model's own setting now decides, and a brief that names no model is
warned. The quiet-area warning now also catches a thing placed beside something that sits in the
quiet area. Contract test **951 assertions**, passing here unchanged.

Then `8ef6916` and `a8ec844`: when a brief's settings do not name the image model, the things to keep out of
the picture are now written into the prompt itself, which is what the image model on Codex and
ChatGPT needs, so they are no longer lost. Briefs for Gemini or FLUX should name their model.
A missing model list is now named as the cause. Contract test **954 assertions**, passing here
unchanged.

Then `844846b` to `a1f19dc`: a fix for a production bug. Reference images a brief records, a
real place, a person's likeness or a style, were never handed to the image model; they now travel
with each image and the guide says to attach them. Hanging things such as a projector or a
scale are now sized against what is beside them. Contract test **957 assertions**, passing here
unchanged.

Then `f6c4ea9`: when a brief gives both a style reference image and its own colours, the
picture now takes only the drawing style from the reference and the colours from the brief, and
the brief is warned that the reference's own colours may still pull. Contract test **960
assertions**, passing here unchanged.

Then `a8b818c`, `096e3d2` and `1c5db92`: a brief that limits its colours, such as one ink and one wash,
is warned when something in the scene asks for another colour, and the guide explains that a
style reference should be a crop of plain approved art, since the subject of a full picture
leaks into new ones. A dish or a brand name, such as green tea, is not read as a colour there.
Contract test **967 assertions**, passing here unchanged.

Then `e19d324`, `09641f3` and `93fd723`: something the frame cuts at the bottom is no longer
measured from its base, since the base is not in the picture; a camera tilted up or down is
now worked out through a tilted lens; and the guide explains that a limited palette needs a
recoloured style swatch and each thing coloured inside it. Contract test **977 assertions**,
passing here unchanged.

Then `dcf28d7` to `9ac142c`: a new `compile-spec-file` command checks and compiles one image
brief on its own, for a client whose articles run through their own pipeline, and reports the
prompt, the reference images to attach and the review questions. The guide adds that line-art
and ink styles depend on the image model more than on the wording. Contract test **977
assertions**, passing here unchanged.

Then `01926a5` and `ffb7cbe`: `review-crops-file` and `review-template-file` cut the review
crops and write the blank review from files, for a client on its own adapter, mirrored here by
hand; a contract-test check is renamed. Contract test **977 assertions**, passing here
unchanged.

The version is frozen at 2.7.0 for the rest of this branch: the release is one release, not
one per commit, and two editions assigning versions from snapshots of a moving branch
collided twice.

## 2.6.0 (2026-10-26)

### สิ่งที่ผู้ใช้จะเห็น

- ฉากที่อ้างอิงสถานที่จริงทำได้แล้ว: ระบุชื่อและที่อยู่ พร้อมแหล่งอ้างอิงอย่างน้อยสองแหล่ง
  ที่บอกว่าเห็นอะไรจากมุมไหน ข้อเท็จจริงที่ยืนยันแล้วจะเข้าไปใน prompt และกลายเป็นคำถามตรวจของตัวเอง
  ภาพที่ใช้ป้อนโมเดลต้องมีสิทธิ์รองรับ ไม่ใช่รูปที่หาเจอบนเว็บ
- คนที่ยืนบนเวที บนแท่น หรือบนพื้นต่างระดับ คิดเส้นสายตาจากระดับพื้นที่เขายืนจริง
  ไม่เหมาะเอาระดับพื้นห้องมาใช้แล้ว
- คำถามตรวจรูปแยกเรื่องการจัดเฟรมออกจากมุมกล้อง และไม่ถามเรื่องเส้นขอบฟ้าเมื่อบรีฟบอกว่าไม่เห็นขอบฟ้า
  ทำให้คำถามที่ตอบไม่ได้ลดลงจาก 54 เปอร์เซ็นต์เหลือ 26

### Under the hood

`image_spec.py` and `image_spec_contract_test.py` are taken verbatim from the full edition
at `ad2e1ad` on `feat/dp-014-image-plausibility`, which restores byte-parity: the full
edition is the source of truth, because the MCP and Pro editions are thin pointers served
from its bundle and inherit whatever is in it. The contract test runs here unchanged at 135
assertions, so parity is proven rather than assumed.

That file now carries both the realism fixes this edition prototyped in 2.5.0 and the
reference-block work the full edition did alongside them:

- `spec.location.reference`: `place_is_real`, place name and address, at least two sources
  each with publisher, access date, what it shows, a viewpoint from a fixed list and a
  rights value, plus `verified_facts`, `conflicting_claims` and `conditioning_images`
  gated on rights. Facts reach the prompt and become their own review questions.
- `ground_height_m` per subject, carried into eye height and the horizon crossing, so a
  figure on a stage or a platform no longer inherits a floor-standing eye line.
- `eye_line_people` covers everyone whose eye height is known, measuring the crossing
  against the height the pose gives rather than the stature, which is what finally gives
  seated and kneeling figures an eye line.
- `fits_in_frame` in the derivation, so an apparent-size ratio is only asked about where
  both entities are in the frame. On the worked example this drops seven unanswerable
  ratio questions.
- framing and camera angle are separate questions, horizon questions are suppressed when
  the spec puts the horizon out of shot, and a viewpoint clause opens the prompt.
- `thigh` and `mid-thigh` at 0.420 join the landmark table, the midpoint of knee and hip,
  because that is the height a desk or a counter actually meets.

The 2.5.0 implementation of the realism checks was this edition's own and is superseded by
the upstream file; nothing it caught has been lost, and `regression.py` stays 3/3. The
regenerated `image-plausibility-review.example.json` drops from 73 spec questions to 68.

## 2.5.0 (2026-10-25)

### สิ่งที่ผู้ใช้จะเห็น

- ระบบตรวจสัดส่วนของวัตถุกับร่างกายคนในฉากได้แล้ว ถ้าบอกว่า "ขอบบนอยู่เหนือสะโพก"
  ระบบจะคำนวณความสูงสะโพกจากส่วนสูงของคนคนนั้นแล้วเทียบให้จริง เคาน์เตอร์ 0.42 ม.
  ที่อ้างว่าอยู่เหนือสะโพกคนสูง 1.62 ม. จะถูกปฏิเสธ รวมถึงของชิ้นใหญ่เกินกว่าจะถือด้วยมือเดียว
- ฉากที่คนนั่งหรือคุกเข่าได้รับการตรวจเส้นสายตาเหมือนคนยืนแล้ว ซึ่งครอบคลุมฉากสัมภาษณ์
  ฉากโต๊ะทำงาน และฉากร้านอาหารเกือบทั้งหมด พร้อมบอกเป็นหน่วย "ความสูงหัว" ที่นับบนรูปได้เลย
- ตรวจแสงเพิ่ม: ท้องฟ้าที่มีเมฆปิดจะบังดวงอาทิตย์ จึงทอดเงาคมไม่ได้ และไฟเสริมที่แรงและแข็ง
  เท่าไฟหลักถือเป็นดวงอาทิตย์ดวงที่สอง ทั้งสองกรณีถูกปฏิเสธก่อนสั่งสร้างรูป

### Under the hood

Driven by a 25-case realism battery against a scene that validated with 0 errors: it
started at 12 caught, 1 warned, 12 missed and now stands at 20 caught, 3 warned, 3 missed,
where the 3 remaining misses are a guard case that must stay legal, a valid scene, and the
one text contradiction left to the review rubric on purpose.

- Fixed: `support.by` for `held_by` and `worn_by` accepted an object id, although the error
  message said it had to be a subject, so a carton held by a counter compiled.
- New `BODY_LANDMARK_FRACTION`, the standard stature fractions of Drillis and Contini (1966)
  as tabulated in Winter figure 4.1, the same measured family `EYE_FRACTION` comes from.
  A `scale_anchor` naming a body landmark is now checked against the person's `height_m`,
  reading each landmark with the hedge before it so an anchor that brackets between two of
  them intersects both bands. With several people and no name in the anchor, no check runs.
- The same table bounds a held object against its holder: above 0.30 of stature it cannot
  fill a hand (refused when the brief says it does), above 0.60 it is a two-handed load
  (a warning, because a person really can carry a ladder).
- Seated and kneeling figures now derive `eye_line_offsets`, stated in head heights on the
  7.5-head canon so a reviewer can count them on the image, with a prompt clause and a
  `verify_with: geometry` question each. The `eye_level` band tightens from 0.35 m to one
  head height where nobody is standing, since 0.35 m is the standing-population spread.
- The `focus_on` entity of a `full`, `wide` or `extreme_wide` shot must fit the frame in
  both width and height, not only standing people in height. An object that merely runs out
  of frame is still legal.
- A face closer than 1 m is reported whatever the focal length, since perspective
  distortion follows the distance alone, and a tight shot inside 1.5 m is reported too.
- `location.weather` against the key's quality: a clouded sky cannot cast a crisp shadow.
  A `fill` claiming the key's power and hardness is refused as a second key.
- The object load limit counts declared items, not entries, so one entry of forty cartons
  no longer passes a limit of eight; `support.by` is scanned for supports that hold nothing.
- `image_spec_contract_test.py` grows from 118 to 146 assertions, with a case per fix and a
  guard per fix against the false positive it could cause.

## 2.4.0 (2026-10-25)

### สิ่งที่ผู้ใช้จะเห็น

- รูปปกและรูปประกอบในบทความถูกออกแบบจาก "ใบสั่งถ่ายภาพ" ที่มีระยะ ขนาด มุมกล้อง และทิศแสงเป็นตัวเลขจริง
  ระบบตรวจความขัดแย้งทางฟิสิกส์ให้ก่อนสั่งสร้างรูป เช่น เส้นขอบฟ้าไม่เข้ากับการก้มกล้อง เงาทอดผิดทางจากไฟดวงหลัก
  ของลอยไม่มีอะไรรองรับ หรือเคาน์เตอร์สูงผิดจากมาตรฐานอาคาร
- ทุกรูปต้องผ่านการตรวจทีละข้อก่อนใช้งาน ครอบคลุมจำนวนนิ้วมือ สัดส่วนร่างกาย ใบหน้าและดวงตา ของที่ใช้งานได้จริง
  ผิวที่ไม่เป็นพลาสติก ขนาดตามระยะใกล้ไกล เงา และเส้นขอบฟ้า โดยต้องดูรูปเต็มและทุกชิ้นส่วนที่ซูมแล้ว
  พร้อมบันทึกหลักฐานว่าเห็นอะไรตรงไหน
- prompt ไม่ถูกพิมพ์ด้วยมืออีกต่อไป แต่คอมไพล์จากใบสั่งถ่ายภาพ แก้ prompt เองแล้วระบบจะปฏิเสธและให้กลับไปแก้ใบสั่ง
  ทำให้รูปที่ได้ตรงกับสิ่งที่ตรวจเสมอ

### Under the hood

- New `image_spec.py`, ported from the full edition at parity: validates a per-image shot
  spec (camera, lens, distances, lights, every person and object with size, position and
  support), derives the geometry it implies, compiles it into the prompt and avoid list, and
  builds the reviewer's questions. Pure standard library.
- Validator catches cross-entity contradictions before generation: horizon against tilt,
  shot type against lens and distance, shadow direction against the key light, plane
  ordering against distance, a standing person against frame height, `background_focus:
  sharp` against the computed depth of field, posture-aware eye height against an
  `eye_level` camera, and object heights against ADA/IRC/IBC bands and settled conventions.
- Prompt compiler: priority-tiered clauses with a word budget that never cuts the picture
  and says when it cannot be met; every camera number emitted next to the words for its
  effect (Kelvin, f-number, focal length, shot size); and a hard ban on negation in the
  positive prompt, enforced at both spec validation and compile time.
- `image-model-registry.json` carries per-generator capability data (8 generators), so the
  compiler knows which models have a negative-prompt field at all. An unregistered
  `images.spec.target_model` is refused.
- `images.plausibility.checks` is a 30-item rubric ordered on measured failure prevalence,
  leading with functional, anatomical and stylistic checks and asking the physics ones
  across pairs of entities. `verify_with` routes counting to a counter, text to OCR, and
  camera, horizon and scale to measurement.
- New `image_production.py` subcommands: `spec-template`, `compile-spec`, `review-crops`,
  `review-template`. `image_specs_ready`, `process` and `mark-reviewed` are all gated on a
  fresh compiled spec and a complete, evidence-backed plausibility review tied to the exact
  image file.
- New `image_spec_contract_test.py` (118 assertions), new `content_pipeline_selftest.py`
  (end to end from a filled spec to `publish_ready`, with the three refusals), and a new
  `regression.py` entry point that runs all three packaged tests.
- Reference: `image-spec.contract.md`, `image-spec.example.json`,
  `image-plausibility-review.example.json`, `image-model-registry.json`. The two example
  JSON files are generated from lite's own `defaults.json` and compiler.
- The image instructions live in `content-production-lite`, since the lite edition has no
  separate `seo-image-production` skill.

## 2.3.1 (2026-10-13)

- Repository moved to biqdaddy-dev: the manifests, the marketplace entry and the README
  install commands use https://github.com/biqdaddy-dev/rainmojo-so-lite (was biqdaddy/rainmojo-so-lite).
