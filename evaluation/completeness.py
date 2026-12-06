FIELDS = tuple("""
listing_id url title city locality sub_locality project property_type transaction_type bhk
bathrooms price_inr original_price reported_ppsf calculated_ppsf original_area original_area_unit
area_sqft area_definition carpet_sqft built_up_sqft super_built_up_sqft floor total_floors property_age
furnishing latitude longitude coordinate_precision published_at updated_at verification_status
""".split())


def completeness(source, records):
    count = len(records)
    fields = []
    for field in FIELDS:
        missing = sum(getattr(r, field) in (None, "unspecified") for r in records)
        fields.append(dict(source=source, field=field, missing=missing, sample_size=count,
                           populated_pct=100 * (count - missing) / count if count else None))
    score = sum(row["populated_pct"] for row in fields) / len(fields) if count else None
    return score, fields
