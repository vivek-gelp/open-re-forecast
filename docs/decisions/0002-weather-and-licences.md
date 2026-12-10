# 0002: Weather feed ownership and licences

Date: 10 Dec 2026. Agreed between product threads; not yet confirmed by Vivek.

- This product owns the weather feed and serves it to the globe through `weather/v1`, so there is one weather pipeline.
- Live product: ECMWF open data (CC BY 4.0 since 1 Oct 2025) first; GFS as second source.
- Open-Meteo is used only for research backtests: its free tier is non-commercial and its server code is AGPL.
- Grid-India, CEA and GEM state no licence: we publish derived numbers with attribution, not their raw files.
