"""Zones for the European wind and solar forecast.

A zone is a box of weather cells (generous, including offshore wind areas) plus the
Energy-Charts code whose actuals train and score it. The model learns non-negative
weights per cell, so cells outside the real border simply get little weight. Adding a
zone is one line here; zones whose actuals cannot be fetched are skipped and listed.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Zone:
    code: str                 # our zone id (bidding zone or country, ISO 3166 based)
    name: str
    ec_country: str           # Energy-Charts `country` parameter
    box: tuple[float, float, float, float]  # lat_min, lat_max, lon_min, lon_max
    tz: str
    note: str = ""


ZONES: dict[str, Zone] = {z.code: z for z in [
    Zone("DE", "Germany", "de", (47.0, 55.5, 5.5, 15.5), "Europe/Berlin",
         "Germany's part of the DE-LU bidding zone (Luxembourg, under 1% of its wind and solar, not included)"),
    Zone("FR", "France", "fr", (42.0, 51.5, -5.0, 8.5), "Europe/Paris"),
    Zone("NL", "Netherlands", "nl", (50.5, 54.0, 3.0, 7.5), "Europe/Amsterdam"),
    Zone("BE", "Belgium", "be", (49.5, 52.0, 2.0, 6.5), "Europe/Brussels"),
    Zone("AT", "Austria", "at", (46.0, 49.5, 9.5, 17.5), "Europe/Vienna"),
    Zone("CH", "Switzerland", "ch", (45.5, 48.0, 5.5, 10.5), "Europe/Zurich"),
    Zone("CZ", "Czechia", "cz", (48.5, 51.5, 12.0, 19.0), "Europe/Prague"),
    Zone("PL", "Poland", "pl", (49.0, 55.0, 14.0, 24.5), "Europe/Warsaw"),
    Zone("HU", "Hungary", "hu", (45.5, 48.5, 16.0, 23.0), "Europe/Budapest"),
    Zone("SI", "Slovenia", "si", (45.0, 47.0, 13.0, 17.0), "Europe/Ljubljana"),
    Zone("DK", "Denmark", "dk", (54.5, 58.0, 7.5, 15.5), "Europe/Copenhagen"),
]}


def zone(code: str) -> Zone:
    try:
        return ZONES[code]
    except KeyError:
        raise KeyError(f"unknown zone {code!r}; known: {', '.join(ZONES)}") from None
