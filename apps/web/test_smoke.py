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
    for p in ("index.html", "europe.html", "accuracy.html", "about.html"):
        assert len(re.findall(r'<nav>', (WEB / p).read_text())) == 1


def test_accuracy_page_reads_live_scores():
    html = (WEB / "accuracy.html").read_text()
    assert 'src="accuracy.js"' in html and 'id="live-scores"' in html
    js = (WEB / "accuracy.js").read_text()
    for key in ("data/scores/latest.json", "published", "matched_forecast_days", "skill_vs_persistence", "attribution", "unverified_days"):
        assert key in js


def test_accuracy_page_says_when_nothing_is_scored_yet():
    # first live run: published, but no forecast day has actuals yet, so the summary is empty
    js = (WEB / "accuracy.js").read_text()
    assert "No forecast day has been scored yet" in js and "s.live_since" in js and "10 Dec 2026" not in js
    html = (WEB / "accuracy.html").read_text()
    assert "no recent state actuals are being collected" not in html


def test_charts_load_from_our_own_site():
    for p in ("index.html", "europe.html"):
        html = (WEB / p).read_text()
        assert "cdn." not in html and 'src="vendor/chart.umd.js"' in html
    assert (WEB / "vendor" / "chart.umd.js").read_text().startswith("/*!\n * Chart.js v4.4.7")


def test_europe_page_reads_zone_contracts():
    js = (WEB / "europe.js").read_text()
    for key in ("data/forecast/zones.json", "data/scores/zones.json", "in_delivery_day", "installed_mw", "partial_blend",
                "backtest", "nmae_pct_of_capacity", "delivery_day"):
        assert key in js
