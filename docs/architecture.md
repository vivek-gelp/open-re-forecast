# Architecture

```text
data/sources/*  ->  layers/*  ->  features/*  ->  services/api  ->  apps/web
 (fetch, raw)      (shaped data)  (models, scores)  (REST + MCP)    (screens)
                         ^
               services/jobs/* run the batch steps on a schedule and write results;
               the API and app only read results.
```

- One repository and one database for this product (Vivek, 10 Dec 2026: one repo per product, separate databases).
- Other products are reached only through their APIs or MCP servers, never shared code or a shared database:
  - Plants come from the renewables-globe plants API (column names follow its `data/schema/001_base.sql`: plant_id, country_code ISO3, state_code ISO 3166-2, technology, capacity_ac_mw, capacity_dc_mwp, connection, geom, as_of).
  - This product serves `plant-forecast/v1` to Plant Ledger and `weather/v1` to the globe (contracts in `shared/contracts/`).
- Stack: Python 3.12 for data and models; Supabase Postgres + PostGIS; FastAPI for REST and MCP on a container host; Next.js on Vercel for the web app; GitHub Actions for scheduled jobs until a trigger in docs/scale.md says otherwise.
- Public and customer data live in separate tables; customer rows carry customer_id with row-level security.
