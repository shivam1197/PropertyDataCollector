from evaluation.completeness import completeness
from evaluation.cross_source_matching import compare, summarize
from evaluation.duplicate_detection import detect
from evaluation.geographical_validation import check_repeated_coordinates
from evaluation.outlier_detection import flag_outliers
from evaluation.source_scoring import score_source


def pct(numerator, denominator):
    return 100 * numerator / denominator if denominator else None


def evaluate(records, descriptions, config):
    check_repeated_coordinates(records, config.coordinate_repeat_min)
    flag_outliers(records, config)
    matches = detect(records, descriptions, config.duplicate_threshold)
    duplicate_ids = {match[field] for match in matches for field in ("left_id", "right_id")}
    metrics, missing_fields = [], []
    for source in dict.fromkeys(config.sources):
        all_rows = [record for record in records if record.source == source]
        primary = [record for record in all_rows if record.in_scope]
        comparable = [record for record in primary if record.reported_ppsf and record.calculated_ppsf
                      and "price_area_basis_unverified" not in record.flags]
        def flagged(rows, *flags):
            return sum(bool(set(flags).intersection(record.flags)) for record in rows)

        score, fields = completeness(source, all_rows)
        missing_fields.extend(fields)
        unknown = flagged(primary, "freshness_unknown", "future_listing_timestamp")
        outdated = flagged(primary, "listing_outdated")
        count = len(all_rows)
        summary = dict(
            source=source, records=count, primary_n=len(primary), price_comparable_n=len(comparable),
            completeness_pct=score,
            duplicate_candidate_pct=pct(sum(r.property_id in duplicate_ids for r in all_rows), count),
            price_inconsistent_pct=pct(flagged(comparable, "price_per_sqft_inconsistent"), len(comparable)),
            missing_coordinates_pct=pct(flagged(all_rows, "missing_coordinates"), count),
            missing_or_invalid_coordinates_pct=pct(flagged(all_rows, "missing_coordinates", "invalid_coordinates"), count),
            outside_geography_pct=pct(sum(r.geography == "outside" for r in all_rows), count),
            unknown_geography_n=sum(r.geography == "unknown" for r in all_rows),
            outlier_pct=pct(flagged(primary, "price_outlier_iqr", "price_outlier_mad"), len(primary)),
            freshness_unknown_n=unknown, outdated_n=outdated,
            fresh_n=len(primary) - unknown - outdated,
            fresh_pct=pct(len(primary) - unknown - outdated, len(primary)),
        )
        summary["quality_score"] = score_source(summary, config)
        metrics.append(summary)

    issues = [dict(property_id=r.property_id, source=r.source, url=r.url, flag=flag,
                   area_definition=r.area_definition, reported_area_definition=r.reported_area_definition,
                   area_sqft=r.area_sqft, reported_ppsf=r.reported_ppsf, calculated_ppsf=r.calculated_ppsf,
                   geography=r.geography, locality=r.locality, sub_locality=r.sub_locality,
                   published_at=r.published_at.isoformat() if r.published_at else None,
                   updated_at=r.updated_at.isoformat() if r.updated_at else None)
              for r in records for flag in dict.fromkeys(r.flags)]
    return dict(metrics=metrics, missing_fields=missing_fields, issues=issues, matches=matches,
                comparisons=compare(matches, records), groups=summarize(records))
