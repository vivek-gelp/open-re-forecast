# Release checklist (M9)

Launch target 15 Jan 2027. Tick only with a link or screenshot.

| Item | Status | Evidence / what is left |
|---|---|---|
| Code licence (permissive) | proposed | `LICENSE` (MIT), chosen to meet the spec's "permissive"; Vivek to confirm before the repo goes public |
| Data licence and attributions shown | done | `DATA_LICENSE.md`; footer and API `attribution` fields |
| As-of time on every number | done | issue time on the forecast page; `issue_time`, `published_at` in APIs |
| Uptime and staleness check | done | `health` workflow every 6 h, emails the owner on failure |
| Live forecast labelled unscored until truth flows | done | accuracy page, `scored: false` |
| Public daily scoring against actuals | open | M4: needs an allowed route to Grid-India data (Vivek's choice) |
| API rate limit | open | Vercel Firewall rate-limit rule on `/v1/*` (dashboard setting, Vivek) |
| Plant API token | open | `PLANT_API_TOKENS` in Vercel (Vivek's OK to create) |
| Error tracking | open | Vercel runtime logs now; Sentry or similar needs an account (Vivek) |
| Usage analytics | open | Vercel Web Analytics toggle (dashboard, Vivek) |
| Report wrong data | open | needs a public contact address or form (Vivek to choose) |
| Budget alert | open | Vercel spend alert (Hobby plan is free; set if upgraded) |
| Repo public | open | spec promises open code; repo is private (Vivek's call). Before it opens: (1) raw Grid-India files must not be in a public repo (derived numbers with attribution only), so delete this repo's leftover `truth-raw` branch (README only); raw files live in the private repo `open-re-truth-raw`; (2) real CEA reports used as test samples (`data/sources/cea_re/samples/`) must be replaced by synthetic workbooks of the same layout (derived numbers only may be published); (3) raw CEA files on `live-data` (`truth/raw/`) and the full `scores/latest.json` (per-day actuals) moved to the private data repo, since `live-data` turns public with the repo |
