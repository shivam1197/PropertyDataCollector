from collections import defaultdict
from statistics import median


def group(record):
    return (record.city, record.property_type, record.transaction_type, record.bhk,
            record.area_definition, record.price_basis)


def summarize(records):
    by_group = defaultdict(list)
    for record in records:
        if record.in_scope:
            by_group[(record.source, *group(record))].append(record)
    result = []
    for dimensions, members in by_group.items():
        prices = [r.price_inr for r in members if r.price_inr is not None]
        rates = [r.calculated_ppsf for r in members if r.calculated_ppsf and
                 r.area_definition not in {None, "unspecified"}]
        names = ("source", "city", "property_type", "transaction", "bhk", "area_definition", "price_basis")
        result.append(dict(zip(names, dimensions)) | dict(
            listings=len(members), priced_n=len(prices), ppsf_n=len(rates),
            minimum_price=min(prices, default=None), maximum_price=max(prices, default=None),
            median_ppsf=median(rates) if rates else None,
        ))
    return result


def compare(matches, records):
    by_id = {record.property_id: record for record in records}
    result = []
    for match in matches:
        if match["left_source"] == match["right_source"]:
            continue
        left, right = (by_id[match[name]] for name in ("left_id", "right_id"))
        comparable_area = (left.area_definition == right.area_definition and
                           left.area_definition not in {None, "unspecified"})

        def difference(field):
            a, b = getattr(left, field), getattr(right, field)
            return abs(a - b) if a is not None and b is not None else None

        price = difference("price_inr")
        base = (left.price_inr + right.price_inr) / 2 if price is not None else None
        differences = [name for name in ("project", "sub_locality", "property_type", "bhk", "bathrooms",
                                        "floor", "total_floors", "furnishing", "area_definition")
                       if getattr(left, name) is not None and getattr(right, name) is not None
                       and str(getattr(left, name)).casefold() != str(getattr(right, name)).casefold()]
        result.append(match | dict(left_url=left.url, right_url=right.url, price_difference_inr=price,
                                   symmetric_price_difference_pct=100 * price / base if base else None,
                                   area_difference_sqft=difference("area_sqft") if comparable_area else None,
                                   ppsf_difference=difference("calculated_ppsf") if comparable_area else None,
                                   area_definition=left.area_definition if comparable_area else None,
                                   different_attributes=differences))
    return result
