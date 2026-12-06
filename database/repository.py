from sqlalchemy import create_engine, event, select

from database import models as t


class Repository:
    def __init__(self, url):
        self.engine = create_engine(url)
        if self.engine.dialect.name == "sqlite":
            @event.listens_for(self.engine, "connect")
            def foreign_keys(connection, _record):
                connection.execute("PRAGMA foreign_keys = ON")
        t.metadata.create_all(self.engine)

    def save(self, run, observations, report, log, adapters):
        with self.engine.begin() as connection:
            existing = set(connection.scalars(select(t.sources.c.source)))
            for source in set(run["settings"]["sources"]) - existing:
                adapter = adapters[source]
                connection.execute(t.sources.insert().values(source=source, label=adapter.label,
                                                            restriction=adapter.restriction))
            connection.execute(t.runs.insert().values(**run))
            run_id = run["id"]
            for raw, description, record in observations:
                item = record.model_dump(mode="json")
                connection.execute(t.raw_records.insert().values(id=record.property_id, run_id=run_id,
                                   source=record.source, raw=raw, description=description))
                connection.execute(t.normalized.insert().values(id=record.property_id, record=item))
                if record.price_inr is not None:
                    connection.execute(t.prices.insert().values(id=record.property_id, source=record.source,
                                       listing_id=record.listing_id, url=record.url,
                                       observed_at=item["collected_at"], price_inr=record.price_inr))
            connection.execute(t.results.insert().values(run_id=run_id, report=report))
            if report["matches"]:
                connection.execute(t.matches.insert(), [{"run_id": run_id, "candidate": m} for m in report["matches"]])
            if log:
                connection.execute(t.events.insert(), [{"run_id": run_id, "event": item} for item in log])

    def runs(self):
        with self.engine.connect() as connection:
            return [dict(row) for row in connection.execute(
                select(t.runs).where(t.runs.c.mode.in_(("authorized_import", "live_access_check"))).order_by(t.runs.c.started_at.desc(), t.runs.c.id.desc())
            ).mappings()]

    def read(self, run_id=None):
        with self.engine.connect() as connection:
            query = select(t.runs).where(t.runs.c.mode.in_(("authorized_import", "live_access_check")))
            if run_id:
                query = query.where(t.runs.c.id == run_id)
            query = query.order_by(t.runs.c.started_at.desc(), t.runs.c.id.desc()).limit(1)
            run = connection.execute(query).mappings().first()
            if run is None:
                raise LookupError("No matching run")
            run_id = run["id"]
            raw = connection.execute(select(t.raw_records).where(t.raw_records.c.run_id == run_id)
                                     .order_by(t.raw_records.c.id)).mappings().all()
            records = connection.scalars(select(t.normalized.c.record).join(t.raw_records)
                                         .where(t.raw_records.c.run_id == run_id)
                                         .order_by(t.raw_records.c.id)).all()
            report = connection.scalar(select(t.results.c.report).where(t.results.c.run_id == run_id))
            log = connection.scalars(select(t.events.c.event).where(t.events.c.run_id == run_id)
                                     .order_by(t.events.c.id)).all()
        return dict(run=dict(run), raw=[dict(property_id=r.id, source=r.source, **r.raw) for r in raw],
                    normalized=list(records), report=report, events=list(log))
