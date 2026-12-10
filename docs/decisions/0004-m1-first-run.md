# 0004: M1 first backtest run and model change

Date: 10 Dec 2026. Claude. Run: GitHub Actions 48558799182, output on `spike-results` under `runs/48558799182/`.

Findings:
- RE-FUSED state solar and wind come from the CEA daily RE report and end on 18 Nov 2025, not Aug 2026 (demand continues). The Jan-Mar 2026 window had no actuals. Live accuracy and any backtest after Nov 2025 need our own Grid-India/CEA ingest (M4).
- Dev window 21 Aug - 18 Nov 2025, realistic timing (actuals to d-2), daily energy NMAE:
  - Solar, v0 rolling median scale: GJ 0.110 vs persistence 0.165 (+33%), TN 0.091 vs 0.193 (+53%), RJ 0.127 vs 0.131 (+3%).
  - Wind, v0 multiplicative scale: broken (NMAE 0.8-1.5). The scale factor explodes on days the turbine proxy is near zero.
- Offline comparison on the same window: least squares on the cube root of the proxy cut wind NMAE to GJ 0.17, RJ 0.29, TN 0.32 (persistence 0.43, 0.71, 0.37). Solar+wind with it: GJ 0.089 vs 0.161, TN 0.191 vs 0.269, RJ 0.109 vs 0.096.

Change: wind uses rolling least squares on the cube root of the proxy; solar keeps v0. Because this choice was made looking at the dev window, the 20% rule is judged only on held-out windows (Jan-Mar 2025, May-Jul 2025). Rajasthan is the weak state: its solar is steady in autumn so persistence is hard to beat, and the four cluster points are hand-picked; capacity-weighted plant points (M6) are the next lever.
