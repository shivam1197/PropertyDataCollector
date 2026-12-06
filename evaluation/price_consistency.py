def check(record, config):
    if not record.calculated_ppsf or not record.reported_ppsf:
        return
    if record.area_definition == "unspecified" or record.area_definition != record.reported_area_definition:
        record.flags.append("price_area_basis_unverified")
        return
    deviation = abs(record.calculated_ppsf - record.reported_ppsf) / record.reported_ppsf
    if deviation > config.price_deviation:
        record.flags.append("price_per_sqft_inconsistent")
