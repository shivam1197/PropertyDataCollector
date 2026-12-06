import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
from openpyxl import load_workbook
from pydantic import ValidationError

from collectors.transport import fetch_feed
from core.config import Settings
from core.models import Property
from core.normalizer import area, date, money
from core.orchestrator import collect
from database.repository import Repository
from exporters.reports import SHEETS, render

PUBLISHED = Path(__file__).resolve().parents[1] / "data" / "published"
SETTINGS = Settings(city="New Delhi", locality="Vasant Kunj", phases=[], sources=["dda"])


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


@pytest.mark.parametrize(("scheme", "count"), [
    ("2025-special", 13), ("2025-premium", 2), ("2026-premium", 1),
])
def test_published_dda_collection_storage_and_exports(tmp_path, scheme, count):
    repo = Repository(f"sqlite:///{tmp_path / 'test.db'}")
    path = PUBLISHED / f"dda-vasant-kunj-{scheme}.csv"
    run = collect(repo, SETTINGS, {"dda": path})
    bundle = repo.read(run)
    assert bundle["run"]["mode"] == "authorized_import"
    assert len(bundle["normalized"]) == count
    assert bundle["report"]["metrics"][0]["primary_n"] == count - (scheme == "2025-special")
    assert bundle["report"]["metrics"][0]["quality_score"] is None
    assert all(record["price_basis"] == "auction_reserve" for record in bundle["normalized"])
    assert all(record["latitude"] is None for record in bundle["normalized"])
    assert not [match for match in bundle["report"]["matches"] if match["status"] == "confirmed"]
    if scheme == "2026-premium":
        row = bundle["normalized"][0]
        assert row["calculated_ppsf"] == pytest.approx(11_563_760 / (84.41 * 10.7639))
        assert row["area_definition"] == "plinth"
        assert row["carpet_sqft"] is None
    if scheme == "2025-special":
        assert bundle["report"]["groups"][0]["ppsf_n"] == 0
    book = load_workbook(io.BytesIO(render(bundle, "excel")))
    assert book.sheetnames == list(SHEETS)
    with zipfile.ZipFile(io.BytesIO(render(bundle, "csv"))) as archive:
        assert len(archive.namelist()) == 11
    assert json.loads(render(bundle, "json"))["run"]["id"] == run
    collect(repo, SETTINGS, {"dda": path})
    from sqlalchemy import func, select
    from database.models import prices
    with repo.engine.connect() as connection:
        assert connection.scalar(select(func.count()).select_from(prices)) == count * 2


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

    published = (PUBLISHED / "dda-vasant-kunj-2026-premium.csv").read_text()
    responses = iter([
        (200, "User-agent: *\nAllow: /\n"),
        (503, "unavailable"),
        (200, published),
    ])
    def handle(_request):
        status, body = next(responses)
        return httpx.Response(status, text=body)

    transport = httpx.MockTransport(handle)
    filename, body = asyncio.run(fetch_feed("https://example.invalid/feed.csv", delay=0, transport=transport))
    assert filename == "feed.csv"
    assert body.decode() == published


def test_dashboard_pages(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    url = f"sqlite:///{tmp_path / 'dashboard.db'}"
    monkeypatch.setenv("PROPERTY_DATABASE_URL", url)
    repo = Repository(url)
    collect(repo, SETTINGS, {"dda": PUBLISHED / "dda-vasant-kunj-2026-premium.csv"})
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py", default_timeout=20).run()
    assert not app.exception
    for page in ("Raw data", "Normalized data", "Data integrity", "Cross-platform comparison",
                 "Source reliability", "Diagnostic map"):
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, page
