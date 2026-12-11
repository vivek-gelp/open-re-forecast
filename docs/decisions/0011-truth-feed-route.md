# 0011: How Grid-India actuals reach the scoring job

Date: 10 Dec 2026. Decided by Vivek.

## Context
Public accuracy scoring needs Grid-India's daily PSP report (state solar, wind and demand). grid-india.in, report.grid-india.in and its CDN refuse connections from GitHub runners and from this build environment. A fetch through a Vercel function in Mumbai would work technically, but it would route around a block that Grid-India chose, so we don't do it.

## Decision
1. A small daily job runs on Vivek's computer in India (`services/jobs/grid_india_pc`). It downloads the public report and uploads the untouched file to the private data-only repo `vivek-gelp/open-re-truth-raw` (Vivek approved creating it), with a token that can write only there, because a push to this repo's unprotected `main` deploys production. Parsing and scoring run in GitHub Actions from there.
2. In parallel, Vivek asks Grid-India (NLDC) for machine access: an API key, or allow-listing our fetch server. If they grant it, the fetch moves to Actions and the PC job is retired.
3. Backup: CEA and NPP daily reports, which are reachable from GitHub runners, score the forecast on days when the Grid-India file is missing. Every score records which source it came from.

## Consequences
Scores depend on Vivek's computer running at least every few days; each run checks the last 7 days. The health check should flag when truth data is more than 3 days old (to add with the parser). Raw files keep their URL, fetch time and sha256, so a score can always be traced to its file.
