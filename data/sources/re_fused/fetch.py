"""Download and read the RE-FUSED panel from Zenodo.

Raw files are stored untouched under <raw_dir>/re_fused/<record>/ with a
manifest (URL, fetch time, size, md5). Column names are read from the file,
not assumed: pick_columns() finds the state, date, solar, wind and demand
columns and raises with the full column list if it cannot.
"""
from __future__ import annotations

import hashlib
import json
import re
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import requests

RECORD = "23685972"  # RE-FUSED v1.1.0, DOI 10.5281/zenodo.23685972
API = f"https://zenodo.org/api/records/{RECORD}"
WANTED = ("refused_state_day.parquet", "FIELD_REGISTRY.csv", "refused_entities.csv")
ZIP_NAME = "RE-FUSED_India_Datasets"  # v1.1 ships the panel inside this zip


def download_panel(raw_dir: Path) -> Path:
    dest = Path(raw_dir) / "re_fused" / RECORD
    dest.mkdir(parents=True, exist_ok=True)
    meta = requests.get(API, timeout=60).json()
    manifest = []
    for f in meta.get("files", []):
        name = f.get("key", "")
        if not (any(name.endswith(w) for w in WANTED) or name.startswith(ZIP_NAME)):
            continue
        out = dest / Path(name).name
        url = f["links"]["self"]
        if not out.exists():
            with requests.get(url, stream=True, timeout=600) as r:
                r.raise_for_status()
                with open(out, "wb") as fh:
                    fh.writelines(r.iter_content(1 << 20))
        manifest.append({
            "file": out.name, "url": url, "size": out.stat().st_size,
            "md5": hashlib.md5(out.read_bytes()).hexdigest(),
            "zenodo_checksum": f.get("checksum"),
            "fetched_at": datetime.now(UTC).isoformat(),
        })
    for z in dest.glob(f"{ZIP_NAME}*.zip"):
        with zipfile.ZipFile(z) as zf:
            for member in zf.namelist():
                if any(member.endswith(w) for w in WANTED):
                    target = dest / Path(member).name
                    if not target.exists():
                        target.write_bytes(zf.read(member))
        (dest / "zip_listing.txt").write_text("\n".join(zipfile.ZipFile(z).namelist()))
    if not list(dest.glob("*.parquet")):
        raise RuntimeError(f"No parquet in Zenodo record {RECORD}; files: "
                           f"{[f.get('key') for f in meta.get('files', [])]}; zip listing in zip_listing.txt")
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return dest


def load_panel(dest: Path) -> pd.DataFrame:
    return pd.read_parquet(next(Path(dest).glob("*state_day*.parquet"), None) or next(Path(dest).glob("*.parquet")))


def _find(cols, patterns, exclude=()):
    for p in patterns:
        hits = [c for c in cols if re.search(p, c, re.IGNORECASE)
                and not any(re.search(e, c, re.IGNORECASE) for e in exclude)]
        if hits:
            return min(hits, key=len)
    return None


def pick_columns(df: pd.DataFrame) -> dict:
    """Return {'state','date','solar','wind','demand'} -> column name."""
    cols = list(df.columns)
    found = {
        "state": _find(cols, [r"^entity$", r"entity_id", r"^state$", r"entity"]),
        "date": _find(cols, [r"^date$", r"^day$", r"date"]),
        "solar": _find(cols, [r"^re_solar(_gwh|_mu)?$", r"^re_.*solar"], exclude=[r"share", r"pct", r"qc", r"cap"]),
        "wind": _find(cols, [r"^re_wind(_gwh|_mu)?$", r"^re_.*wind"], exclude=[r"share", r"pct", r"qc", r"cap"]),
        "demand": _find(cols, [r"^dem_.*met", r"^dem_.*energy", r"^dem_"], exclude=[r"peak", r"short", r"qc", r"mw$"]),
    }
    missing = [k for k, v in found.items() if v is None]
    if missing:
        raise KeyError(f"Could not find {missing} in RE-FUSED columns: {cols}")
    return found
