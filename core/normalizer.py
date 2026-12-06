import math
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from core.models import Property


def clean(value):
    return str(value).strip() if value is not None and str(value).strip() else None


def key(value):
    return re.sub(r"[^a-z0-9]+", " ", (clean(value) or "").casefold()).strip()


def number(value):
    if isinstance(value, bool):
        return None
    match = re.fullmatch(r"(?:₹\s*)?([+-]?\d+(?:\.\d+)?)", (clean(value) or "").replace(",", ""))
    if match:
        parsed = float(match[1])
        return parsed if math.isfinite(parsed) else None
    return None


def money(value):
    raw = (clean(value) or "").casefold().replace(",", "")
    mixed = re.fullmatch(
        r"(?:₹|inr|rs\.?)?\s*(\d+(?:\.\d+)?)\s*(?:crores?|cr\.?)\s*"
        r"(\d+(?:\.\d+)?)\s*(?:lakhs?|lacs?|l)", raw
    )
    if mixed:
        total = float(mixed[1]) * 10_000_000 + float(mixed[2]) * 100_000
        return total if math.isfinite(total) and total > 0 else None
    match = re.fullmatch(
        r"(?:₹|inr|rs\.?)?\s*(\d+(?:\.\d+)?)\s*(crores?|cr\.?|lakhs?|lacs?|l)?"
        r"\s*(?:/-)?\s*(?:(?:/|per\s+)\s*(?:sq\.?\s*ft\.?|sqft))?", raw
    )
    if not match:
        return None
    multiplier = 1
    if match[2]:
        multiplier = 10_000_000 if match[2].startswith("cr") else 100_000
    result = float(match[1]) * multiplier
    return result if math.isfinite(result) and result > 0 else None


FACTORS = {
    **dict.fromkeys(("sq ft", "sqft", "ft2", "ft 2", "square feet", "square foot", "sq feet"), 1),
    **dict.fromkeys(("sq yd", "sqyd", "yd2", "yd 2", "square yard", "square yards", "sq yards"), 9),
    **dict.fromkeys(("sq m", "sqm", "m2", "m 2", "sq mt", "square metre", "square meter",
                    "square metres", "square meters"), 10.7639),
}


def area(value, unit=None):
    raw = (clean(value) or "").replace(",", "")
    match = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)\s*(.*)", raw)
    if not match:
        return None, clean(unit), None
    original = number(match[1])
    unit = clean(unit) or clean(match[2])
    factor = FACTORS.get(key((unit or "").replace("²", "2")))
    normalized = original * factor if original and original > 0 and factor else None
    return original, unit, normalized if normalized and math.isfinite(normalized) else None


def date(value):
    raw = clean(value)
    if raw is None:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        for pattern in ("%d/%m/%Y", "%d-%m-%Y", "%d %b %Y", "%d %B %Y"):
            try:
                parsed = datetime.strptime(raw, pattern)
                break
            except ValueError:
                continue
        else:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
    return parsed.astimezone(timezone.utc)


def locality(value):
    name = key(value)
    return re.sub(r"\bsheik(?:h)?\s+sarai\b", "sheikh sarai", name)


def phase(value):
    return re.sub(r"\bphase\s+(ii|2|i|1)\b", lambda m: "phase 2" if m[1] in ("ii", "2") else "phase 1", locality(value))


def city(value):
    name = key(value)
    return "new delhi" if name in {"delhi", "new delhi", "delhi nct", "nct of delhi"} else name


def integer(value):
    if key(value) in {"ground", "ground floor"}:
        return 0
    parsed = number(value)
    return int(parsed) if parsed is not None and parsed.is_integer() else None


def normalize(values, source, identifier, collected_at):
    def get(name):
        return clean(values.get(name))

    flags = []
    original, unit, sqft = area(get("area"), get("area_unit"))
    if get("area") and not sqft:
        flags.append("invalid_or_unknown_area_unit")
    definitions = {"carpet": "carpet", "carpet area": "carpet", "built up": "built_up",
                   "built up area": "built_up", "super built up": "super_built_up",
                   "super built up area": "super_built_up", "plinth": "plinth", "plinth area": "plinth"}
    definition = definitions.get(key(get("area_definition")))
    reported_definition = definitions.get(key(get("reported_area_definition")))
    areas = {}
    for name in ("carpet", "built_up", "super_built_up"):
        value = get(name + "_sqft")
        areas[name + "_sqft"] = area(value, "sq ft")[2]
        if name == definition and sqft and value and areas[name + "_sqft"] != sqft:
            flags.append("conflicting_same_definition_area")
        if not value and name == definition:
            areas[name + "_sqft"] = sqft
    if sqft is None and "invalid_or_unknown_area_unit" not in flags:
        for basis in ("carpet", "built_up", "super_built_up"):
            if areas[basis + "_sqft"]:
                definition, sqft = basis, areas[basis + "_sqft"]
                break
    price = money(get("price"))
    if get("price") and not price:
        flags.append("invalid_asking_price")
    config = re.fullmatch(r"(\d+)\s*(?:bhk|bedrooms?)?", key(get("bhk")))
    kind = key(get("property_type"))
    kind = {"flat": "apartment", "residential apartment": "apartment",
            "builder floor apartment": "builder floor", "independent house": "house",
            "residential plot": "plot"}.get(kind, kind)
    transaction = key(get("transaction_type"))
    transaction = {"resale": "sale", "buy": "sale", "for sale": "sale",
                   "rental": "rent", "for rent": "rent", "lease": "rent"}.get(transaction, transaction)
    counts = {name: integer(get(name)) for name in ("bathrooms", "total_floors")}
    for name, value in counts.items():
        if value is not None and value < 0:
            counts[name] = None
            flags.append("invalid_" + name)
    dates = {name: date(get(name)) for name in ("published_at", "updated_at")}
    for name, value in dates.items():
        if value is None and get(name):
            flags.append("invalid_" + name)
    return Property(
        property_id=identifier, source=source, listing_id=get("listing_id"), url=get("url"),
        title=get("title"), city=city(get("city")) or None, locality=locality(get("locality")) or None,
        sub_locality=phase(get("sub_locality")) or None, project=get("project"),
        property_type=kind or None, transaction_type=transaction or None,
        bhk=int(config[1]) if config else 0 if key(get("bhk")) in {"studio", "rk", "1 rk"} else None,
        price_inr=price, price_basis=key(get("price_basis")).replace(" ", "_") or None, original_price=get("price"), reported_ppsf=money(get("reported_ppsf")),
        original_area=original, original_area_unit=unit, area_sqft=sqft,
        area_definition=definition or ("unspecified" if sqft else None),
        reported_area_definition=reported_definition,
        calculated_ppsf=price / sqft if price and sqft else None,
        floor=integer(get("floor")), property_age=get("property_age"), furnishing=get("furnishing"),
        latitude=number(get("latitude")), longitude=number(get("longitude")),
        coordinate_precision=key(get("coordinate_precision")) or None,
        listing_status=key(get("listing_status")) or None,
        verification_status=key(get("verification_status")) or None,
        collected_at=collected_at, flags=flags, **areas, **counts, **dates,
    )
