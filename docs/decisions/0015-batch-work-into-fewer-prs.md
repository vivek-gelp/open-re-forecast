# 0015: Fewer, larger pull requests

Date: 12 Dec 2026. Status: decided by Vivek.

## Rule being changed
CLAUDE.md said "Small pull requests, one change each".

## Why
Vivek, 11 Dec 2026: "Looks like we should not do so many PRs and build a bit more before we push right?" On 10 and 11 Dec the forecast opened 17 pull requests. Every push builds a Vercel preview, and the Hobby plan's 100 deployments a day are shared by all of Vivek's products. The limit was hit on 10 Dec, and production then could not deploy for about 18 hours.

## Decision
- One milestone or one coherent feature per pull request. It is still opened as a draft and reviewed before merge.
- Build and test locally first, then push when the batch is ready.
- Fold review fixes into one push rather than one push per fix.
- Stacked pull requests only when one really depends on another that is still in review.

## What stays
Review before merge, a failing test first for a bug fix, and a preview per pull request.
