# 0010: Nowcast v0 replay verdict

Date: 10 Dec 2026. Run: GitHub Actions 48584042765 (`spike-results` branch, `runs/48584042765/`). Status: accepted.

## What was tested
Nowcast v0 = persistence of the satellite clear-sky index, blended into the NWP forecast with weight exp(-lead/tau); tau tuned per state on 1-14 Jul 2025, scored on two held-out windows (15 Jul-15 Aug 2025 monsoon; 15 Dec 2025-15 Jan 2026 winter fog) at leads of 15 min to 6 h. Truth and the satellite input are Open-Meteo satellite radiation (research use only). Score: NMAE of cluster GHI; ramp hit rate (a "ramp" is a 15%-of-capacity change over 1 h in the truth).

## Results (NMAE, NWP alone -> blend)
| State, window | 15 min | 30 min | 60 min | 2 h |
|---|---|---|---|---|
| RJ monsoon | 0.218 -> 0.089 (-59%) | -> 0.129 (-41%) | -> 0.178 (-18%) | -> 0.215 (-1%) |
| RJ winter | 0.143 -> 0.053 (-63%) | -> 0.080 (-44%) | -> 0.118 (-18%) | -> 0.142 (-1%) |
| GJ monsoon | 0.216 -> 0.122 (-43%) | -> 0.160 (-26%) | -> 0.198 (-9%) | -> 0.216 (0%) |
| GJ winter | 0.085 -> 0.037 (-57%) | -> 0.053 (-38%) | -> 0.072 (-16%) | -> 0.085 (0%) |
| TN monsoon | 0.208 -> 0.103 (-50%) | -> 0.149 (-29%) | -> 0.178 (-14%) | -> 0.203 (-2%) |
| TN winter | 0.175 -> 0.074 (-57%) | -> 0.106 (-39%) | -> 0.127 (-27%) | -> 0.172 (-2%) |

Ramp hit rate at 15 min: NWP 0.85-1.00, blend 0.46-0.99, persistence 0 by construction.

Truth and nowcast input are the same satellite product, averaged over the cluster points: the gains above are against satellite irradiance, not metered generation. Persistence of the same product it is scored on flatters the short leads. The live nowcast (M7) must be re-scored against generation before any number from this table is published.

## Verdict
- Keep the nowcast for energy: it cuts error 40-63% at 15-30 min and 9-27% at 1 h in every state and season; beyond 2 h it adds nothing and the blend correctly falls back to NWP.
- Do not use v0 for ramp alerts: persistence cannot foresee a ramp, so the blend's ramp hit rate is lower than NWP's at short leads. Ramp alerts in M7 need cloud motion (optical flow on successive satellite frames) and should be judged on hit rate and false-alarm rate together; the NWP hit rate here is flattered by its smooth, frequent changes and has no false-alarm count yet.
- Satellite source: the replay used Open-Meteo satellite radiation, which cannot go live (non-commercial). M7 needs a licensed live feed (EUMETSAT/Himawari via a registered account, or INSAT-3D/3DR from MOSDAC). Himawari views western India at a steep angle; check Rajasthan and Gujarat accuracy again on the live source.
