# Zone wind and solar backtest

Model zone-ws-1.0, ECMWF IFS, ECMWF AIFS and NOAA GFS 00Z runs, 2025-01-01 to 2026-12-09 (runs per model: {'ifs': 708, 'aifs': 652, 'gfs': 708}). Walk-forward by month, scored on the next local day. 'ours' is the blend (mean of the models' capacity factors). nMAE is mean absolute error as % of installed capacity; skill is the MAE cut vs the baseline.

| Zone | Series | Hours | ours nMAE % | IFS alone | AIFS alone | GFS alone | persistence nMAE % | TSO nMAE % | skill vs persistence % | skill vs TSO % |
|---|---|---|---|---|---|---|---|---|---|---|
| DE | failed: ValueError('Given date string "10.2002" not likely a datetime') | | | | | | |
| FR | wind_onshore | 14707 | 4.5 | 4.56 | 5.37 | 5.08 | 16.24 | 3.49 | 72.3 | -28.6 |
| FR | wind_offshore | 14707 | 7.44 | 7.66 | 7.79 | 8.25 | 23.61 | 8.11 | 68.5 | 8.3 |
| FR | solar | 14707 | 3.66 | 3.65 | 3.57 | 3.91 | 4.19 | 2.43 | 12.5 | -50.9 |
| FR | wind_total | 14707 | 4.32 |  |  |  | 16.57 | 3.09 | 73.9 | -39.5 |
| FR | wind_solar_total | 14707 | 3.5 |  |  |  | 8.34 | 2.27 | 58.0 | -54.2 |
| NL | wind_onshore | 14737 | 5.62 | 5.69 | 6.19 | 6.7 | 20.02 | 5.74 | 71.9 | 2.1 |
| NL | wind_offshore | 14737 | 7.39 | 7.72 | 7.89 | 8.84 | 28.67 | 10.13 | 74.2 | 27.0 |
| NL | solar | 14737 | 3.68 | 3.76 | 3.84 | 3.8 | 5.79 | 3.88 | 36.5 | 5.2 |
| NL | wind_total | 14737 | 5.31 |  |  |  | 22.99 | 6.57 | 76.9 | 19.2 |
| NL | wind_solar_total | 14737 | 3.47 |  |  |  | 9.76 | 4.09 | 64.5 | 15.2 |
| BE | wind_onshore | 14737 | 5.32 | 5.51 | 5.98 | 5.96 | 18.14 | 4.33 | 70.7 | -22.7 |
| BE | wind_offshore | 14737 | 8.68 | 8.88 | 8.64 | 10.41 | 31.59 | 6.99 | 72.5 | -24.2 |
| BE | solar | 14737 | 3.42 | 3.45 | 3.56 | 3.8 | 5.84 | 2.1 | 41.5 | -62.4 |
| BE | wind_total | 14737 | 5.1 |  |  |  | 22.78 | 4.42 | 77.6 | -15.4 |
| BE | wind_solar_total | 14737 | 3.39 |  |  |  | 9.47 | 2.42 | 64.3 | -40.0 |
| AT | wind_onshore | 14737 | 7.14 | 7.52 | 8.2 | 8.88 | 23.78 | 7.02 | 70.0 | -1.7 |
| AT | solar | 14737 | 2.83 | 2.95 | 3.06 | 2.87 | 4.71 | 1.95 | 39.8 | -45.2 |
| AT | wind_solar_total | 14737 | 3.73 |  |  |  | 10.63 | 3.47 | 64.9 | -7.5 |
| CH | wind_onshore | 14737 | 8.45 | 8.24 | 9.98 | 8.7 | 14.89 | 8.71 | 43.6 | 3.8 |
| CH | solar | 14737 | 2.9 | 2.95 | 3.14 | 3.1 | 5.23 | 6.53 | 44.6 | 55.6 |
| CH | wind_solar_total | 14737 | 2.9 |  |  |  | 5.25 | 6.52 | 44.7 | 55.5 |
| CZ | wind_onshore | 14737 | 8.01 | 7.85 | 8.64 | 9.4 | 16.39 | 4.91 | 51.1 | -59.9 |
| CZ | solar | 14737 | 3.25 | 3.4 | 3.28 | 3.62 | 5.61 | 1.62 | 42.0 | -100.0 |
| CZ | wind_solar_total | 14737 | 3.32 |  |  |  | 5.78 | 0.51 | 42.5 | -275.9 |
| PL | wind_onshore | 14737 | 6.16 | 5.99 | 6.83 | 7.25 | 18.44 | 4.2 | 66.6 | -46.8 |
| PL | wind_offshore | 3097 | 14.4 | 14.36 | 14.17 | 14.85 | 18.45 | 10.42 | 21.9 | -38.2 |
| PL | solar | 14737 | 3.22 | 3.28 | 3.08 | 3.66 | 5.02 | 2.3 | 36.0 | -40.0 |
| PL | wind_total | 3097 | 6.47 |  |  |  | 19.61 | 3.52 | 67.0 | -83.5 |
| PL | wind_solar_total | 3097 | 4.19 |  |  |  | 8.51 | 2.17 | 50.8 | -93.3 |
| HU | wind_onshore | 14737 | 6.73 | 7.09 | 7.44 | 8.3 | 21.38 | 6.88 | 68.6 | 2.1 |
| HU | solar | 14737 | 3.75 | 3.87 | 3.68 | 4.18 | 5.84 | 2.74 | 35.8 | -36.9 |
| HU | wind_solar_total | 14737 | 3.75 |  |  |  | 6.05 | 2.79 | 38.0 | -34.7 |
| SI | solar | 14735 | 5.8 | 5.77 | 5.96 | 6.03 | 4.88 | 3.18 | -18.8 | -86.6 |
| DK | wind_onshore | 13876 | 5.13 | 5.37 | 5.64 | 6.37 | 22.17 | 6.01 | 76.9 | 14.4 |
| DK | wind_offshore | 13826 | 9.71 | 9.77 | 10.34 | 10.74 | 28.02 | 13.39 | 65.3 | 27.0 |
| DK | solar | 13180 | 4.24 | 4.23 | 4.19 | 4.57 | 6.4 | 3.17 | 33.7 | -33.3 |
| DK | wind_total | 13826 | 6.02 |  |  |  | 23.77 | 8.14 | 74.7 | 25.6 |
| DK | wind_solar_total | 13133 | 4.77 |  |  |  | 14.74 | 5.48 | 67.7 | 12.9 |
