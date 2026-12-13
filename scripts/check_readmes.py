"""CI check: every unit folder has a README.md with the required headings.

Unit folders: data/sources/*, data/schema, layers/*, features/*, services/jobs/*,
services/research/*, apps/*, apps/web/api, shared/*, infra. Every one needs all eight
headings (Data freshness may say n/a or name the upstream).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ["Purpose", "Inputs", "Outputs", "How to run and test", "Depends on", "How it fails", "Data freshness", "Owner and status"]
GLOBS = ["data/sources/*", "data/schema", "layers/*", "features/*", "services/jobs/*", "services/research/*", "apps/*", "apps/web/api",
         "shared/*", "infra"]


def unit_folders():
    for g in GLOBS:
        for p in sorted(ROOT.glob(g)):
            if p.is_dir() and not p.name.startswith(("_", ".")):
                yield p


def check(folder: Path) -> list[str]:
    readme = folder / "README.md"
    rel = folder.relative_to(ROOT)
    if not readme.exists():
        return [f"{rel}: no README.md"]
    heads = {line.lstrip("#").strip().lower() for line in readme.read_text().splitlines() if line.startswith("## ")}
    return [f"{rel}: missing heading '{h}'" for h in REQUIRED if h.lower() not in heads]


def main() -> int:
    errors = [e for f in unit_folders() for e in check(f)]
    print("\n".join(errors) or "README check passed")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
