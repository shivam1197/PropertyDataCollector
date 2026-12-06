from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from collectors import ADAPTERS
from core.config import Settings
from core.orchestrator import collect
from core.validator import RESIDENTIAL
from exporters.reports import render


def collection(repo):
    defaults = Settings.load()
    with st.form("collection"):
        left, right = st.columns(2)
        city = left.text_input("City", defaults.city)
        locality = right.text_input("Locality", defaults.locality)
        phases = left.text_input("Sub-localities or phases, comma-separated", ", ".join(defaults.phases))
        transaction = right.selectbox("Transaction", ["sale", "rent"], index=["sale", "rent"].index(defaults.transaction))
        bhk = left.multiselect("BHK (empty includes all)", list(range(11)), default=defaults.bhk)
        property_types = right.multiselect("Residential property type", sorted(RESIDENTIAL), default=defaults.property_types)
        sources = st.multiselect("Sources", list(ADAPTERS), default=defaults.sources,
                                 format_func=lambda source: ADAPTERS[source].label)
        limit = st.number_input("Maximum records per source", 1, 100, defaults.limit)
        uploads = {}
        for source, adapter in ADAPTERS.items():
            upload = st.file_uploader(f"{adapter.label} authorized export", type=["csv", "json"], key=source)
            if upload is not None:
                uploads[source] = (Path(upload.name).name, upload.getvalue())
        mode = st.selectbox("Input provenance", ["Authorized exports", "Synthetic fixtures"])
        submitted = st.form_submit_button("Start collection")
    if submitted:
        if not sources or not city.strip() or not locality.strip():
            st.error("Select at least one source and enter a city and locality.")
            return
        config = defaults.model_copy(update=dict(city=city, locality=locality, bhk=bhk,
            property_types=property_types, phases=[x.strip() for x in phases.split(",") if x.strip()],
            transaction=transaction, sources=sources, limit=limit))
        output = st.empty()
        bar = st.progress(0)
        events = []

        def progress(item):
            events.append(item)
            output.dataframe(events, width="stretch")
            finished = sum(row["status"] in {"completed", "restricted", "failed"} for row in events)
            bar.progress(min(1.0, finished / len(sources)))

        run = collect(repo, config, {k: v for k, v in uploads.items() if k in sources},
                      mode="fixture" if mode == "Synthetic fixtures" else "authorized_import", progress=progress)
        st.success(f"Run saved · {run}")


def browse(rows, normalized=False):
    if not rows:
        st.info("This run contains no records.")
        return
    frame = pd.DataFrame(rows)
    fields = ["source", "locality", "geography", "bhk", "property_type"] if normalized else ["source"]
    for name in fields:
        if name in frame:
            choices = sorted(frame[name].dropna().unique(), key=str)
            selected = st.multiselect(name.replace("_", " ").title(), choices)
            if selected:
                frame = frame[frame[name].isin(selected)]
    if normalized:
        for name in ("price_inr", "area_sqft"):
            values = frame[name].dropna()
            if len(values) and values.min() < values.max():
                low, high = st.slider(name.replace("_", " ").title(), float(values.min()), float(values.max()),
                                      (float(values.min()), float(values.max())))
                frame = frame[frame[name].isna() | frame[name].between(low, high)]
    st.dataframe(frame, width="stretch", hide_index=True)
    if not normalized:
        from exporters.reports import spreadsheet_value

        st.download_button("Download filtered raw data", frame.map(spreadsheet_value).to_csv(index=False),
                           "raw-records.csv", "text/csv")


def comparison(bundle):
    report = bundle["report"]
    st.dataframe(report["groups"], width="stretch")
    rows = [r for r in bundle["normalized"] if r["in_scope"] and r["calculated_ppsf"]
            and r["area_definition"] not in {None, "unspecified"}]
    if rows:
        frame = pd.DataFrame(rows)
        frame["cohort"] = (frame["property_type"] + " · " + frame["bhk"].fillna("unknown").astype(str)
                           + " BHK · " + frame["area_definition"])
        cohort = st.selectbox("Comparable group", sorted(frame["cohort"].unique()))
        frame = frame[frame["cohort"] == cohort]
        sizes = frame.groupby("source")["property_id"].transform("size")
        frame["source_sample"] = frame["source"] + " (n=" + sizes.astype(str) + ")"
        st.plotly_chart(px.box(frame, x="source_sample", y="calculated_ppsf", color="source", points="all",
                              title=f"INR per square foot · {cohort}"), width="stretch")
    else:
        st.info("No price-per-square-foot samples with a known area definition.")
    st.subheader("Potential cross-platform matches")
    st.dataframe(report["comparisons"], width="stretch")


def diagnostic_map(records):
    plotted = []
    for row in records:
        flags = row["flags"]
        if row["latitude"] is None or row["longitude"] is None or "invalid_coordinates" in flags:
            continue
        precision = "Unverified precision"
        if "approximate_coordinates" in flags:
            precision = "Approximate locality"
        elif (row["coordinate_precision"] in {"verified building", "verified property"}
              and "review_claimed_coordinate_precision" not in flags):
            precision = "Source-reported verified property"
        plotted.append(row | {"precision": precision})
    if not plotted:
        st.info("No valid coordinates available.")
        return
    frame = pd.DataFrame(plotted)
    figure = px.scatter_map(frame, lat="latitude", lon="longitude", color="source",
                            hover_data=["precision", "geography", "listing_id"], map_style="open-street-map",
                            zoom=10, center={"lat": frame.latitude.median(), "lon": frame.longitude.median()})
    figure.update_traces(marker={"size": 10})
    for trace in figure.data:
        mask = frame["source"] == trace.name
        trace.marker.opacity = [1.0 if p == "Source-reported verified property" else 0.45
                                for p in frame.loc[mask, "precision"]]
    st.caption("Solid markers indicate source-reported verification. Faded markers show approximate or unverified coordinates.")
    st.plotly_chart(figure, width="stretch")


def exports(bundle):
    for column, (label, kind, extension, mime) in zip(st.columns(3), (
        ("Excel", "excel", "xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ("CSV tables", "csv", "zip", "application/zip"),
        ("JSON", "json", "json", "application/json"),
    )):
        column.download_button(label, render(bundle, kind), f"property-report.{extension}", mime)
