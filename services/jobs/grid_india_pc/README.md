# grid_india_pc

## Purpose
Gets Grid-India's daily Power Supply Position (PSP) report, the truth the public accuracy score is computed against, from a computer in India. Grid-India refuses connections from GitHub's servers, from cloud containers and through its CDN, so this one step runs on Vivek's computer. Everything after it (parsing, scoring) runs in GitHub Actions. See decision 0011.

## Inputs
`https://report.grid-india.in/ReportData/Daily Report/PSP Report/<FY>/<Month YYYY>/<dd.mm.yy>_NLDC_PSP.xls` (or `.pdf`), for each of the last 7 days.

## Outputs
- The untouched report plus a manifest (`url`, `fetched_at`, `size`, `sha256`, `country_code`, `source_id`), saved under `~/open-re-truth/raw/YYYY/MM/` on the computer.
- The same two files uploaded to the private data-only repo `vivek-gelp/open-re-truth-raw` (branch `main`), at `grid_india/psp/YYYY/MM/`. Files already there are skipped, so re-running is safe.
- `~/open-re-truth/last_run.txt` records the time, how many reports were fetched, and which days are still missing.

## How to run and test
Tests: `python -m pytest -q services/jobs/grid_india_pc`.

Setup on Vivek's computer, done once (about 10 minutes):
1. Install Python 3.10 or newer from python.org if `python --version` (Windows) or `python3 --version` (Mac) doesn't show one. No packages are needed.
2. Save `fetch_and_upload.py` from this folder into a new folder, `open-re-truth`, in your home folder.
3. Test the download only: `python fetch_and_upload.py --no-upload --days 3`. It should print `3 report(s) fetched` and leave the files in `open-re-truth/raw`. Today's report shows up only in the afternoon, so yesterday's may be listed as missing before about 15:00 IST.
4. Create the upload token. On GitHub, go to Settings, then Developer settings, then Fine-grained tokens, then Generate new token. Set Repository access to Only select repositories, choosing **only `vivek-gelp/open-re-truth-raw`**, never the code repo `open-re-forecast`. Under Permissions, set Contents to Read and write and nothing else. Set the expiry to 90 days. Copy the token; it is shown only once.
5. Store the token as a user environment variable named `GH_TRUTH_TOKEN`. On Windows, run `setx GH_TRUTH_TOKEN "<token>"` and open a new terminal. On a Mac, add `export GH_TRUTH_TOKEN=<token>` to `~/.zshrc`. Either way the token is stored as plain text in your user settings, readable by anything running as you, which is one more reason to give it access to the data repo only.
6. Run `python fetch_and_upload.py --days 30` once. This backfills a month and checks the upload.
7. Schedule a daily run at 17:00 IST:
   - Windows: `schtasks /Create /SC DAILY /ST 17:00 /TN "open-re-truth" /TR "python %USERPROFILE%\open-re-truth\fetch_and_upload.py"`
   - Mac: run `crontab -e` and add `0 17 * * * cd ~/open-re-truth && /usr/bin/env python3 fetch_and_upload.py >> run.log 2>&1`
   A run that was missed, for example because the computer was off, is caught up the next day, since every run checks the last 7 days.

## Depends on
Python 3.10+ standard library only. A fine-grained GitHub token with Contents read and write on this repo only. The computer must be in India and switched on at the scheduled time at least every few days.

## How it fails
- `not published yet or missing: [...]`: the report isn't on Grid-India yet, or the file name changed. Open the PSP page on grid-india.in in a browser and compare the file name with `candidate_urls()`.
- `HTTP Error 403` or a connection reset while downloading: Grid-India refused this network too, for example on a VPN. Turn the VPN off.
- `upload ... failed: HTTP 401/403`: the token has expired or lacks Contents write access. Create a new one (step 4).
- An HTML error page returned with status 200 is skipped, not saved as a report.
- Token scope: `main` of the code repo is not branch-protected (rulesets need a paid plan on a private repo), and a push to `main` deploys production. A token with write access to the code repo could therefore change the live site without review. So the token covers only the separate private data repo `open-re-truth-raw` (created 10 Dec 2026 at Vivek's request), whose `main` deploys nothing.
- The script identifies itself honestly (`open-re-forecast-truth/1.0`), not as a browser. If Grid-India refuses that, the access request (decision 0011) is the route, not a disguised client.

## Data freshness
Daily on Vivek's PC once set up; Grid-India publishes the PSP report the morning after the day.

## Owner and status
Claude (code), Vivek (runs it). New, M4. The parser that turns the raw files into a state-day table waits for the first real uploaded file, so it can be tested on real samples.
