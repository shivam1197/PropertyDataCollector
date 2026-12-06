import csv
import io
import json
import math
import re
from urllib.parse import urlsplit, urlunsplit

CANONICAL = """
listing_id url title city locality sub_locality project property_type transaction_type
bhk bathrooms price price_basis reported_ppsf area area_unit area_definition reported_area_definition
carpet_sqft built_up_sqft super_built_up_sqft floor total_floors property_age furnishing
latitude longitude coordinate_precision published_at updated_at verification_status listing_status description
""".split()

EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\w)(?:\+91[ .-]*)?[6-9]\d{4}[ .-]*\d{5}(?!\w)")


class Adapter:
    def __init__(self, source, label, restriction, aliases):
        self.source = source
        self.label = label
        self.restriction = restriction
        self.aliases = aliases

    def rows(self, content, extension):
        text = content.decode("utf-8-sig")
        if extension.lower() == ".csv":
            reader = csv.DictReader(io.StringIO(text))
            if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError("CSV requires distinct column names")
            return list(reader)
        if extension.lower() == ".json":
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                parsed = parsed.get("listings", parsed.get("records"))
            if isinstance(parsed, list):
                return parsed
        raise ValueError("Expected CSV or a JSON array, listings array, or records array")

    def parse(self, row):
        if not isinstance(row, dict) or None in row:
            raise ValueError("Expected a listing object with valid columns")
        mapped = {}
        raw = {}
        for canonical in CANONICAL:
            for column in (canonical, *self.aliases.get(canonical, ())):
                value = row.get(column)
                if value is None or value == "":
                    continue
                if not isinstance(value, (str, int, float)) or isinstance(value, bool):
                    raise ValueError(f"{column} must contain a scalar listing value")
                if isinstance(value, float) and not math.isfinite(value):
                    raise ValueError(f"{column} must be finite")
                if canonical == "url":
                    parts = urlsplit(str(value))
                    if parts.scheme not in {"https", "http"} or not parts.hostname or parts.username:
                        raise ValueError("Listing URL must use HTTP(S) without credentials")
                    value = urlunsplit((parts.scheme, parts.netloc, PHONE.sub("[redacted]", EMAIL.sub("[redacted]", parts.path)), "", ""))
                elif isinstance(value, str) and canonical in {
                    "title", "description", "city", "locality", "sub_locality", "project"
                }:
                    value = PHONE.sub("[redacted]", EMAIL.sub("[redacted]", value))
                raw[column] = value
                mapped.setdefault(canonical, value)
        if not any(mapped.get(field) for field in ("listing_id", "url", "title", "locality")):
            raise ValueError("No recognizable listing identity or locality")
        return raw, mapped
