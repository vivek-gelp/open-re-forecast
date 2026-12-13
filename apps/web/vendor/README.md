# vendor

## Purpose
Third-party browser libraries served from the site itself, so the charts do not depend on a CDN (which some networks block) and visitor addresses are not sent to one.

## Inputs
npm packages, versions pinned: chart.js 4.4.7 (`dist/chart.umd.js`, MIT), chartjs-adapter-date-fns 3.0.0 (`dist/chartjs-adapter-date-fns.bundle.min.js`, MIT, bundles date-fns, MIT).

## Outputs
`chart.umd.js`, `chartjs-adapter-date-fns.bundle.min.js`, loaded by `index.html` (and chart.js by `europe.html`).

## How to run and test
To update: `npm pack chart.js@<v> chartjs-adapter-date-fns@<v>`, copy the two dist files here, change the versions above. `apps/web/test_smoke.py` checks that pages load them from here.

## Depends on
Nothing.

## How it fails
A missing file leaves the chart blank; the rest of the page still shows the numbers.

## Data freshness
n/a (code). Licences: MIT, headers kept in the files.

## Owner and status
Forecast thread. Active.
