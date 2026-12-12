# open-re-forecast

Open solar and wind forecasts against demand, state by state. India first (Rajasthan, Gujarat, Tamil Nadu), built to add countries one adapter at a time. Live 0-6 h satellite nowcast with ramp alerts, and a public daily accuracy score against official actuals. Free and open; pay only for more accuracy.

- What and why: `docs/spec.md`
- Milestones and goal lines: `docs/milestones.md`
- How it fits together: `docs/architecture.md`; scale plan: `docs/scale.md`; decisions: `docs/decisions/`
- Working rules for people and agents: `CLAUDE.md`
- Validation dossier: `docs/dossier/ideas/forecasting-vs-demand/`; source licences: `docs/dossier/shared-sources.md`

Folders: `data/sources` (one per source), `data/schema`, `layers`, `features`, `services/api`, `services/jobs`, `apps/web`, `docs/contracts`, `infra`. Each has a README saying what it does and how it fails.
