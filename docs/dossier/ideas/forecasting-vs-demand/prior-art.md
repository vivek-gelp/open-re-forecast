# Prior art (checked 10 Dec 2026)

| Tool | Does | Gap |
|---|---|---|
| India Energy Atlas (energymap.in) | Grid map, 15-min state demand, demand forecast 35 states, IEX price forecast, MCP; free tier, paid from Rs 399/mo | No solar/wind forecast, no residual load |
| Manikaran and other QCAs | Plant forecasts/schedules, 95+ GW | Private, per plant |
| Open Climate Fix Quartz | Wind/solar forecasts for a Rajasthan operator, Adani Khavda; DeepMind WeatherNext | No public state gap view |
| Solcast grid aggregations | Satellite solar summed per area, up to 14 days | Solar only, no demand |
| Ember India explorer | Monthly state generation, CC BY | History only |
| RE-FUSED, india-grid-pulse, TrustBridge scrapers | Grid-India PSP to tables | Actuals only; backtest data |

## Added 10 Dec (Vivek asked for full competitor list)
| REConnect Energy | Plant forecasting + cloud nowcasting 0-3 h (EU satellites, INSAT-3DR, ground GHI) | Private; we go to 6 h and public |
| NIWE (ex C-WET) | State wind forecasts TN (2015), GJ, KA (2018); 85-95% blocks in band DA, 90-98% intraday (2019 newsletter); 108 wind masts | Partner/data source |
| Solargis | Global solar; own satellite CMV 0-3 h (15 min over Asia), ECMWF/GFS/ICON/HRRR to 14 d | Paid |
| Xweather/Vaisala | Regional wind/solar for traders, North America only | Paid |
| Electricity Maps | Renewable share/carbon forecasts 150+ zones, 15% MAE Germany | Paid API, free tier |
Full table in the scorecard doc. Model proposed: open public layer (state/country forecasts, nowcast, accuracy, permissive code, CC BY derived data) + paid (plant-level with own meter data, finer grid, SLA API, premium inputs, studies).
