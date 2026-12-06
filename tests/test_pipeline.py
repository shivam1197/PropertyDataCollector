import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
from openpyxl import load_workbook
from pydantic import ValidationError

from collectors import ADAPTERS
from collectors.transport import fetch_feed
from core.config import Settings
from core.models import Property
from core.normalizer import area, date, money
from core.orchestrator import collect
from database.repository import Repository
from exporters.reports import SHEETS, render

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize(("value", "expected"), [
    ("₹ 1.25 Crore", 12_500_000), ("85 lakh", 8_500_000),
    ("1 crore 20 lakh", 12_000_000),
    ("₹ 10,000 / sq.ft.", 10_000), ("12-15 lakh", None),
])
def test_money(value, expected):
    assert money(value) == expected


@pytest.mark.parametrize(("value", "unit", "expected"), [
    (100, "sq yd", 900), (100, "m²", 1076.39), ("750 sq ft", None, 750),
    (100, None, None), (100, "hectares", None),
])
def test_area(value, unit, expected):
    assert area(value, unit)[2] == (pytest.approx(expected) if expected else None)


def test_schema_and_timestamp():
    now = datetime.now(timezone.utc)
    assert Property(property_id="a", source="housing", collected_at=now).price_inr is None
    with pytest.raises(ValidationError):
        Property(property_id="a", source="housing", collected_at=now, price_inr=-2)
    assert date("01/12/2026").isoformat() == "2026-11-30T18:30:00+00:00"


@pytest.mark.parametrize(("source", "field"), [
    ("housing", "listingId"), ("squareyards", "propertyId"), ("magicbricks", "property_id"),
    ("99acres", "PROP_ID"), ("nobroker", "id"),
])
def test_source_parser_fixtures(source, field):
    adapter = ADAPTERS[source]
    payload = json.dumps([{"owner_email": "discard", field: "fixture-id"}]).encode()
    raw, mapped = adapter.parse(adapter.rows(payload, ".json")[0])
    assert mapped == {"listing_id": "fixture-id"}
    assert raw == {field: "fixture-id"}


def test_fixture_collection_storage_and_exports(tmp_path):
    repo = Repository(f"sqlite:///{tmp_path / 'test.db'}")
    settings = Settings(sources=["housing", "squareyards", "99acres", "nobroker"])
    payloads = {"housing": FIXTURES / "housing.json", "squareyards": FIXTURES / "squareyards.csv",
                "99acres": ("bad.json", b"invalid JSON")}
    run = collect(repo, settings, payloads, mode="fixture")
    bundle = repo.read(run)
    assert bundle["run"]["mode"] == "fixture"
    assert len(bundle["normalized"]) == 4
    by_source = {entry["source"]: entry for entry in bundle["report"]["metrics"]}
    assert by_source["housing"]["outside_geography_pct"] == pytest.approx(100 / 3)
    assert by_source["housing"]["price_inconsistent_pct"] == 100
    assert by_source["99acres"]["records"] == 0
    assert {event["status"] for event in bundle["events"]} >= {"failed", "restricted", "completed"}
    assert {r["status"] for r in bundle["report"]["matches"]} == {"probable", "confirmed"}
    assert bundle["report"]["comparisons"][0]["price_difference_inr"] == 500_000
    item = next(row for row in bundle["normalized"] if row["original_area"] == 100)
    assert item["calculated_ppsf"] == pytest.approx(12_000_000 / 900)
    assert item["built_up_sqft"] is None
    assert "owner_phone" not in bundle["raw"][0]
    book = load_workbook(io.BytesIO(render(bundle, "excel")))
    assert book.sheetnames == list(SHEETS)
    with zipfile.ZipFile(io.BytesIO(render(bundle, "csv"))) as archive:
        assert len(archive.namelist()) == 11
    assert json.loads(render(bundle, "json"))["run"]["id"] == run
    collect(repo, settings, payloads, mode="fixture")
    from sqlalchemy import func, select
    from database.models import prices
    with repo.engine.connect() as connection:
        assert connection.scalar(select(func.count()).select_from(prices)) == 4


def test_authorized_transport_respects_robots():
    import asyncio

    called = []

    def handle(request):
        called.append(request.url.path)
        return httpx.Response(200, text="User-agent: *\nDisallow: /private\n")

    with pytest.raises(ValueError, match="robots"):
        asyncio.run(fetch_feed("https://example.invalid/private.json", delay=0,
                               transport=httpx.MockTransport(handle)))
    assert called == ["/robots.txt"]


def test_authorized_feed_retries_transient_failure():
    import asyncio

    responses = iter([
        (200, "User-agent: *\nAllow: /\n"),
        (503, "unavailable"),
        (200, '[{"listing_id":"fixture-1"}]'),
    ])
    def handle(_request):
        status, body = next(responses)
        return httpx.Response(status, text=body)

    transport = httpx.MockTransport(handle)
    filename, body = asyncio.run(fetch_feed("https://example.invalid/feed.json", delay=0, transport=transport))
    assert filename == "feed.json"
    assert json.loads(body)[0]["listing_id"] == "fixture-1"


def test_dashboard_pages(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    url = f"sqlite:///{tmp_path / 'dashboard.db'}"
    monkeypatch.setenv("PROPERTY_DATABASE_URL", url)
    repo = Repository(url)
    collect(repo, Settings(), {"housing": FIXTURES / "housing.json"}, mode="fixture")
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py", default_timeout=20).run()
    assert not app.exception
    for page in ("Raw data", "Normalized data", "Data integrity", "Cross-platform comparison",
                 "Source reliability", "Diagnostic map"):
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, page


def test_cohort_outliers_and_geographical_scope(tmp_path):
    rows = [
        {"listing_id": str(i), "city": "Delhi", "locality": "Sheikh Sarai Phase II",
         "property_type": "flat", "transaction_type": "sale", "bhk": 2,
         "area": 1000, "area_unit": "sq ft", "area_definition": "carpet",
         "price": price, "published_at": "2001-01-01"}
        for i, price in enumerate([1e7, 1.01e7, 1.02e7, 1.03e7, 1.04e7, 1.05e7, 1.06e7, 9e7])
    ]
    rows.append(rows[0] | {"listing_id": "outside", "locality": "Sheikh Sarai Phase III"})
    repo = Repository(f"sqlite:///{tmp_path / 'cohorts.db'}")
    run = collect(repo, Settings(), {"housing": ("cohort.json", json.dumps(rows).encode())}, mode="fixture")
    data = repo.read(run)
    flagged = next(row for row in data["normalized"] if row["listing_id"] == "7")
    assert {"price_outlier_iqr", "price_outlier_mad", "listing_outdated"} <= set(flagged["flags"])
    excluded = next(row for row in data["normalized"] if row["listing_id"] == "outside")
    assert excluded["geography"] == "outside"
    assert data["report"]["groups"][0]["ppsf_n"] == 8
