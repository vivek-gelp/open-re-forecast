# Scale plan

Design for 100x the first load; build only for the first load. Upgrade only when the trigger is measured.

| What grows | Day-one choice | Trigger for upgrade |
|---|---|---|
| Data volume (forecast blocks) | Postgres tables partitioned by issue month; raw files in object storage, never in the DB | Any table over 50 M rows or query p95 over 300 ms |
| Weather grids | Store only state/plant aggregates, not full grids; grids cached as files for 48 h | A paying need for gridded output |
| Users | Stateless API; public responses cached at the CDN for 5-15 min | Over 50 req/s sustained or CDN hit rate under 80% |
| Countries and sources | Every record carries country_code and source_id; each source is an adapter folder with fetch/parse/validate | New country = new source folder + config |
| States | State list and points are config, not code | Over 40 areas: move points to the globe plants API (already planned) |
| Features | Each feature behind its folder entry point and a FEATURE_* switch | n/a |
| Paying customers | customer_id on every private row, RLS in DB, separate tables from public | First paying customer |
| Jobs | Idempotent, keyed by (source, issue_time); fetch log table | GitHub Actions minutes over budget or jobs over 10 min: move to a worker host |
| Models | Batch jobs write results with model_version; app only reads | Nowcast inference over 5 min per run: GPU worker |
| Cost | Monthly budget with alert at 80% | Alert fires |
| Reliability | Error tracking, uptime check on API, daily backup, stale-source alert when a source is over 2x its update period old | First paid SLA |
| People | README per folder, decisions in docs/decisions, review on every PR | Second contributor |
