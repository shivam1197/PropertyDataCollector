def score_source(metrics, config):
    measures = {
        "completeness": metrics["completeness_pct"],
        "price_consistency": inverse(metrics["price_inconsistent_pct"]),
        "geography": inverse(metrics["outside_geography_pct"]),
        "coordinates": inverse(metrics["missing_or_invalid_coordinates_pct"]),
        "freshness": metrics["fresh_pct"],
    }
    if metrics["primary_n"] < config.ranking_min_samples:
        return None
    weighted = [(value, config.score_weights.get(name, 0)) for name, value in measures.items()
                if value is not None and config.score_weights.get(name, 0) > 0]
    return sum(value * weight for value, weight in weighted) / sum(weight for _, weight in weighted) if weighted else None


def inverse(value):
    return 100 - value if value is not None else None
