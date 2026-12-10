# 0005: Weather blend, nowcast inputs and truth data

Date: 10 Dec 2026. From the rival tools and data sources briefing (https://claude.ai/artifact/1UW34QNJTiEqoi9nT2w41v), sections 6 and "What each product should use". Vivek asked for its findings to go into each product.

- 3 h to 2 days: blend ECMWF IFS, ECMWF AIFS, DWD ICON and NOAA GFS, weighted by each model's recent error per state/site. Research via Open-Meteo (`models=ecmwf_ifs025,ecmwf_aifs025,icon_global,gfs_seamless`); training on its Historical Forecast API (runs as issued). Live and paid product pulls ECMWF, GFS and ICON directly (free for commercial use) or uses a paid Open-Meteo plan. Applies from M2; each model is its own `data/sources/` adapter.
- 0 to 3 h nowcast: start with Open-Meteo satellite radiation (Himawari-9, 5 km, 10 min, ~30 min delay, archive from 2015) for the M3 replay. Then our own cloud-motion model on Himawari + INSAT-3DS (MOSDAC) for 0-6 h.
- To apply for (needs Vivek): Google WeatherNext 3 access (form, 5-7 days; history over 1 h old CC BY 4.0) and IMD API registration. Aurora 1.5 (open weights) is an option to fine-tune later.
- Baselines: Quartz Solar Forecast (MIT) is UK-trained, retrain on Indian data before comparing; OpenSTEF (MPL-2.0) as the demand baseline in M5.
- Truth: Grid-India reports, RE-FUSED (state RE to 18 Nov 2025), Mendeley y58jknpgs8 (hourly all-India, CC BY 4.0, Sep 2021 - Jun 2025) for 15-min/hourly shape.
- Scoring: the accuracy page reports per-15-min-block error in percent and, for plant forecasts, in rupees of DSM deviation charges.

## Added: can our jobs reach Indian government sites? (unconfirmed)
Grid-India, CERC, MERIT, Vidyut PRAVAH and data.gov.in refused connections from the country register thread's host. ctuil.in worked from a default GitHub-hosted runner. Nobody has tested the five from GitHub Actions yet. Before M4, run a reachability probe from Actions; only if it fails, use an India-hosted runner (small VM in an Indian region or a self-hosted runner). The project-wide source register is renewables-globe `data/registry/sources.csv` (contract `docs/contracts/sources-v1.md`), read through its API.
