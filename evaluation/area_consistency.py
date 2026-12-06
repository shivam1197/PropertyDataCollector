def check(record, config):
    if record.area_sqft and not config.minimum_area <= record.area_sqft <= config.maximum_area:
        record.flags.append("suspicious_area")
    ordered = [v for v in (record.carpet_sqft, record.built_up_sqft, record.super_built_up_sqft) if v]
    if ordered != sorted(ordered):
        record.flags.append("conflicting_area_hierarchy")
    if record.calculated_ppsf and record.reported_ppsf and (
        record.area_definition == record.reported_area_definition
    ):
        ratio = max(record.calculated_ppsf, record.reported_ppsf) / min(record.calculated_ppsf, record.reported_ppsf)
        if abs(ratio / 9 - 1) <= 0.10:
            record.flags.append("possible_square_yard_conversion_error")
