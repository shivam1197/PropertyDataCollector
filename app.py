import streamlit as st

from cli import repository
from dashboard.views import browse, collection, comparison, diagnostic_map, exports

st.set_page_config(page_title="Property Data Collector", layout="wide")
st.title("Property Data Collector")

page = st.sidebar.radio("Pages", ["Collection", "Raw data", "Normalized data", "Data integrity",
                                  "Cross-platform comparison", "Source reliability", "Diagnostic map"])
repo = repository()
if page == "Collection":
    collection(repo)
    st.stop()

runs = {run["id"]: run for run in repo.runs()}
if not runs:
    st.info("Run a collection or import an authorized export to begin.")
    st.stop()
run_id = st.sidebar.selectbox("Collection run", runs,
                              format_func=lambda key: f"{runs[key]['started_at'][:19]} · {runs[key]['mode']}")
bundle = repo.read(run_id)
report = bundle["report"]
st.header(page)
st.caption(f"{bundle['run']['mode'].replace('_', ' ').title()} · {len(bundle['normalized'])} records")
if bundle["run"]["mode"] == "fixture":
    st.warning("Synthetic fixture data. Do not use these results as market evidence.")
exports(bundle)
if page == "Raw data":
    browse(bundle["raw"])
elif page == "Normalized data":
    browse(bundle["normalized"], normalized=True)
elif page == "Data integrity":
    st.dataframe(report["metrics"], width="stretch")
    if report["issues"]:
        flags = st.multiselect("Issue filters", sorted({entry["flag"] for entry in report["issues"]}))
        st.dataframe([item for item in report["issues"] if not flags or item["flag"] in flags], width="stretch")
    with st.expander("Field completeness details"):
        st.dataframe(report["missing_fields"], width="stretch")
    with st.expander("Collection events"):
        st.dataframe(bundle["events"], width="stretch")
elif page == "Cross-platform comparison":
    comparison(bundle)
elif page == "Source reliability":
    settings = bundle["run"]["settings"]
    st.caption(f"Minimum primary sample per source is {settings['ranking_min_samples']}. "
               "Scores describe observable data quality. Market accuracy is unverified.")
    st.write(settings["score_weights"])
    ranked = sorted((row for row in report["metrics"] if row["quality_score"] is not None),
                    key=lambda row: row["quality_score"], reverse=True)
    st.dataframe([dict(rank=i, **row) for i, row in enumerate(ranked, 1)], width="stretch")
    st.dataframe([row for row in report["metrics"] if row["quality_score"] is None], width="stretch")
else:
    diagnostic_map(bundle["normalized"])
