# re_fused

## Purpose
Download and read the RE-FUSED state-day panel (Grid-India PSP derived): daily state solar, wind and demand energy, 2018 to Aug 2026. Used for backtests.

## Inputs
Zenodo record 23685972 (refused_state_day.parquet, FIELD_REGISTRY.csv, refused_entities.csv).

## Outputs
`download_panel(raw_dir)` stores raw files untouched with manifest.json (URL, md5, fetch time). `load_panel()` returns a DataFrame. `pick_columns()` names the state, date, solar, wind and demand columns.

## How to run and test
`python -m pytest data/sources/re_fused`. Download runs inside `services/research/backtest` on GitHub Actions.

## Depends on
requests, pandas, pyarrow.

## How it fails
Zenodo down or record renamed: RuntimeError listing the record's files. Column names changed: KeyError listing all columns; update the patterns in `pick_columns`. Check `columns.txt` and `field_registry.csv` in the spike output first.

## Data freshness
Static release, ends 31 Aug 2026 (state RE from 1 Jul 2019). Licence CC BY 4.0 (data), MIT (code). Cite RE-FUSED and Grid-India.

## Owner and status
Claude. Active (M1).
