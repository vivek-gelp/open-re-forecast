# 0012: Vercel builds only the site and site-preview branches

Date: 10 Dec 2026. Narrows the CLAUDE.md rule "a preview link per pull request".

## Why
On 10 Dec the project hit Vercel Hobby's limit of 100 deployments a day (`api-deployments-free-per-day`). Every push to every branch was deploying, including the data branches (live-data, spike-results) and code branches whose previews have no API functions anyway. Once the limit is hit, production stops updating too, for up to 24 hours.

## What changed
The setting lives in the Vercel dashboard, not in this repo: project **open-re-forecast**, then Settings, then Build and Deployment, then **Ignored Build Step**. Behavior is set to Custom, with this command:

    case "$VERCEL_GIT_COMMIT_REF" in site|site-preview) exit 1;; *) exit 0;; esac

Exit 1 builds and exit 0 skips. To undo the change, set Behavior back to Automatic.

## What the preview rule means now
- Previews come only through `site-preview`, which live.yml builds from `m*-*` and `fix/**` branches. Other branch names get no preview.
- `site-preview` is one shared address. Two open branches overwrite each other's preview, so a reviewer must confirm which commit it shows. The `site:` commit message on the site-preview branch names the source commit.
- A PR that changes `apps/web/api/` or `vercel.json` must use an `m*-*` or `fix/**` branch, and its site-preview address must answer on the commit under review before it passes review.

## Revisit when
The project moves to Vercel Pro, or a second preview address is needed often.
