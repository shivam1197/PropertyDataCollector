from collections import defaultdict

from core.normalizer import city, locality, phase


def check_geography(record, config):
    target = locality(config.locality)
    supplied = phase(record.locality)
    subdivision = phase(record.sub_locality)
    selected = {phase(value) for value in config.phases}
    combined = {f"{target} {value}" for value in selected}
    if not supplied or not record.city:
        record.geography = "unknown"
        record.flags.append("unknown_geography")
    elif city(record.city) != city(config.city) or supplied not in combined | {target}:
        record.geography = "outside"
        record.flags.append("outside_selected_geography")
    elif selected and subdivision and (
        subdivision not in selected | combined
        or (supplied in combined and subdivision not in {supplied, supplied.removeprefix(f"{target} ")})
    ):
        record.geography = "outside"
        record.flags.append("outside_selected_phase")
    else:
        record.geography = "primary"
    lat, lon = record.latitude, record.longitude
    if lat is None or lon is None:
        record.flags.append("missing_coordinates")
    elif not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat, lon) == (0, 0):
        record.flags.append("invalid_coordinates")
    elif record.coordinate_precision in {"locality", "approximate", "city", "centroid"}:
        record.flags.append("approximate_coordinates")
    elif record.coordinate_precision not in {"verified building", "verified property"}:
        record.flags.append("unverified_coordinate_precision")


def check_repeated_coordinates(records, minimum):
    groups = defaultdict(list)
    for record in records:
        if record.latitude is not None and record.longitude is not None and "invalid_coordinates" not in record.flags:
            groups[(round(record.latitude, 5), round(record.longitude, 5))].append(record)
    for group in groups.values():
        distinct = {(r.project or r.title or r.listing_id or "").casefold() for r in group} - {""}
        if len(distinct) >= minimum:
            for record in group:
                record.flags.append("repeated_coordinates_across_distinct_listings")
                if record.coordinate_precision in {"exact", "building", "property", "verified building", "verified property"}:
                    record.flags.append("review_claimed_coordinate_precision")
