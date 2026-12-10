import re
from pathlib import Path

WEB = Path(__file__).parent


def test_pages_link_assets_and_data():
    idx = (WEB / "index.html").read_text()
    assert 'src="app.js"' in idx and "style.css" in idx
    js = (WEB / "app.js").read_text()
    assert "data/forecast/latest.json" in js
    for key in ("_p50_mw", "_p10_mw", "_p90_mw", "solar_gwh", "wind_gwh", "days", "capacity", "issue_time"):
        assert key in js


def test_every_page_has_nav():
    for p in ("index.html", "accuracy.html", "about.html"):
        assert len(re.findall(r'<nav>', (WEB / p).read_text())) == 1
