"""CI check: imports follow the folder rules in CLAUDE.md.

1. Tier order: data -> layers -> features -> services -> apps. Code may import its own tier or a lower one, never a higher one.
2. Another unit folder is imported only through its __init__.py: `from features.demand import x` is fine,
   `from features.demand.model import x` is not (except from inside features/demand itself).
Unit folders are the same as scripts/check_readmes.py. Shared helpers at a tier's top level (data/sources/_grib.py) are
open to the units of that tier.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIERS = {"data": 0, "layers": 1, "features": 2, "services": 3, "apps": 4}
UNIT_PARENTS = ("data.sources", "data.schema", "layers", "features", "services.jobs", "services.research", "apps")


def unit_of(module: str) -> str | None:
    """`features.demand.model` -> `features.demand`; None for a tier-level helper or package."""
    for parent in sorted(UNIT_PARENTS, key=len, reverse=True):
        if module == parent or module.startswith(parent + "."):
            rest = module[len(parent) + 1:].split(".") if module != parent else []
            if parent == "data.schema":
                return parent
            if not rest or rest[0].startswith("_"):
                return None
            return f"{parent}.{rest[0]}"
    return None


def module_name(path: Path) -> str:
    rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def imported(tree: ast.AST, mod: str, is_pkg: bool) -> list[tuple[int, str]]:
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [(node.lineno, a.name) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = mod.split(".") if is_pkg else mod.split(".")[:-1]
                base = base[: len(base) - (node.level - 1)]
                name = ".".join(base + ([node.module] if node.module else []))
            else:
                name = node.module or ""
            out.append((node.lineno, name))
    return out


def check() -> list[str]:
    errors = []
    for path in sorted(ROOT.rglob("*.py")):
        rel = path.relative_to(ROOT)
        if rel.parts[0] not in TIERS or "__pycache__" in rel.parts:
            continue
        if rel.parts[:3] == ("apps", "web", "api"):  # Vercel functions: own folder on sys.path, imports layers/features by name
            mod, my_unit = "apps.web.api." + path.stem.replace("-", "_"), "apps.web"
        else:
            mod = module_name(path)
            my_unit = unit_of(mod)
        tier = TIERS[rel.parts[0]]
        tree = ast.parse(path.read_text(), str(rel))
        for line, name in imported(tree, mod, path.name == "__init__.py"):
            top = name.split(".")[0]
            if top not in TIERS:
                continue
            if TIERS[top] > tier:
                errors.append(f"{rel}:{line}: {name} is a higher tier ({top} above {rel.parts[0]})")
                continue
            target = unit_of(name)
            if target and target != my_unit and name != target:
                errors.append(f"{rel}:{line}: imports {name}; import {target} through its __init__.py instead")
    return errors


def main() -> int:
    errors = check()
    for e in errors:
        print(e)
    print("Import check passed" if not errors else f"{len(errors)} import rule violation(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
