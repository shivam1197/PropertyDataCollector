from datetime import timedelta


def check(record, config):
    dates = [value for value in (record.updated_at, record.published_at) if value]
    if not dates:
        record.flags.append("freshness_unknown")
    elif max(dates) > record.collected_at:
        record.flags.append("future_listing_timestamp")
    elif record.collected_at - max(dates) > timedelta(days=config.freshness_days):
        record.flags.append("listing_outdated")
    if record.updated_at and record.published_at and record.updated_at < record.published_at:
        record.flags.append("update_precedes_publication")
