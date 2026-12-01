# Project Instructions

This is the AGENCY lead pipeline: a single-operator, zero-budget lead generation
tool. Collect businesses from free sources → enrich with contact data and a
website audit → score for outreach priority → land in Notion.

## Current state

Phases 1-4 (collect, enrich, score, Notion sync) and automatic outreach drafting (after sync) are built and in use.
Not built yet: follow-ups / Dead tracking (Phase B); the feedback loop is only the `score-report` tables (no automatic retune). docs/ROADMAP.md has the
current Done / To do / Ideas list at the top — keep it updated when work ships. Build new stages into
the target module structure (`pipeline/collectors/`, `pipeline/enrichers/`, `pipeline/drafting/`, etc.),
not as standalone scripts.

## Stack

- Python 3.12+ (dataclasses, `Protocol` interfaces), no framework
- JSONL files under `data/runs/<run_id>/` as the internal data store — no database
- Lighthouse CLI (local `npm install -g lighthouse`) for website audits — not the PageSpeed API
- Overpass API (OSM), gosom/google-maps-scraper, and manual CSV as collectors
- Notion API as the output sink (Phase 4)
- `config.yaml` for defaults; CLI args override at runtime; secrets in a gitignored `.env`

## Commands

All stages run through one CLI entrypoint (`pipeline/runner.py`):

- `python -m pipeline.runner collect --source maps --market serbia --niche-file <niche.yaml> --location "..."` — collect leads. Market (preset in `config.yaml` `markets:`) and niche (name, search_terms, phrase, osm_tags for osm…) are required; see docs/COLLECTION.md §1.1
- `python -m pipeline.runner enrich --run <run_id>` — contact enrichment, then website audit
- `python -m pipeline.runner enrich --run <run_id> --only audit --rescan [--limit N]` — re-run only the audit (probe signals + Lighthouse) on an enriched run, e.g. one enriched before schema v11; contact data kept, run `score` again after
- `python -m pipeline.runner score --run <run_id> [--market <id>]` — scorer v5 (v4 layout, docs/plan/v2/PIPELINE.md §3; v5 = "no reviews yet", docs/SCORING.md changelog): L0 gates (disqualified leads are kept in JSONL, never synced, keys go to `data/rejected_domains.json`), then Need / Viability / Reach → priority → tier A–D with `score_reasons`. Market and niche come from the run manifest; `--market` only for runs collected before markets existed. Old runs: `enrich --only audit --rescan` first, or audited leads lose the signal-based Need items
- Drafting is automatic (docs/OUTREACH.md, script_edits.md §11): `run` / `batch` / `go` Lead Gen draft after sync — this run's pages at Tier ≥ `outreach.auto_draft_min_tier` (B), one first message via `claude -p` in the market's language (rule sets `pipeline/drafting/rules_{sr,en}.py`, examples `config/outreach.{language}.md`, `outreach.first_offer`), praise from SM Audit → `profile_facts` → a truthful reason-for-writing opener ("no concrete detail found" in the draft note); a niche's `sender_line` sets the sender clause. No prompts in run/batch; failed validation → Status `Draft failed`; out of credits → rest left undrafted, exit 3. `outreach.auto_draft: false` turns it off
- `python -m pipeline.runner draft-notion [--limit N] [--redraft] [--company X] [--dry-run] [--yes]` — catch-up drafting for Notion pages with no draft yet: Qualified, Status Not started, Verdict not Skip, Tier empty or ≥ `outreach.auto_draft_min_tier` (B); `SM Audit` optional; pages synced by a run are drafted from their JSONL row (profile_facts, niche question); pages without Market/Industry are skipped and reported; `--redraft` overwrites drafts; writes when `outreach.auto_draft` is on (`--dry-run` previews, `--yes` needed only when it is off)
- `python -m pipeline.runner audit-report --run <run_id> [--domain X] [--min-tier C] [--rescan] [--force]` — one-page audit per qualified lead (top 3 Need items, "what already works") in the market's language, from the stored audit (`--rescan`: fresh, via `pipeline/audit.py`); writes `reports/<domain>.md` + `.html` in the run folder, keeps a hand-edited .md unless `--force`; skips no-site / dead / fine sites; docs/OUTREACH.md
- `python -m pipeline.runner sync --run <run_id> --sink notion [--min-tier C]` — push qualified leads at tier ≥ `--min-tier` (default C) to Notion
- `python -m pipeline.runner sync --sink notion --rescore [--run <run_id>] [--limit N]` — update only the score properties (Tier, Priority, Score Reasons, Qualified, Lead Type, Audit Notes) on existing pages; without `--run`, the latest v4 row of every run; see docs/EXPORT.md §3.4
- `python -m pipeline.runner score-report [--market <id>] [--niche <name>] [--campaign <name>] [--include-legacy] [--min-band N]` — read-only calibration tables from Notion + the latest JSONL row per page: send/skip rate by tier / lead_type / market / niche / confidence, `Skip Reason` counts, reply/meeting rate by tier / market / niche / channel (channel from the latest `· SENT ·` line in Communication), the A/B rule for markets and niches; "not enough data" under `score_report.min_band` (30); `Campaign = legacy-v1` pages left out by default (never drafted either); docs/SCORING.md §11
- `python -m pipeline.runner go [--source ...] [--limit N] [--yes]` — interactive: pick Lead Gen / Draft Outreach, then prompts (Lead Gen: market (preset or new), niche (created, or copied from an earlier run), source, OSM tags if osm, location; Draft Outreach: page scope, limit), then runs (Lead Gen ends with the automatic draft step; `--yes` skips the Start? confirm)
- Maps leads: depth >1 is broken, so a location in `maps.areas` (or `--bbox`) runs in grid mode automatically; `--no-grid` disables — see docs/COLLECTION.md §3
- `python -m pipeline.runner batch --file batches/<name>.yaml [--dry-run] [--pause-s N]` — runs the listed `run` entries one after another (each entry needs `market` and a full `niche` block; all are validated before the first runs); one failure doesn't stop the rest; running out of AI credits doesn't either (later entries sync without drafting, exit 3; `draft-notion` drafts the rest later). Finished entries are recorded in `data/batches/<name>.json`
- Every command accepts `--limit N` — use it as a dry run before spending rate-limit budget on a full batch
- `pytest` — run tests

## Architecture

- Four stages — collect, enrich, score, sink — each callable and testable on
  its own. A stage is a function of a list of leads, not a script with side
  effects scattered through it.
- One canonical `Lead` dataclass in `pipeline/schema.py` flows through every
  stage. Never re-invent the record shape per script. Bump `schema_version`
  when fields change; bump `scoring_version` when the weighting formula changes.
- New collectors/enrichers/sinks implement the small protocols in each
  package's `base.py` (`Collector`, `Enricher`, `Sink`) and get registered —
  `runner.py` does not change.
- Degrade, don't crash: a missing email, unreachable site, or failed
  Lighthouse run is data (`Lead.errors` + a `status` value), not an exception
  that halts the batch.
- Dedup key is the normalized domain (no scheme, no `www.`, lowercase),
  computed only in `pipeline/dedupe.py`. Re-runs must be idempotent: enrich
  skips leads already `status: enriched`; Notion sync checks a local
  `seen_domains.json` cache, never a live Notion query per lead. `legacy-v1` cache
  entries block only while their old page is Closed / Replied / has a blocking Outcome
  or is inside the `notion.legacy_recontact_days` cooldown; otherwise the business is
  collected again and gets a new page linking the old one (docs/ARCHITECTURE.md §9).
- Scoring (`pipeline/scoring/scorer.py`) is a pure function with no I/O.
  Keep it that way.
- JSONL is the source of truth; CSV is a human-readable sink view, never the
  internal format.
- Every run writes a `manifest.json` (config snapshot, counts, timestamps) —
  keep it accurate; it's the only observability this project has.
- Enrichers return a new `Lead`; they don't mutate in place.

## Documentation

For deeper context, consult these before guessing:

- `docs/ARCHITECTURE.md` — full data model, module structure, stage protocols, run lifecycle, dedup/idempotency rules
- `docs/ARCHITECTURE.md` §6.1 — the exact `Lead` → Notion property mapping (emails, social links, Lighthouse flattening); keep it in one function, `to_notion_properties()`
- `docs/ROADMAP.md` — status at a glance (done / to do / ideas), the six phases, and checkbox status; update both as work ships
- `docs/OUTREACH.md` — the draft stage: channel rules, message rules, settings, what is written to Notion
- `docs/SCORING.md` — the "why" behind every scoring weight, the fit/opportunity split, the manual intent workflow, and how to retune after real reply data
- `config.yaml` — market presets and scoring v5 weights / gates / tiers (safe to commit; secrets are not)

## Testing

- Scoring is the highest-value thing to test: hand-built `Lead` objects and
  known weights, no mocks. A scoring bug silently misprioritizes every lead.
- Dedup: table of domain variants in, one canonical key out.
- Collectors/enrichers: test against saved fixtures in `tests/fixtures/`
  (sample Overpass JSON, sample HTML pages) — never live network calls in
  the test suite.

## Don't do

- Do not run parallel/concurrent Overpass queries — it's shared public infrastructure with a shared rate limit.
- Do not scrape a contact page without checking `robots.txt` first.
- Do not use the Maps scraper as a primary source — ToS gray area, supplement only.
- Do not collapse `contact_emails` to a single email — keep every address found.
- Do not add I/O, network calls, or config loading inside `scorer.py`.
- Do not commit anything under `data/` or any `.env`/secrets file.
- Do not add default niches anywhere (config, code, batch fallbacks): a niche is always created in `go` or spelled out in full (`--niche-file`, batch `niche:`). Markets are presets in `config.yaml`; the country always comes from the run's market.
- Do not build for hypothetical scale (job queues, databases, web UI, schedulers) — docs/ARCHITECTURE.md §14 lists the signals that would justify it; none are true yet.
