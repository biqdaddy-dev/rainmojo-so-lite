> Lite รองรับไฟล์และเช็กลิสต์เท่านั้น ข้ามคำสั่งเชื่อมบัญชี จ่ายเงิน และเขียนข้อมูลภายนอก

# Additional local review tools

RSO-065, B30 through B36. These adapters complement the existing review, disavow, local search, content, migration, WordPress and experiment procedures. Continue to apply those procedures and their human checks. This module supplies evidence and drafts. It neither scores a site nor installs anything.

Use `python skills/rainmojo-so-lite/scripts/so_extend.py` with one UTF-8 JSON request through stdin (up to 64 MiB), or import `so_extend.run(payload)` with the scripts directory on the import path. CLI errors return 2 and a redacted JSON status. Tables accept a list of objects or CSV text. Use JSON objects for nested fields and booleans. Include source_ref and observed_at with a UTC offset. Keep evidence isolated by owner, property and run. The host resolves all client paths under the applicable workspace routing rules, limits actions to current rights and persists approved results. No paths in payloads are read. Never put credentials in the input.

## Link evidence

```json
{"op":"link_review","rows":[{"source":"https://notes.example/","target":"https://orchid.example/","source_ref":"capture-1","observed_at":"2026-07-01T10:00:00Z","status":200,"html":"<a href='https://orchid.example/' rel='nofollow'>กล้วยไม้</a>"}]}
```

Supply historical rows for each source-target pair. Use location on redirects and complete false on partial HTML. The ledger retains anchors, rel, last positive observation, redirect destinations, unreachable pages and conflicts. A removed source page is distinct from missing markup. Optional decisions contain source, target, reviewer, reason, decision and reviewed_at. Newer evidence flags stale reviews. Verify the evidence ID against the managed review before any subsequent decision. No automatic disavow path exists.

## Index review and direct access

index_plan takes site as an HTTPS origin with trailing slash, prefix as a permitted directory, action and rows containing url, observed_at and source_ref. Input should come from verified fresh changes. Use a dedicated owner process for each property. The preview removes duplicate URLs, holds other origins, escapes outside the permitted directory and entries outside the selected batch. Read held items before approving. An acknowledgment never establishes indexing.

- indexnow accepts at most 10,000 URLs. Verify the owner's key file in the exact permitted directory before planning.
- bing_submit accepts at most 500 URLs per batch. Check remaining owner quota and lower the batch accordingly.
- google_indexing accepts one URL_UPDATED notice. Include schema from the verified page with @type JobPosting or VideoObject containing a publication of @type BroadcastEvent. Other page types and deletion notices are outside this adapter.
- bing_read is an optional live GetUrlInfo read with workspace_id, site and url. Its grant is distinct from a submission grant. Keep owner account exports for file-only analysis.

The optional so_extend_index module is excluded from file-only deployments. Set trusted process variables SO_INDEX_GRANT (JSON with workspace_id, action, target matching the site origin, prefix and for IndexNow key_location) and SO_INDEX_TOKEN (site key for IndexNow or scoped OAuth access token for the selected provider). Validate property rights in the host. Keep these values out of artifacts, logs and chat. Only the fixed vendor hosts are contacted. No redirects or automatic retries occur.

For a separately authorized Full integration, create the review through `workspace.plan(draft["action"], draft["target"], draft["operations"], before)` on an owner-side so_contract.Workspace. Include the property, version and current per-URL evidence in before. Review the exact operations, quota and plan hash. The owner supplies the typed hash to workspace.approve. Fetch the same evidence again as current. Only the approved integration can call `so_extend_index.submit(plan, current, workspace)`. The standalone so_extend.py CLI only prepares the plan. Full so_work.py --submit-index requires a bound workspace and a separately approved plan. Lite cannot submit. Scope, eligible types, changed state, approval, expiry and replay are checked before sending. Record a receipt even after a timeout. Check the actual provider state before considering a fresh plan. Never assume indexing from a submission receipt.

## Branch and analytics evidence

local_grid consumes branches with a stable id, name, address, phone, hours, source_ref and observed_at. Points in rows specify branch ID, query, lat, lng, optional shared window, rank, depth, complete, observed_at and source_ref. A complete result with positive depth and no rank means absent from that sample. Missing evidence remains unknown. Matrices are sorted north to south and west to east and keep identical branch names distinct.

web_analytics takes aggregate rows with provider, site, metric, value, window, timezone, source_ref and observed_at. Export Matomo nb_visits, nb_uniq_visitors, nb_actions or nb_pageviews, or PostHog $pageview, events, unique_users or sessions using the project definitions. Keep distinct windows and identity rules. A missing count remains null. No cross-provider total, raw session recording or inferred path is produced.

## Thai claims and image audit

content_review consumes facts with id, source_ref and either excerpt or value and unit. claims contain location including headings, text and fact ID. Supply a single quantity per claim. The check recognizes Thai and Arabic digits and exact units. A matching quantity still needs a reviewer for its meaning. questions each require question, heading, evidence_needed and reviewer. Maintain the existing Thai language and independent content review.

Optional images take id, base64 (single PNG, JPEG or WebP), alt, source_ref, rights (owned, licensed or approved), brand_approved and optional required_width, required_ratio, role, previous_sha256 and reuse_id. A shared explicit reuse_id records intentional repetition. The local review uses byte hashes plus a coarse 9 by 8 colour and edge comparison, which can give false positives. Inspect near matches manually. No generation service is needed. The reviewer remains responsible for rights and brand compliance.

## Git and WordPress drafts

- git_draft accepts a relative content path, feature branch, base branch, title, summary, before and after with LF endings and a final newline. Optionally set required_keys and preserve for YAML frontmatter. Default protected fields are slug, layout and lang. Compare a supplied readback with after. The result contains a unified diff and draft PR details. Review formatting and run the site's build and diff checks. Push and PR creation need distinct approvals. No repository action is performed.
- wp_draft takes site, before, optional fresh current, fields (title, slug, excerpt, content) and optional readback containing edit-context raw fields, id, link and status. Hold changes to published, scheduled or private content. Compare the result with an owner-authorized readback from the same site. Both editions prepare drafts only here. Lite stops at draft. Use the established Full write gate for any separately approved action.

## AI, templates and measurement

- ai_evidence rows separate the existing readiness result from rendered browser captures, citations and task completion. Include url, source_ref, observed_at and version. Register an observation only with rendered true, dom_ref, registered_tools names and registration_ref from a real browser log. A mention in HTML cannot prove tool registration. Include quote, answer and citation_url to verify the recorded citation. Use dry_run true for simulations. A task requires read_only true, task_ref and a recorded completed or failed result. No tools, forms or transactions are invoked.
- template_review reads url, text, city, audience, intent, specific_fact and source_ref per row. It detects exact and city-only substitutions after normalization, flags intent collisions and holds pages lacking local evidence. Inspect paraphrases separately.
- migration_review reads source, target, observed status and location, target_status, canonical, noindex, observed_at and source_ref. It checks planned loops and chains and verifies the first redirect and final destination in supplied evidence. Confirm live migration separately.
- experiment_review takes distinct changed and control URL lists, optional other_changes and one row per page with url, before, after, metric, window, source_ref, edited and canonical. Review the difference in mean changes only for aligned measurements. It provides no statistical winner or causal conclusion.

## Design and provenance

The requirements and invented orchid examples derive from the owner's B30-B36 plan. Vendor references used for interoperability were [IndexNow protocol](https://www.indexnow.org/documentation), [Bing URL submission](https://www.bing.com/webmasters/help/url-submission-62f2860b), [Bing GetUrlInfo](https://learn.microsoft.com/en-us/dotnet/api/microsoft.bing.webmaster.api.interfaces.iwebmasterapi.geturlinfo?view=bing-webmaster-dotnet), [Google Indexing v3](https://developers.google.com/search/apis/indexing-api/v3/using-api), [WordPress posts REST v2](https://developer.wordpress.org/rest-api/reference/posts/), [PostHog event definitions](https://posthog.com/docs/data/events) and [Matomo Reporting](https://developer.matomo.org/api-reference/reporting-api). No third-party implementation, SDK, samples or documentation are redistributed. Source HTML parsing uses separately installed Beautiful Soup. Optional YAML and image inspection use local PyYAML and Pillow. Keep package licenses with their own installations.

Run `python -m pytest -q tests/test_so_extend.py` in Full with so_contract present. Transport tests use mocks only. The owner approval ledger integration is skipped without the Full contract. Synthetic fixtures do not establish operational credentials, live delivery or blind acceptance.
