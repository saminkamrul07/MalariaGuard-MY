"""Interactive Malaysian malaria surveillance and historical species data."""

from datetime import timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.epidemiology import (
    CASE_FIELDS, COMBINED_CAPITAL, COUNTRY, DATA_DIR, SPECIES_FIELDS, TOTAL, DataError,
    annual_case_counts, load_boundaries, read_observations, regional_case_counts,
)
from src.geospatial import case_scene
from src.moh_surveillance import INDEX_URL, BulletinError, merge_snapshot, refresh_snapshot, valid_partition
from src.references import DOSM, GEOGRAPHY, KNOWLESI_STUDY, MOH_BULLETIN, SPECIES_STUDY
from src.ui import dark_mode, heading, source_line
from src.visualisation import NAVY, TEAL, apply_dark, case_map, case_trend, case_type_chart, category_chart, style

PLOT_CONFIG = {"displaylogo": False, "scrollZoom": False}


@st.cache_data
def load(filename, fields):
    return read_observations(DATA_DIR / filename, fields)


def src_number(value):
    return "Not reported" if pd.isna(value) else f"{int(value):,}"


def plot(figure):
    if dark_mode():
        apply_dark(figure)
    st.plotly_chart(figure, use_container_width=True, theme=None, config=PLOT_CONFIG)


@st.cache_data(ttl=1800, show_spinner=False)
def check_moh():
    return refresh_snapshot()


def published_periods(data):
    current_year = max(row["year"] for row in data["periods"])
    current = [row for row in data["periods"] if row["year"] == current_year]
    previous = {(row["start"], row["end"]): row for row in data["periods"] if row["year"] == current_year - 1}
    windows = [(item["start"], item["end"]) for item in current]
    comparisons = [previous.get(window) for window in windows]
    comparable = all(comparisons)
    start, end = windows[0][0], windows[-1][1]
    covered = f"EW {start}–{end}" if valid_partition(windows, start, end) else "Available reporting windows"
    first, second = st.columns(2)
    total = sum(row["cases"] for row in current)
    first.metric(f"{current_year} notifications · {covered}", f"{total:,}")
    if comparable:
        baseline = sum(row["cases"] for row in comparisons)
        second.metric(f"{current_year - 1} · same weeks", f"{baseline:,}",
                      delta=f"{total - baseline:+,} in {current_year}", delta_color="off")
    latest_confirmation = current[-1]["confirmed"]
    if latest_confirmation:
        st.caption(f"MOH confirmed the data in the latest window on {latest_confirmation}. "
                   "Reporting coverage and the date of the source check are shown separately.")

    chart = go.Figure()
    axis = [f"EW {a}–{b}" for a, b in windows]
    for year, rows, color in ((current_year - 1, comparisons, NAVY), (current_year, current, TEAL)):
        if any(rows):
            chart.add_bar(name=str(year), x=axis, y=[row["cases"] if row else None for row in rows],
                          marker_color=color, hovertemplate="%{x} · %{y:,} notifications<extra>%{fullData.name}</extra>")
    style(chart)
    chart.update_layout(barmode="group", yaxis_title="Reported notifications")
    plot(chart)
    st.caption("Each bar covers the epidemiological weeks printed in the source. Blank comparison periods have no matching extract.")
    with st.expander("Notification counts and bulletins"):
        frame = pd.DataFrame([{
            "Year": row["year"], "First week": row["start"], "Last week": row["end"], "Notifications": row["cases"],
            "MOH confirmed": row["confirmed"], "Bulletin": f"{row['source']}#page={row['page']}",
        } for row in data["periods"]])
        st.dataframe(frame, hide_index=True, use_container_width=True,
                     column_config={"Bulletin": st.column_config.LinkColumn("MOH source")})


def published_regions(data):
    if not data["regions"]:
        st.info("A verified state and transmission breakdown is unavailable.")
        return
    snapshot = max(data["regions"], key=lambda item: (item["year"], item["end"]))
    year, end = snapshot["year"], snapshot["end"]
    st.subheader(f"State and transmission breakdown · {year} EW 1–{end}")
    st.caption("This map and transmission breakdown use the weeks shown here. National notifications above can cover later weeks.")
    regions = pd.DataFrame(snapshot["regions"])
    state = st.selectbox("State or territory for latest map", [COUNTRY, *sorted(regions["region"])],
                         key="latest_moh_state")
    map_panel, transmission = st.columns([7, 5], gap="medium")
    with map_panel:
        view = st.radio("Latest map view", ("2D", "3D"), horizontal=True, key="latest_moh_map_view")
        counts = regions.assign(year=year, category=TOTAL)
        try:
            boundaries = load_boundaries()
            selected = None if state == COUNTRY else state
            if view == "3D":
                st.plotly_chart(case_scene(counts, boundaries, year, selected=selected, dark=dark_mode()),
                                theme=None, config={"displaylogo": False, "scrollZoom": True})
            else:
                plot(case_map(counts, boundaries, year, selected=selected))
        except DataError as exc:
            st.info(str(exc))
    with transmission:
        selected_regions = regions if state == COUNTRY else regions.loc[regions["region"].eq(state)]
        categories = pd.DataFrame({"category": ["Human malaria", "Zoonotic malaria"],
                                   "cases": selected_regions[["human", "zoonotic"]].sum().tolist()})
        st.markdown(f"**{state} · {int(categories['cases'].sum()):,} notifications**")
        plot(category_chart(categories, "category", height=235))
    if "Putrajaya" not in set(regions["region"]):
        st.caption("The source lists WPKL and provides no separate Putrajaya count. Grey means no separate observation.")
    with st.expander("View the latest state table"):
        st.dataframe(regions.rename(columns={"region": "State or reporting unit", "cases": "Notifications",
                                             "human": "Human malaria", "zoonotic": "Zoonotic malaria"}),
                     hide_index=True, use_container_width=True)
    st.markdown(f"[MOH bulletin · state and transmission table]({snapshot['source']}#page={snapshot['page']})")


@st.fragment(run_every=timedelta(minutes=30))
def latest_published():
    with st.container(border=True, key="panel-live-moh"):
        st.subheader("Latest published MOH surveillance")
        st.caption("This view checks the public bulletin index when opened and every 30 minutes while the dashboard is open. Figures update when the app can verify a newly published table.")
        if st.button("Check for new MOH data", key="refresh_moh"):
            check_moh.clear()
        with st.spinner("Checking the MOH bulletin index…"):
            data, checked, verified, messages = check_moh()
        previous = st.session_state.get("moh_verified_snapshot")
        if previous:
            fresh = {
                kind: [row for row in data[kind] if f"{row['issue']}/{row['issue_year']}" in verified]
                for kind in ("periods", "regions")
            }
            try:
                data = merge_snapshot(previous, fresh)
            except BulletinError:
                data = previous
                messages = [*messages, "The new reporting windows conflict with the previous verified snapshot."]
        st.session_state["moh_verified_snapshot"] = data
        st.caption(f"Source check attempted {checked:%d %b %Y, %H:%M} MYT.")
        if verified:
            st.caption(f"MOH issues verified during the check: {', '.join(verified)}.")
        if messages:
            st.warning(" ".join(messages) + " Showing the last available verified figures.")
        st.markdown(f"[Open the official MOH bulletin index]({INDEX_URL})")

    published_periods(data)
    published_regions(data)


def case_data(data):
    national = annual_case_counts(data, COUNTRY)
    if national.empty:
        st.info("National totals are unavailable in the current extract.")
    periods = sorted(data["year"].astype(int).unique())
    with st.container(border=True, key="panel-filters"):
        st.caption(f"Reporting years {min(periods)}–{max(periods)} · Latest reporting year available: {max(periods)}")
        filter_year, filter_state = st.columns(2)
        year = filter_year.select_slider("Reporting year", periods, value=periods[-1], key="annual_reporting_year")
        regions = regional_case_counts(data, year)
        state = filter_state.selectbox("State or territory", [COUNTRY, *sorted(regions["region"])])
    trend = annual_case_counts(data, state)
    year_value = trend.loc[trend["year"].eq(year), "cases"]
    total = year_value.iloc[0] if not year_value.empty else pd.NA
    description = f"{state} · {year}"
    metric, note = st.columns([1, 2])
    matching = trend.loc[trend["year"].eq(year)]
    prior = trend.loc[trend["year"].eq(year - 1)]
    delta = None
    if pd.notna(total) and not prior.empty and pd.notna(prior["cases"].iloc[0]):
        if matching["source_id"].iloc[0] == prior["source_id"].iloc[0]:
            delta = f"{int(total - prior['cases'].iloc[0]):+,} vs {year - 1}"
    metric.metric("Reported cases", src_number(total), delta=delta, delta_color="off")
    note.markdown(f"**{description}**\n\nCase counts are notifications. They are shown without a population denominator.")
    map_panel, annual = st.columns([7, 5], gap="medium")
    with annual, st.container(border=True, key="panel-trend"):
        st.subheader("Annual reported cases")
        if trend["cases"].notna().any():
            plot(case_trend(trend))
        else:
            st.info("No annual observations are available for this selection.")
        source_line(DOSM, MOH_BULLETIN)
        st.caption("DOSM covers 2020–2024. The 2025 point comes from epidemiological weeks 1–53 in the MOH bulletin. Other MOH reports use different totals for some years.")
    with map_panel, st.container(border=True, key="panel-map"):
        st.subheader(f"State and territory distribution · {year}")
        if regions["cases"].notna().any():
            try:
                boundaries = load_boundaries()
                view = st.radio("Map view", ("2D", "3D"), horizontal=True, key="annual_moh_map_view")
                selected = None if state == COUNTRY else state
                if view == "3D":
                    st.plotly_chart(case_scene(data, boundaries, year, selected=selected, dark=dark_mode()),
                                    theme=None, config={"displaylogo": False, "scrollZoom": True})
                    st.caption("Column heights show reported case counts. Positions indicate approximate regional centroids, not case locations. Missing observations have no column. Use 2D if WebGL is unavailable.")
                else:
                    plot(case_map(data, boundaries, year, selected=selected))
            except DataError as exc:
                st.info(str(exc))
            if state == COUNTRY:
                plot(category_chart(regions, "region", height=440))
            source_line(DOSM if year < 2025 else MOH_BULLETIN, GEOGRAPHY)
            if COMBINED_CAPITAL in set(regions["region"]):
                st.caption("DOSM reports Kuala Lumpur and Putrajaya together. The 2D map shades both areas, and the 3D map and table show one combined count.")
            else:
                st.caption("The 2025 bulletin lists WPKL and gives no separate Putrajaya figure. Grey areas have no separate figure. Light teal at zero denotes a reported zero.")
            with st.expander("View the state table"):
                st.dataframe(regions[["region", "cases"]].rename(columns={"region": "State or territory", "cases": "Reported cases"}),
                             hide_index=True, use_container_width=True)
        else:
            st.info("State-level observations are unavailable for this year.")
    categories = data.loc[data["region"].eq(COUNTRY) & data["category"].isin(["Zoonotic malaria", "Human malaria"])]
    with st.container(border=True, key="panel-transmission"):
        st.subheader("Zoonotic and human malaria · Malaysia")
        if categories["cases"].notna().any():
            plot(case_type_chart(categories))
            st.caption("The bulletin’s year-end comparison covers weeks 1–52 in 2024 and weeks 1–53 in 2025. It reports transmission categories. The zoonotic category can include infections beyond a single species.")
            source_line(MOH_BULLETIN)
        else:
            st.info("National case-type observations are unavailable.")


def historical_data():
    left, right = st.columns(2, gap="medium")
    try:
        species = load("historical_species.csv", SPECIES_FIELDS)
        start, end = species[["start_year", "end_year"]].iloc[0].astype(int)
        with left, st.container(border=True, key="panel-species"):
            st.subheader(f"Species distribution · Malaysia, {start}–{end}")
            if species["cases"].notna().any():
                plot(category_chart(species, "species"))
            st.caption("Counts cover the full five-year period. The study grouped mixed infections separately.")
            source_line(SPECIES_STUDY)
    except DataError as exc:
        st.info(str(exc))

    try:
        knowlesi = load("peninsular_knowlesi.csv", CASE_FIELDS).sort_values("year")
        with right, st.container(border=True, key="panel-knowlesi"):
            st.subheader("P. knowlesi · Peninsular Malaysia, 2011–2018")
            if knowlesi["cases"].notna().any():
                plot(case_trend(knowlesi))
            st.caption("Confirmed P. knowlesi monoinfections in Peninsular Malaysia, including imported cases. Sabah, Sarawak and Labuan were outside this study.")
            source_line(KNOWLESI_STUDY)
    except DataError as exc:
        st.info(str(exc))


heading("Epidemiological Dashboard", "Explore Malaysian malaria notifications by year, geography, transmission category and parasite species.")
with st.container(key="mg-surveillance"):
    latest_tab, recent_tab, historical_tab, provenance_tab = st.tabs(
        ("Latest published", "Annual surveillance", "Historical species data", "Data provenance")
    )
    with latest_tab:
        latest_published()
    with recent_tab:
        try:
            case_data(load("malaysia_cases.csv", CASE_FIELDS))
        except DataError as exc:
            st.info(str(exc))
    with historical_tab:
        historical_data()

    with provenance_tab:
        sources = pd.read_csv(DATA_DIR.parent / "sources.csv")
        surveillance = sources.loc[sources["source_id"].isin({"DOSM25", "MOHB25", "HUSSIN20", "PHANG20", "GEOADM1"})]
        st.dataframe(surveillance[["title", "reporting_period", "publication_date", "accessed", "definition",
                                   "original_url", "limitations"]],
                     column_config={"original_url": st.column_config.LinkColumn("Source")},
                     hide_index=True, use_container_width=True)
        st.info("District-level, incidence, environmental and forecast layers are unavailable with the bundled data.")
