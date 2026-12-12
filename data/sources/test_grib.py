from pathlib import Path

from data.sources._grib import REGIONS, crop, open_fields

SAMPLE = Path(__file__).parent / "ecmwf_open" / "samples" / "ifs_20261210T00_step24.grib2"


def test_crop_across_prime_meridian_on_a_0_360_grid():
    ds = open_fields(SAMPLE)
    d360 = ds.assign_coords(longitude=ds.longitude % 360).sortby("longitude")  # GFS-style longitudes
    a, b = crop(ds, REGIONS["eu"]), crop(d360, REGIONS["eu"])
    assert a.sizes == b.sizes
    assert float(b.longitude.min()) == -12.0 and float(b.longitude.max()) == 35.0
    assert abs(float(a["t2m"].sel(latitude=52.5, longitude=13.5)) - float(b["t2m"].sel(latitude=52.5, longitude=13.5))) < 1e-6


def test_india_crop_unchanged_on_a_0_360_grid():
    ds = open_fields(SAMPLE)
    d360 = ds.assign_coords(longitude=ds.longitude % 360).sortby("longitude")
    assert crop(ds).sizes == crop(d360).sizes
