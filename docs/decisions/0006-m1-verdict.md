# 0006: M1 spike verdict

Date: 10 Dec 2026. Claude (recommendation; Vivek decides). Run: GitHub Actions 48562713332, output on `spike-results` under `runs/48562713332/`.

Daily solar+wind energy, day-ahead with realistic timing (actuals up to d-2), held-out windows the model was not tuned on. NMAE, and skill vs persistence (rule: at least 0.20):

| State | Jan-Mar 2025 | May-Jul 2025 |
|---|---|---|
| Rajasthan | 0.072 vs 0.115, skill 0.38 | 0.096 vs 0.150, skill 0.36 |
| Gujarat | 0.077 vs 0.262, skill 0.71 | 0.111 vs 0.208, skill 0.47 |
| Tamil Nadu | 0.076 vs 0.192, skill 0.61 | 0.103 vs 0.119, skill 0.14 (fails) |

Weather: Open-Meteo archived ECMWF IFS 0.25 day-ahead runs (previous-runs API, no fallbacks used).

Reading:
- 5 of 6 state-windows pass, most by a wide margin. Typical daily error is 7-11%.
- Tamil Nadu in the south-west monsoon fails: its wind is steady day to day, so persistence is strong (0.12), and our wind error (0.125) is no better.
- The model is deliberately simple (one ECMWF run, hand-picked points, no capacity data), so this is a floor, not a ceiling.

Recommendation: GO to M2 for Rajasthan first, as planned. Make the one allowed change for Tamil Nadu monsoon wind in M2/M6: the multi-model weather blend (decision 0005) and capacity-weighted wind points; re-run the TN May-Jul window; if still under 0.20, show TN wind with persistence as the published baseline and say so on the accuracy page.
