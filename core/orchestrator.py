import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from collectors import ADAPTERS
from core.evaluate import evaluate
from core.normalizer import normalize
from core.validator import validate

logger = logging.getLogger(__name__)


def collect(repo, config, inputs=None, *, mode="authorized_import", progress=None):
    if mode not in {"authorized_import", "fixture"}:
        raise ValueError("Unknown collection mode")
    inputs = inputs or {}
    started = datetime.now(timezone.utc)
    run_id = str(uuid4())
    observations, events = [], []

    def emit(source, status, **details):
        item = dict(source=source, status=status, timestamp=datetime.now(timezone.utc).isoformat(), **details)
        events.append(item)
        logger.info("collection_event %s", item)
        if progress:
            progress(item)

    for source in dict.fromkeys(config.sources):
        adapter = ADAPTERS[source]
        if source not in inputs:
            emit(source, "restricted", count=0, message=adapter.restriction)
            continue
        emit(source, "started", count=0, message="Reading supplied export")
        count, failed = 0, 0
        try:
            item = inputs[source]
            if isinstance(item, Exception):
                emit(source, "failed", count=0, message=f"Authorized feed request failed ({type(item).__name__})")
                continue
            if isinstance(item, tuple):
                name, content = item
            else:
                path = Path(item)
                name, content = path.name, path.read_bytes()
            rows = adapter.rows(content, Path(name).suffix)
        except (ValueError, OSError) as exc:
            emit(source, "failed", count=0, message=f"Could not read export ({type(exc).__name__})")
            continue
        for index, row in enumerate(rows, 1):
            if count >= config.limit:
                break
            try:
                raw, values = adapter.parse(row)
                record = normalize(values, source, str(uuid4()), started)
                validate(record, config)
            except (TypeError, ValueError, OverflowError):
                failed += 1
                emit(source, "invalid_row", row=index, message="Unrecognized or invalid property fields")
                continue
            observations.append((raw, values.get("description"), record))
            count += 1
        emit(source, "completed", count=count, invalid=failed, input_rows=len(rows))

    records = [r for _, _, r in observations]
    descriptions = {r.property_id: description for _, description, r in observations if description}
    report = evaluate(records, descriptions, config)
    run = dict(id=run_id, started_at=started.isoformat(), finished_at=datetime.now(timezone.utc).isoformat(),
               settings=config.model_dump(mode="json"), mode=mode if inputs else "live_access_check")
    repo.save(run, observations, report, events, ADAPTERS)
    return run_id
