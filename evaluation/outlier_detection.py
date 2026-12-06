from collections import defaultdict
from statistics import median, quantiles

from evaluation.cross_source_matching import group


def flag_outliers(records, config):
    groups = defaultdict(list)
    for record in records:
        if record.in_scope and record.bhk is not None and record.calculated_ppsf and record.area_definition not in {None, "unspecified"}:
            groups[group(record)].append(record)
    for members in groups.values():
        if len(members) < config.outlier_min_samples:
            continue
        values = [r.calculated_ppsf for r in members]
        q1, _, q3 = quantiles(values, n=4, method="inclusive")
        center = median(values)
        mad = median(abs(value - center) for value in values)
        width = config.iqr_factor * (q3 - q1)
        for record in members:
            value = record.calculated_ppsf
            if (q3 > q1 and not q1 - width <= value <= q3 + width) or (q3 == q1 and value != q1):
                record.flags.append("price_outlier_iqr")
            if mad and 0.67448975 * abs(value - center) / mad > config.mad_z:
                record.flags.append("price_outlier_mad")
