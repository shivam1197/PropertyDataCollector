from sqlalchemy import JSON, Column, Float, ForeignKey, Integer, MetaData, String, Table, Text

metadata = MetaData()

runs = Table("collection_runs", metadata,
             Column("id", String(36), primary_key=True), Column("started_at", String, nullable=False),
             Column("finished_at", String, nullable=False), Column("mode", String, nullable=False),
             Column("settings", JSON, nullable=False))
sources = Table("source_metadata", metadata,
                Column("source", String, primary_key=True), Column("label", String, nullable=False),
                Column("restriction", Text, nullable=False))
raw_records = Table("raw_records", metadata,
                    Column("id", String(36), primary_key=True),
                    Column("run_id", ForeignKey(runs.c.id), nullable=False, index=True),
                    Column("source", ForeignKey(sources.c.source), nullable=False),
                    Column("raw", JSON, nullable=False), Column("description", Text))
normalized = Table("normalized_records", metadata,
                   Column("id", ForeignKey(raw_records.c.id), primary_key=True),
                   Column("record", JSON, nullable=False))
results = Table("validation_results", metadata,
                Column("run_id", ForeignKey(runs.c.id), primary_key=True),
                Column("report", JSON, nullable=False))
matches = Table("duplicate_matches", metadata,
                Column("id", Integer, primary_key=True),
                Column("run_id", ForeignKey(runs.c.id), nullable=False, index=True),
                Column("candidate", JSON, nullable=False))
prices = Table("price_observations", metadata,
               Column("id", ForeignKey(raw_records.c.id), primary_key=True),
               Column("source", ForeignKey(sources.c.source), nullable=False),
               Column("listing_id", String, index=True), Column("url", Text),
               Column("observed_at", String, nullable=False),
               Column("price_inr", Float, nullable=False))
events = Table("collection_events", metadata,
               Column("id", Integer, primary_key=True),
               Column("run_id", ForeignKey(runs.c.id), nullable=False, index=True),
               Column("event", JSON, nullable=False))
