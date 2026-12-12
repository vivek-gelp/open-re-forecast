# CLAUDE.md: open-re-forecast

## Purpose
Open solar and wind forecasts against demand, state by state (India first, country by country after), with a live satellite nowcast, ramp alerts and a public daily accuracy score. Free and open for everyone; paid only for more accuracy (plant-level calibrated forecasts, finer updates, SLA API). Scope lives in `docs/spec.md`; milestones in `docs/milestones.md`.

## Stack
Python 3.12 (data, models, jobs), Supabase Postgres + PostGIS (own database), FastAPI REST + MCP, Next.js on Vercel, GitHub Actions for CI and scheduled jobs. Other products (renewables-globe, plant-ledger, power-paper-trade) are reached only by API or MCP: no shared code, no shared database, and no copies of another product's data; each dataset has one owner that serves it live (docs/decisions/0001, 0016).

## Run and test
```
pip install -r requirements.txt
ruff check . && python scripts/check_readmes.py && python scripts/check_imports.py && python -m pytest -q
python -m services.research.backtest.run --out out   # needs network to zenodo.org and open-meteo.com
```
Data jobs that need hosts this environment blocks run on GitHub Actions (`spike` workflow) and publish to the `spike-results` branch.

## Folder rules
- Every data source, layer, feature, service and app is its own folder with a README having: Purpose; Inputs; Outputs; How to run and test; Depends on; How it fails; Data freshness; Owner and status (all eight everywhere; Data freshness may say n/a). CI fails otherwise.
- Layout: data/sources, layers, features, services/jobs/JOB (scheduled), services/research/STUDY (one-off studies and spikes), apps (apps/web/api holds the API and MCP functions); docs holds spec, architecture, decisions, contracts and the validation dossier (docs/dossier).
- Dependencies run one way: data/sources -> layers -> features -> services -> apps.
- Import a folder only through its `__init__.py`, never its internals. `scripts/check_imports.py` enforces this and the tier order in CI.
- A feature can be removed by deleting its folder. Tests and sample data live in the folder they test.
- Every record carries country_code, source_id and as_of. New source or country = new adapter folder.

## Build rules
- One milestone or one coherent feature per pull request; build and test locally, push when the batch is ready, and fold review fixes into one push (Vivek, 12 Dec 2026; docs/decisions/0015). Opened as drafts and reviewed before merge. Nothing merges to main without review.
- Tests with real sample files for every parser and calculation; one smoke test per screen; a bug fix starts with a failing test.
- Secrets in environment settings, never in the repo.
- A preview link per pull request through `site-preview` (m*-* and fix/** branches only; see docs/decisions/0012); production changes only by merging to main.
- Data: keep raw, cleaned and served data apart; store raw files untouched with fetch date and URL; validate row counts, required fields and ranges on ingest and stop on failure; every number shows source and as-of; PDF extraction checked against the PDF's own totals.
- Licences: Open-Meteo free API and AGPL code never in the live or paid product. Grid-India/CEA/GEM: publish derived numbers with attribution only.
- Forecasts are batch jobs that write results with model_version; the API and app only read.
- A milestone is done when tests pass and the deployed preview shows it, with a link or screenshot.
- One thread per milestone, started from the spec and this file.
- Decisions a later session would have to ask again go into `docs/decisions/`. Dropping a rule needs its reason written there.
