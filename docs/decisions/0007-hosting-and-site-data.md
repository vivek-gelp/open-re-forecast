# 0007: Hosting and how data reaches the site (v1)

Date: 10 Dec 2026. Claude, under Vivek's go-ahead to build the whole product.

- Forecast jobs run on GitHub Actions (they can reach ECMWF and NOAA; this workspace cannot, and no secrets can be set from here).
- Every issued forecast is kept on the `live-data` branch (`forecast/history/`), so it can be scored later against actuals.
- The public site is static HTML/JS (no build step) on Vercel. The `live` workflow rebuilds a `site` branch from main's `apps/web` plus the newest `latest.json`; Vercel deploys that branch as production. Code still reaches production only by merging to main; the job adds data only. Runs from `m2-*` branches publish to `site-preview`.
- This keeps day one to zero secrets and zero servers. Triggers to move on (docs/scale.md): paying API customers or more than 50 req/s -> API service + Supabase (decision 0001 still stands for that stage).
- Next.js is not used yet: the static site covers v1 screens; revisit when screens need server rendering or auth.
