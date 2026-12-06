from evaluation import area_consistency, freshness, price_consistency
from evaluation.geographical_validation import check_geography

RESIDENTIAL = {"apartment", "builder floor", "house", "villa", "penthouse", "studio", "plot",
               "residential", "duplex", "row house"}


def validate(record, config):
    check_geography(record, config)
    criteria = (
        ("transaction", record.transaction_type, {config.transaction}),
        ("property_type", record.property_type, set(config.property_types) or RESIDENTIAL),
        ("bhk", record.bhk, set(config.bhk)),
    )
    matches = True
    for field, value, allowed in criteria:
        if allowed and value not in allowed:
            record.flags.append(f"unknown_{field}" if value is None else f"outside_{field}_filter")
            matches = False
    if record.listing_status == "withdrawn":
        record.flags.append("withdrawn_listing")
        matches = False
    record.in_scope = record.geography == "primary" and matches
    for module in (area_consistency, price_consistency, freshness):
        module.check(record, config)
