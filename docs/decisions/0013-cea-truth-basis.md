# 0013: Score against CEA's geographic basis

Date: 11 Dec 2026. Status: decided (Claude, under Vivek's standing go-ahead for this build; publishing waits on this PR's review).

## Question
CEA's Daily Renewable Generation Report prints two state totals:
- "Generation" is everything in the state's geography, central (ISGS) plants included.
- "State-Wise" is the state control area only.

They differ a lot. On 9 Dec 2026, Rajasthan solar was 159.4 MU on one basis and 34.76 MU on the other. The live forecast was calibrated on RE-FUSED, so its scores must use whichever basis matches RE-FUSED.

## Check
`services/research/basis_check` covers 1 Oct to 15 Nov 2025, the last weeks before RE-FUSED ends. It compares both CEA bases with RE-FUSED (`re_all_solar_gwh`, `re_all_wind_gwh`) for RJ, GJ and TN. GitHub Actions run 48640956921; output in `spike-results:runs/48640956921/basis_check.json`.

Each cell is the mean of CEA divided by RE-FUSED, then the mean absolute percentage error, over 39 days.

| State | Geographic solar | Geographic wind | Control area solar | Control area wind |
|---|---|---|---|---|
| RJ | 1.000, 0.0% | 1.000, 0.0% | 0.259, 74.1% | 0.639, 36.1% |
| GJ | 1.000, 0.0% | 1.000, 0.0% | 0.634, 36.6% | 0.569, 43.1% |
| TN | 1.000, 0.0% | 1.000, 0.0% | 0.954, 4.6% | 0.506, 49.4% |

The geographic basis is RE-FUSED to the digit, on every day, for every state and technology. RE-FUSED is built from this same CEA sheet.

## Decision
- `PUBLISH_BASIS = "geographic"`. Live scores are published on that basis.
- The page names it as "all plants in the state", with CEA attribution.

## What this does not settle
- RE-FUSED and CEA geographic are the same source, so this proves consistency with calibration, not independent accuracy of the truth itself. Grid-India PSP (decision 0011, route 1) is still the target truth. When it arrives, check its basis against this one before switching.
- Days the check could not use (they are skipped in live scoring the same way):
  - 4 days missing;
  - 14 Oct 2025 in the flat no-totals layout (`LayoutError`);
  - 14 and 15 Nov 2025, where the Generation sheet's regions add up to about 6 MU more than its own All India row (649.79 against 643.48, and 667.34 against 661.35).

  If the live job meets a day like those Nov days, it stops (`ParseError`), by the ingest rule. If that recurs, the fix is a reviewed change that skips such a day and lists it, not a looser tolerance.
