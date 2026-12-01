# AGENCY lead pipeline — development plan

Six phases, each shippable on its own. Phase 1-3 are what gets a real, scored
dataset flowing; phase 4-6 are what makes it a habit instead of a one-off script.
All still zero-budget except one optional item flagged below.

See docs/ARCHITECTURE.md for the target module structure (`pipeline/collectors/`,
`pipeline/enrichers/`, `pipeline/scoring/`, `pipeline/sinks/`, the `Lead`
schema). Each phase below notes where it naturally lands in that structure —
this isn't a separate refactor to schedule, it's what "doing the phase
properly" means in practice.

## Status at a glance (updated 2026-12-01)

**v2 in progress** (plan in `docs/plan/v2/`, build order in `strategy_gaps.md` §E)
- Step 1 done: market presets (`markets:` serbia, uae) and niche-on-go. Every run picks a market and creates its
  niche (`go`, `--market` / `--niche-file`, batch `market:` / `niche:` blocks); no default niches or country.
  Lead schema v10 (`market`, `language`, `niche`, `niche_label`), manifest carries both blocks, the scoring
  country gate comes from the run's market. Removed `collect.categories`, `collect.country`, `qualification:`,
  `outreach.industry_labels`, `--categories`, `--country`.
- Step 2 done: shared `pipeline/channels.py` with market rules: channel order, mobile prefixes (local
  numbers normalized with the dialing code), first-touch exclusions (UAE WhatsApp), labels per market, and
  LinkedIn as a channel. `drafting/channel.py` re-exports it. Drafting takes the lead's market (the Serbia
  fallback for leads/pages without one was removed in step 6). `en`-market leads are skipped until
  step 7.
- Step 3 done: shared audit core `pipeline/audit.py` (probe and Lighthouse separate, signals from the probe
  HTML: `site_reachable` + `probe_error` kind, `copyright_year` incl. "sva prava zadržana", viewport, booking,
  click-to-call, messaging links, ads tags). Schema v11 (v10 was step 1). A dead site or Lighthouse failure is
  data, not `enrich_failed`, so the G3 retry cap isn't needed. `enrich --only audit --rescan` re-audits old runs.
- Step 4 done: collect keeps `maps_category` and `business_status` (raw gosom text) and `listing_count`
  (distinct listings per source, highest across sources). Schema v12. Collect skips `data/rejected_domains.json`
  keys too (`--include-seen` keeps them). Maps `-lang` comes only from the market (`maps.language` removed;
  `en` for Serbia and UAE). UAE `maps.areas` added (approximate, verify on a map). OSM uses the `maps.areas`
  box when the location matches and prefers `name:en` in `en` markets. Maps keeps gosom's raw CSV as
  `maps_raw.csv` in the run folder. Open: check the `status` column name against one real CSV (G5).
- Step 5 done (branch `v2-step5-scorer`): scorer v4. L0 gates (country, closed, chain, excluded category, market
  name patterns, optional niche mismatch, no first-touch channel) set `status: disqualified` and write
  `data/rejected_domains.json`. Niche-match check, Need (no website / dead domain / certificate error / site didn't
  load / audited / Lighthouse failed), Viability (review volume scaled by the market's `review_strong`, rating bands,
  runs ads), Reach (market channel order) → priority → tier A–D, `score_reasons`, `score_confidence` (low Need
  caps at B). `audit_notes` holds facts only. D2 cap removed. Schema v13, scoring v4; the v3 score fields stay one
  version, empty. Manifest: tier mix, disqualify reasons, low-confidence count. Open: v3/v4 top-20 comparison on
  `2026-10-20T00-08-14` after its audit rescan (`scripts/compare_scorers.py`).
- Step 5b done: docs/SCORING.md rewritten for scorer v4 (gates, niche match, Need / Viability / Reach, priority,
  tiers, reasons, confidence, per-market values); v4 changelog records D2 dropped and industry Fit removed.
- Website links that aren't the lead's own site (TikTok, YouTube, X, Threads, Linktree, wa.me, Viber, Google Maps /
  g.page / goo.gl) now count as no website (`dedupe.NON_SITE_HOSTS`): kept as a social link, never audited.
- Step 6 done (branch `v2-step6-notion`): `to_notion_properties` writes `Market`, `Language`, `Niche Label`, `Tier`,
  `Priority`, `Score Reasons` (sub-scores + reasons, one line) and prefills `Runs Ads` from `ads_tags` at page
  creation. `score_properties` (Tier, Priority, Score Reasons, Qualified, Lead Type, Audit Notes) is all
  `sync --rescore` writes; without `--run` it takes every run's latest v4 row and reports pages with no source.
  `sync --min-tier` (default C). `lead_from_page` reads Market / Language / Niche Label / Tier / Priority / Score
  Reasons. `query_draftable` follows §11.2 (no SM Audit gate, Verdict ≠ Skip, Tier empty or ≥
  `outreach.auto_draft_min_tier`); `draft-notion --all` removed; the Serbia market fallback is gone (no market =
  skipped). Open: you add the Notion properties and run the migration (Market = serbia, Language = sr), then
  `sync --rescore --limit 10`.
- Scoring v5 (branch `v2-no-reviews-yet`): a Maps listing with 0 reviews (rating 0 or empty) is "no reviews yet":
  viability volume 0 + neutral quality 20 (`viability.no_reviews_quality`), confidence unchanged. v4 read it as a
  0★ rating ("0★/0 reviews", viability 0).
- Step 7 done (branch `v2-step7-drafting-rules`): drafting rule sets `drafting/rules_sr.py` (the Serbian rules,
  moved unchanged) and `rules_en.py` (UAE): system prompt, banned phrases, greeting per channel, script check,
  one-question and no-link checks for en. Patient-records platform terms are banned in both. Examples per language
  come from `config/outreach.{language}.md` (`config/outreach.md` renamed to `outreach.sr.md`). The question rule
  is niche-neutral: the niche's `question` from `go`, otherwise the examples' Questions list. `outreach.first_offer`
  is `question` (default) or `audit` (Instagram only). LinkedIn drafts carry two outputs in `Draft Message`
  ("Connection note:" / "After accept:"). `en` leads are drafted now. The validator also enforces the
  approved sender line per language and allows Viber review claims only from `review_strong` reviews. Open: you approve `docs/plan/v2/outreach.{sr,en}.md`,
  move them into `config/`, then `draft-notion --limit 1` (dry run) on one sr and one en page.
  Follow-up fix: `first_offer: audit` only for leads with an audited site that answered (`lead_type` redesign /
  unclear and `site_reachable`) that shows at least one Need item (shared `scorer.need_items`); new_build and
  "site looks fine" leads keep the question (`drafter.offer_for`). Audit-offer examples are count-free
  ("concrete suggestions", not "three"). Notion pages carry no
  `site_reachable`, so `draft-notion` always uses the question.
- Step 8 done (branch `v2-step8-audit-report`): `audit-report` writes a one-page audit per qualified lead
  (`data/runs/<id>/reports/<domain>.md` + self-contained `.html`) in the market's language (`pipeline/reports/`).
  Findings are the scorer's Need items (`need_items`, shared) ranked by Need points, at most 3, plus "what
  already works"; a certificate error is a finding; no-site / dead / didn't-load / "site looks fine" leads are
  skipped. Stored audit by default with its date (warning past 14 days), `--rescan` via the audit core. A
  hand-edited .md is kept (placeholder for a manual finding), `--force` rebuilds. GBP completeness (S14) left out:
  no data source. Open: you read 2–3 reports.
- Step 9 done (branch `v2-step9-auto-draft`): automatic drafting (script_edits.md §11). `run` / `batch` / `go` Lead
  Gen draft after sync: this run's pages at Tier ≥ `outreach.auto_draft_min_tier` (B), from the run's JSONL lead
  joined to its page via the sync cache, written with `update_page`. No `input()` in run/batch, `go --yes` skips the
  Start? confirm. A message that fails validation → Status `Draft failed` + reason in `Draft Notes`; a CLI/Notion
  error → `Draft Notes`, page stays eligible; out of credits → rest undrafted, `run` exits 3, `batch` syncs later
  entries without drafting (no pause / resume state). `draft-notion` writes by default (`outreach.auto_draft`,
  `--dry-run`) and drafts run pages from their latest JSONL row (profile_facts, niche question). Schema v14:
  `profile_facts` (built in enrich by `enrichers/profile.py` from the homepage HTML + Maps fields; generic headings
  dropped, ≤ 5 facts of ~80 chars) and `maps_description` (gosom `descriptions`). Praise order SM Audit →
  profile_facts → plain line ("no concrete detail found"). Removed: `draft` command, `run --draft`, `go` "Both",
  batch `draft:` / `no_draft:`, `scripts/backfill_drafts.py`. D2 was already dropped in step 5. Not used yet: OSM
  tags and a Maps photo count (`images` was empty in the real CSV). Open: you run `run --limit 5` end to end, then
  read the drafts and Draft Notes.
  Follow-up after the first real run (Šabac): HTML decoded by the page's own charset (`audit.html_text`); one
  shared `audit.SiteClient` per enrich run (contact reuses the probe's homepage, `enrich.same_domain_delay_s` 1.5 s
  between requests to one site, a 429 waits Retry-After ≤ 10 s and retries once) after MIS Dental answered 429.
- Step 10 done (branch `v2-step10-score-report`): `score-report` (read only) reads every Notion page plus the
  latest JSONL row per page (G16, via the sync cache) and prints: send / skip rate by tier, lead_type, market,
  niche and confidence, with the A → C skip-rate check; `Skip Reason` counts; reply / meeting rate by tier, market,
  niche and channel (channel = latest `· SENT · <channel> ·` line in Communication, Suggested Channel only as a
  counted fallback); the A/B rule (S19: ≥ 8 replies and ~2× the other arm's reply rate) for markets and niches.
  Groups under `score_report.min_band` (30) print `*` / "not enough data". Sent = Status Sent / Follow-up due /
  Replied / Closed, Last Contacted, a SENT line or Outcome; Status Dead counts only next to one of the last three;
  sent beats `Verdict = Skip`. No schema or scoring bump. Not built: reply rate by sub-score band (PIPELINE.md §7
  L3). Open: run it after ~50 drafts.
- Archived: legacy-v1 (branch `v2-archive-legacy`, 2026-11-27). Every lead up to now was collected for a different
  niche and offer, so its send / skip / reply data would skew calibration for the new one. Nothing deleted:
  `scripts/archive_legacy.py` set Notion `Campaign = legacy-v1` on every page with no Campaign and Date Added
  before 2026-11-28 00:00 (+01:00); the cutoff means a re-run never tags new pages. Sync now writes
  `Campaign` = the run's niche name. `legacy-v1` pages are never drafted (`query_draftable`); `score-report` leaves
  them out unless `--include-legacy` or `--campaign legacy-v1`. Local runs moved from `data/runs/` to
  `data/archive/legacy-v1/` (not committed), so `--run <old id>` no longer finds them.
  Archived businesses can be collected again for a new campaign: the script also marks their `seen_domains.json`
  entries `legacy-v1` with the old page's Status / Outcome / Last Contacted (backup `.bak`). Collect and sync skip
  one only while its old page is Closed / Replied, has Outcome declined / won / replied / meeting / proposal, or
  was contacted within `notion.legacy_recontact_days` (90); otherwise sync creates a new page (Campaign = the new
  niche, `Notes` = `legacy-v1: <old page url>`). Duplicates are blocked only across non-legacy campaigns
  (docs/ARCHITECTURE.md §9). `data/rejected_domains.json` is unchanged (its one entry is a niche-independent gate).
- Outreach drafting v2 (branch `outreach-drafting-v2`): niche `sender_line` (replaces the sender clause in the prompt
  and validator; Serbian Viber keeps its own; `go` asks for it; `niches/dental-uae.yaml` added); either/or booking
  questions for dental / aesthetic; Serbian validator now rejects 2+ questions, lowercase Vi forms and links (Viber
  exempt where its format needs them); the plain praise line is replaced by a reason-for-writing opener, and the
  praise rule is stated once per prompt (`Rules.plain_praise` removed); examples files rewritten around the clause
  with a regression (`tests/test_examples_match_rules.py`) that validates every clinic example; `config.yaml` has an
  `outreach:` block (`first_offer: question`, `auto_draft_min_tier: B`). Open: `draft-notion --dry-run --limit 3` on a
  dental page and read the drafts.
- Next: step 11 (go-live gate, not code). Cleanup of the v3 score fields is now schema 15.

**Done**
- Phases 1-4: collect (OSM, Google Maps, manual CSV), enrich (contacts + Lighthouse), score, Notion sync with
  a local dedupe cache. Social Links are clickable links in Notion.
- Draft stage (now automatic after sync, v2 step 9; the `draft` command is gone): suggested channel plus one
  first message per qualified lead via the `claude` CLI, written to `Suggested Channel` / `Draft Message` with `Status = Queued`.
  Replaces the manual `draft-outreach` skill for queue / channel / first message. See docs/OUTREACH.md.
- Draft rules rewritten to the ONIX outreach instructions: praise only from your note, no ratings or
  "no site" remarks, question by business type, friendly-warning exception (docs/OUTREACH.md).
- Hand-made leads: `draft-notion` drafts for Notion pages with `Source = Manual` using the `SM Audit` column
  (docs/OUTREACH.md).
- Notion-first drafting: `run` / `batch` stop at sync; add `SM Audit` notes in Notion, then `draft-notion` drafts
  any page with a note (`--all`, `--redraft`). Examples file is split by channel and niche and filtered per lead.
- 77 existing Notion pages backfilled with drafts (`scripts/backfill_drafts.py`); 36 Social Links fixed
  (`scripts/fix_social_links.py`).
- Notion schema cleanup: `Testville` location removed, `Communication` / `Notes` / `Draft Message` /
  `Last Contacted` documented in the property descriptions.
- Removed the old lead-scrape and Google Sheets CRM workflow scripts from the separate `agent-swarm` repo.
- Collect skips leads already in the Notion cache (`--include-seen` to keep them); `discovery` enrich step looks for
  a website before a lead is called "no website".
- Maps grid mode (`maps.areas`, `--bbox`, `--no-grid`): ~3x leads per query where depth >1 is broken; collect prints
  new leads per category.
- `batch` command (`batches/*.yaml`): sequential runs, resumable. Draft stops cleanly when AI credits / usage limit
  run out (exit code 3, finished drafts kept, `run` doesn't sync undrafted leads, `batch` pauses and resumes at draft).

**To do (next, in order)**
1. Read about 10 drafts in Notion, edit the weak ones, and feed the edits back into the prompt / `config/outreach.{sr,en}.md`.
2. Make drafts more specific: many leads are beauty salons whose real presence is an Instagram / Facebook page,
   and the pipeline only reads their website. Capture the public bio and recent post captions in `enrich`
   (check each site's rules first), then regenerate the generic drafts.
3. Send the first batch by hand and log it in `Communication` (`YYYY-MM-DD · SENT · channel · text`,
   `YYYY-MM-DD · REPLY · text`) and `Last Contacted`.
4. Phase B, follow-ups: a `followup` stage that reads Notion (`Last Contacted`, `Communication`), writes the
   follow-up draft and `Follow-up date`, flags `Follow-up due`, and marks `Dead` on the next run without a
   reply. Only worth building once real messages are logged. Allowed writes stay: Status (Queued / Follow-up due /
   Dead), Suggested Channel, Draft Message, Follow-up date.
5. After the first real batch, tune the scoring weights against actual replies (Phase 3 / 6).

**Ideas (not committed to)**
- Reply drafts for the four response types (send / "we have a site" / no budget / price), driven by the
  `Communication` log. Needs approved price, reference and call slots in `config.yaml` `outreach`.
- Turn on link / named reference / price in first messages once approved (all off now, in `config.yaml`).
- Separate `Instagram` / `Facebook` URL columns in Notion for one-click DMs.
- Industry cleanup in Notion: drop unused options, decide on merging `beauty` and `hairdresser` (since v2 the
  `Industry` value is the niche name created in `go`).
- ~~Make `sync` update existing pages for cached leads, so `scripts/backfill_drafts.py` is not needed.~~ Done
  differently in v2 step 9: drafts are written to existing pages with `update_page`; the script is deleted.
- Parallel drafting (small thread pool) and an API-key fallback if volume outgrows the Claude plan limits.
- Trim the Notion default view (about 34 columns shown) to the 10 used daily.
- Fill `Contact Name` only in a later stage, once a lead replies (intentionally empty now).

## Phase 1 — Data collection

Goal: get a real, live dataset before optimizing anything downstream.
Lands as: `pipeline/schema.py` (the `Lead` shape), `pipeline/dedupe.py`
(domain normalization), `pipeline/collectors/{osm,maps,manual}.py`.

- [x] Run `collect_osm.py` against AGENCY's actual target areas/categories and
      sanity-check the output (does `leads.csv` actually look usable?)
      (Novi Sad dentists, 2026-07-16 — 23 raw leads, domains/emails/phones sane;
      OSM coverage is thin there, which is what the maps supplement is for)
- [x] Change `collect_osm.py` so location and categories are given as input when
      the script is run (CLI args or an interactive prompt), not just buried in
      `config.yaml` — makes it quick to re-target a new city/vertical per run
      (landed directly as `pipeline/runner.py collect --location ... --categories ...`)
- [x] Add `collect_maps.py` wrapping `gosom/google-maps-scraper` for categories/areas
      where OSM data is thin (use sparingly — gray area on Google's ToS), same
      runtime-input pattern as above
      (landed as `pipeline/collectors/maps.py`; needs the scraper release binary
      on PATH for live runs — parser is fixture-tested)
- [x] Add a `leads_manual.csv` path for LinkedIn/Clutch/referral leads gathered by
      hand, merged with the automated sources before `enrich.py` runs
      (landed as `pipeline/collectors/manual.py` + `leads_manual.csv.example`;
      `--source osm,manual` merges and dedupes in one run)
- [x] Since there are now three sources feeding one pipeline, this is the
      natural point to split into `pipeline/collectors/` per docs/ARCHITECTURE.md
      §6-7 rather than three more standalone scripts — each satisfies the
      same `Collector.collect(params) -> Iterable[Lead]` interface
      (built into `pipeline/collectors/` from the start — osm, maps, manual,
      each registered behind the `Collector` protocol)

## Phase 2 — Enrichment (contact data first, then audit)

Goal: know how to reach a lead before spending effort scoring their website.
Lands as: `pipeline/enrichers/contact.py` and `pipeline/enrichers/audit.py`,
each satisfying the `Enricher.enrich(lead: Lead) -> Lead` interface.

- [x] Notion schema already supports this data — `Primary Email`,
      `Additional Emails`, `Phone`, `Social Links`, `CMS`, `HTTPS`,
      `Mobile Friendly`, and the four Lighthouse breakdown scores all exist
      in AGENCY Leads Pipeline now, so this phase just needs to produce the data
- [x] Expand contact enrichment in `enrich.py` (-> `enrichers/contact.py`): pull
      phone numbers (regex) and social media links (LinkedIn, Instagram,
      Facebook, X) from the homepage/contact page, alongside the existing
      email scrape — and keep every email found, not just the first one
      (landed as `pipeline/enrichers/contact.py` behind the `Enricher`
      protocol; homepage + one kontakt page, robots.txt-checked; every email
      AND every phone number kept — `contact_phones` list, schema v3;
      runs via `python -m pipeline.runner enrich --run <run_id>`)
- [x] Only once contact data is gathered, run the website audit
      (-> `enrichers/audit.py`): install Lighthouse CLI
      (`npm install -g lighthouse`), replace the PageSpeed API call in
      `enrich.py` with a local `lighthouse <url> --output=json` run — same
      engine, no API key, no quota, plus accessibility, SEO, and
      best-practices scores (PageSpeed API only gave you performance)
      (landed as `pipeline/enrichers/audit.py`, runs second in the enrich
      chain; Lighthouse 12.8.2 installed; also sets https/cms/mobile_friendly
      from a cheap probe so dead sites don't cost a Lighthouse run)
- [x] Update `Audit Notes` to summarize contact-data completeness alongside
      all four Lighthouse categories, not just speed
      (`build_audit_notes` in `audit.py` — e.g. "1 emails, 2 phones, 3
      socials; LH perf 47 / a11y 88 / bp 68 / seo 92; https ok; cms:
      WordPress"; verified live on Novi Sad dentists, 2026-07-16)

## Phase 3 — Scoring refinement

Goal: the score should reflect real opportunity, not just what was easy to measure.
Lands as: `pipeline/scoring/scorer.py` — a pure function, `score(lead, weights)
-> lead`, no I/O — see docs/ARCHITECTURE.md §13 on why this is the highest-value
thing in the whole project to unit test.

- [x] Expand `website_audit_score` in `score.py` to weight accessibility/SEO/
      best-practices alongside performance (right now it's performance-only)
      (landed as `pipeline/scoring/scorer.py` — all four Lighthouse categories
      weighted per `config.yaml`, plus fixed scores for no-website and
      unreachable-domain leads and a `lead_type` field (schema v4) separating
      the new-build vs. redesign pitch; design rationale in docs/SCORING.md;
      runs via `python -m pipeline.runner score --run <run_id>`)
- [x] Add a manual "Intent Score" workflow: quick LinkedIn/news check on your
      top 20 candidates before final ranking, entered by hand
      (mechanism landed: `scorer.py` passes `intent_score` through untouched,
      and `runner.py score` carries hand-edited values in `scored.jsonl`
      forward across re-runs — workflow steps in docs/SCORING.md §5; the actual
      per-batch research stays manual by design)
- [x] Replace the blended `ICP Fit Score`/`Website Audit Score` model with
      hard qualification filters (industry + country, `qualification:` in
      `config.yaml`) plus two independent, explainable sub-scores —
      `Reachability Score` and `Opportunity Score` (renamed from
      `Website Audit Score`) — and a simpler `Total Score = Opportunity ×
      reachability-derived multiplier` (schema v6, `scoring_version` 3; see
      docs/SCORING.md for the full model)
- [ ] After the first real batch, tune the
      `scoring` v4 weights / tiers in `config.yaml`
      against which leads actually replied — don't guess the weights twice
      (tuning procedure in docs/SCORING.md §11)

## Phase 4 — Notion sync

Goal: scored leads land in the tracker without manual CSV wrangling every time.
Lands as: `pipeline/sinks/csv_sink.py` and `pipeline/sinks/notion_sink.py` —
see docs/ARCHITECTURE.md §6.1 for the exact `Lead` -> Notion property mapping
(multiple emails, social links, and Lighthouse breakdown don't map 1:1).

- [x] Decide the sync path: paste-to-chat bulk create (works today, zero setup)
      vs. a dedicated Notion integration token used directly from Claude Code
      (removes the manual step, needs a one-time free token setup)
      — integration token; `NOTION_TOKEN` in the gitignored `.env`, one-time
      setup in the README
- [x] Implement `to_notion_properties(lead)` in `notion_sink.py` per
      docs/ARCHITECTURE.md §6.1 — first email to `Primary Email`, the rest joined
      into `Additional Emails`, social links rendered as clickable links, Lighthouse
      categories flattened into their four separate score columns
      — plus `Additional Phones` and `Lead Type` properties added to the
      Notion database so multiple phones and the new_build/redesign split sync
- [x] Add a dedupe check — a local `seen_domains.json` cache refreshed
      periodically from Notion, not a live query per lead (per docs/ARCHITECTURE.md
      §9, this is what keeps sync fast once the database has a few hundred rows)
      — cache entry written after each successful create, so an interrupted
      batch resumes cleanly; `sync --sink notion --refresh-cache` rebuilds it
- [x] Confirm the Status field moves cleanly: Not started → Queued → Sent →
      Follow-up due → Replied → Closed — a `select` property (not Notion's
      native `status` type, which doesn't support option edits over the API);
      pages land as "Not started", the later stages are moved by hand in
      Notion during outreach (Phase 5)

## Phase 5 — Outreach handoff

Goal: turn a scored lead into a sent, personalized message with minimal typing.

- [x] Draft an outreach template that references the specific audit finding per
      lead — landed as the `draft` stage (docs/OUTREACH.md): one Serbian message per lead,
      a true observation in plain words (never Lighthouse numbers), one open question
- [ ] Send the first batch manually (no budget for a sequencer yet — Instantly/
      Smartlead free tiers are an option once volume justifies it)
- [ ] Log sent/replied status back into the Notion Status field by hand for now
      (log every message and reply in `Communication` in the documented format; Phase B depends on it)
- [ ] Phase B: follow-up drafts, `Follow-up due` and `Dead` tracking (see Status at a glance)

## Phase 6 — Feedback loop

Goal: the scoring model gets better every cycle instead of staying static.

- [ ] After 50-100 leads have gone through outreach, pull which ones replied
      and cross-reference their scores
- [ ] Adjust `scoring.opportunity`/`scoring.reachability` weights
      in `config.yaml` based on that data
- [ ] Re-run collection → enrich → score on a regular cadence (weekly/monthly)

## Rough timeline

- Week 1: Phase 1 + 2 (get real data flowing, then sharpen the audit)
- Week 2: Phase 3 (better scoring, once there's real data to tune against)
- Week 3: Phase 4 + 5 (sync + first real outreach batch)
- Ongoing: Phase 6

## Risks & constraints

- Overpass/OSM shares a public rate limit — don't hammer it with parallel queries
- Google Maps scraping sits in a ToS gray area — use as a supplement, not primary
- Realistic email hit rate without a paid data source: 40-60%, not 90%+

## Success metrics to actually track

- Leads collected per week
- % of leads with a verified (non-invalid) email
- Reply rate on sent outreach
- Time from "collected" to "Notion-ready, scored lead"
