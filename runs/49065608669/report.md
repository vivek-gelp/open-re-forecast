# Zone wind and solar backtest

Model zone-ws-1.0, ECMWF IFS, ECMWF AIFS and NOAA GFS 00Z runs, 2025-01-01 to 2026-12-10 (runs per model: {'ifs': 708, 'aifs': 652, 'gfs': 709}). Walk-forward by month, scored on the next local day. 'ours' is the blend (mean of the models' capacity factors). nMAE is mean absolute error as % of installed capacity; skill is the MAE cut vs the baseline. A series that does not beat persistence is not served. The TSO column needs the TSO to have published at least half the hours.

| Zone | Series | Hours | ours nMAE % | IFS alone | AIFS alone | GFS alone | persistence nMAE % | TSO nMAE % | skill vs persistence % | skill vs TSO % |
|---|---|---|---|---|---|---|---|---|---|---|
| DE | wind_onshore | 14761 | 2.94 | 2.94 | 3.58 | 3.42 | 11.91 | 1.77 | 75.3 | -66.2 |
| DE | wind_offshore | 14761 | 7.24 | 7.39 | 7.64 | 8.11 | 20.9 | 5.45 | 65.4 | -32.9 |
| DE | solar | 14761 | 1.19 | 1.25 | 1.29 | 1.29 | 2.25 | 0.72 | 47.0 | -64.6 |
| DE | wind_total | 14761 | 2.89 |  |  |  | 12.25 | 1.79 | 76.4 | -61.0 |
| DE | wind_solar_total | 14761 | 1.52 |  |  |  | 5.12 | 0.98 | 70.3 | -54.9 |
| FR | wind_onshore | 14731 | 4.51 | 4.56 | 5.38 | 5.09 | 16.32 | 3.49 | 72.4 | -28.8 |
| FR | wind_offshore | 14731 | 7.25 | 7.47 | 7.59 | 8.04 | 23.04 | 7.91 | 68.5 | 8.3 |
| FR | solar | 14731 | 3.66 | 3.65 | 3.56 | 3.91 | 4.18 | 2.43 | 12.5 | -50.9 |
| FR | wind_total | 14731 | 4.32 |  |  |  | 16.59 | 3.08 | 74.0 | -39.8 |
| FR | wind_solar_total | 14731 | 3.5 |  |  |  | 8.36 | 2.27 | 58.1 | -54.4 |
| NL | wind_onshore | 14761 | 5.62 | 5.68 | 6.18 | 6.7 | 20.05 | 5.73 | 72.0 | 2.1 |
| NL | wind_offshore | 14761 | 7.39 | 7.72 | 7.88 | 8.84 | 28.72 | 10.11 | 74.3 | 26.9 |
| NL | solar | 14761 | 3.67 | 3.76 | 3.84 | 3.8 | 5.78 | 3.87 | 36.5 | 5.2 |
| NL | wind_total | 14761 | 5.3 |  |  |  | 23.03 | 6.56 | 77.0 | 19.2 |
| NL | wind_solar_total | 14761 | 3.46 |  |  |  | 9.77 | 4.08 | 64.6 | 15.2 |
| BE | wind_onshore | 14761 | 5.33 | 5.53 | 5.99 | 5.98 | 18.2 | 4.34 | 70.7 | -22.8 |
| BE | wind_offshore | 14761 | 8.68 | 8.88 | 8.63 | 10.4 | 31.64 | 6.99 | 72.6 | -24.2 |
| BE | solar | 14761 | 3.41 | 3.45 | 3.55 | 3.8 | 5.83 | 2.1 | 41.5 | -62.3 |
| BE | wind_total | 14761 | 5.11 |  |  |  | 22.84 | 4.43 | 77.6 | -15.4 |
| BE | wind_solar_total | 14761 | 3.38 |  |  |  | 9.49 | 2.42 | 64.4 | -40.0 |
| AT | wind_onshore | 14761 | 7.14 | 7.52 | 8.21 | 8.88 | 23.83 | 7.02 | 70.0 | -1.7 |
| AT | solar | 14761 | 2.83 | 2.95 | 3.05 | 2.86 | 4.7 | 1.95 | 39.8 | -45.2 |
| AT | wind_solar_total | 14761 | 3.73 |  |  |  | 10.65 | 3.47 | 65.0 | -7.5 |
| CH | wind_onshore | 14761 | 8.49 | 8.28 | 10.02 | 8.73 | 14.88 | 8.73 | 42.9 | 2.6 |
| CH | solar | 14761 | 2.89 | 2.94 | 3.14 | 3.1 | 5.23 | 6.52 | 44.6 | 55.6 |
| CH | wind_solar_total | 14761 | 2.9 |  |  |  | 5.24 | 6.52 | 44.7 | 55.5 |
| CZ | wind_onshore | 14761 | 8.01 | 7.85 | 8.64 | 9.4 | 16.41 |  | 51.2 |  |
| CZ | solar | 14761 | 3.25 | 3.39 | 3.27 | 3.62 | 5.6 | 1.62 | 42.0 | -99.8 |
| CZ | wind_solar_total | 14761 | 3.32 |  |  |  | 5.77 |  | 42.5 |  |
| PL | wind_onshore | 14761 | 6.16 | 5.99 | 6.83 | 7.25 | 18.48 | 4.2 | 66.7 | -46.7 |
| PL | wind_offshore | 3121 | 14.54 | 14.51 | 14.31 | 14.99 | 18.63 | 10.5 | 22.0 | -38.4 |
| PL | solar | 14761 | 3.21 | 3.27 | 3.08 | 3.66 | 5.02 | 2.29 | 36.0 | -40.0 |
| PL | wind_total | 3121 | 6.44 |  |  |  | 19.77 | 3.55 | 67.4 | -81.7 |
| PL | wind_solar_total | 3121 | 4.18 |  |  |  | 8.58 | 2.17 | 51.3 | -92.6 |
| HU | wind_onshore | 14761 | 6.73 | 7.09 | 7.45 | 8.3 | 21.4 | 6.88 | 68.6 | 2.1 |
| HU | solar | 14761 | 3.74 | 3.87 | 3.68 | 4.18 | 5.83 | 2.73 | 35.8 | -36.9 |
| HU | wind_solar_total | 14761 | 3.75 |  |  |  | 6.04 | 2.78 | 38.0 | -34.7 |
| SI | solar (not served) | 14759 | 5.8 | 5.76 | 5.95 | 6.03 | 4.88 | 3.18 | -18.8 | -86.3 |
| DK | wind_onshore | 13876 | 5.13 | 5.37 | 5.64 | 6.37 | 22.17 | 6.01 | 76.9 | 14.4 |
| DK | wind_offshore | 13826 | 9.71 | 9.77 | 10.34 | 10.74 | 28.02 | 13.39 | 65.3 | 27.0 |
| DK | solar | 13180 | 4.24 | 4.23 | 4.19 | 4.57 | 6.4 | 3.17 | 33.7 | -33.3 |
| DK | wind_total | 13826 | 6.02 |  |  |  | 23.77 | 8.14 | 74.7 | 25.6 |
| DK | wind_solar_total | 13133 | 4.77 |  |  |  | 14.74 | 5.48 | 67.7 | 12.9 |
