from difflib import SequenceMatcher
from itertools import combinations

from core.normalizer import key


def relative(a, b, tolerance):
    return bool(a and b and abs(a - b) / max(a, b) <= tolerance)


def detect(records, descriptions, threshold):
    matches = []
    for left, right in combinations(records, 2):
        confirmed = bool(left.source == right.source and (
            (left.listing_id and left.listing_id == right.listing_id) or
            (not left.listing_id and not right.listing_id and left.url and left.url == right.url)
        ))
        evidence = []
        if confirmed:
            evidence.append(("same_source_listing_identity", 1.0))
        elif left.in_scope and right.in_scope and left.property_type == right.property_type:
            if (left.transaction_type != right.transaction_type or left.bhk != right.bhk
                    or left.price_basis != right.price_basis):
                continue
            if left.sub_locality and right.sub_locality and left.sub_locality != right.sub_locality:
                continue
            project = bool(left.project and key(left.project) == key(right.project))
            basis = left.area_definition == right.area_definition and left.area_definition not in {None, "unspecified"}
            area_match = basis and relative(left.area_sqft, right.area_sqft, 0.08)
            a, b = [key(descriptions.get(item.property_id))[:3000] for item in (left, right)]
            similar = min(len(a), len(b)) >= 30 and SequenceMatcher(None, a, b).ratio() >= 0.86
            coords = (
                left.coordinate_precision in {"verified building", "verified property"}
                and right.coordinate_precision in {"verified building", "verified property"}
                and all(v is not None for v in (left.latitude, left.longitude, right.latitude, right.longitude))
                and not any("review_claimed_coordinate_precision" in r.flags or "invalid_coordinates" in r.flags
                            for r in (left, right))
                and abs(left.latitude - right.latitude) < 0.0002
                and abs(left.longitude - right.longitude) < 0.0002
            )
            if not area_match or not (project or similar or coords):
                continue
            signals = (
                ("project", project, 0.23), ("selected_locality", True, 0.08),
                ("property_type", True, 0.08), ("bhk", left.bhk is not None, 0.09),
                ("comparable_area", area_match, 0.17),
                ("floor", left.floor is not None and left.floor == right.floor, 0.09),
                ("price", relative(left.price_inr, right.price_inr, 0.15), 0.08),
                ("verified_coordinates", coords, 0.07), ("description", similar, 0.11),
            )
            evidence = [(name, weight) for name, present, weight in signals if present]
        score = round(sum(weight for _, weight in evidence), 3)
        if evidence and (confirmed or score >= threshold):
            matches.append(dict(left_id=left.property_id, right_id=right.property_id,
                                left_source=left.source, right_source=right.source,
                                confidence=score, status="confirmed" if confirmed else "probable",
                                evidence=[name for name, _ in evidence]))
    return matches
