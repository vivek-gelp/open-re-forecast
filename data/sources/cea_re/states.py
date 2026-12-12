"""Fixed CEA state name -> ISO 3166-2:IN code table (codes as updated 23 Nov 2023: CG, OD, TS, UK). Unknown names stop ingest."""
from __future__ import annotations

CODES = {
    "Andaman and Nicobar Islands": "IN-AN", "Andhra Pradesh": "IN-AP", "Arunachal Pradesh": "IN-AR", "Assam": "IN-AS",
    "Bihar": "IN-BR", "Chandigarh": "IN-CH", "Chhattisgarh": "IN-CG", "Delhi": "IN-DL", "Goa": "IN-GA",
    "Gujarat": "IN-GJ", "Haryana": "IN-HR", "Himachal Pradesh": "IN-HP", "Jammu and Kashmir": "IN-JK",
    "Jharkhand": "IN-JH", "Karnataka": "IN-KA", "Kerala": "IN-KL", "Ladakh": "IN-LA", "Lakshadweep": "IN-LD",
    "Madhya Pradesh": "IN-MP", "Maharashtra": "IN-MH", "Manipur": "IN-MN", "Meghalaya": "IN-ML", "Mizoram": "IN-MZ",
    "Nagaland": "IN-NL", "Odisha": "IN-OD", "Pondicherry": "IN-PY", "Punjab": "IN-PB", "Rajasthan": "IN-RJ",
    "Sikkim": "IN-SK", "Tamil Nadu": "IN-TN", "Telangana": "IN-TS", "Tripura": "IN-TR", "Uttar Pradesh": "IN-UP",
    "Uttarakhand": "IN-UK", "West Bengal": "IN-WB",
    # Dadra & Nagar Haveli and Daman & Diu merged in 2020 (IN-DH); CEA prints them as one row or two.
    "Daman & Diu, Dadra & Nagar Haveli": "IN-DH", "Daman & Diu": "IN-DH", "Dadra & Nagar Haveli": "IN-DH",
}


class UnknownState(KeyError):
    pass


def state_code(name: str) -> str:
    try:
        return CODES[name]
    except KeyError:
        raise UnknownState(f"CEA state name {name!r} is not in data/sources/cea_re/states.py; add it after checking") from None
