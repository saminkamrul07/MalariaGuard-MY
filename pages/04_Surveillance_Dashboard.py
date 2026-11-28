"""Interactive Malaysian malaria surveillance and historical species data."""

import pandas as pd
import streamlit as st

from src.epidemiology import (
    CASE_FIELDS, COMBINED_CAPITAL, COUNTRY, DATA_DIR, SPECIES_FIELDS, DataError,
    annual_case_counts, load_boundaries, read_observations, regional_case_counts,
)
from src.geospatial import case_scene
from src.references import DOSM, GEOGRAPHY, KNOWLESI_STUDY, MOH_BULLETIN, SPECIES_STUDY
from src.ui import dark_mode, heading, source_line
from src.visualisation import apply_dark, case_map, case_trend, case_type_chart, category_chart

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


def case_data(data):
    national = annual_case_counts(data, COUNTRY)
    if national.empty:
        st.info("National totals are unavailable in the current extract.")
    periods = sorted(data["year"].astype(int).unique())
    with st.container(border=True, key="panel-filters"):
        st.caption(f"Reporting years {min(periods)}–{max(periods)} · Latest reporting year available: {max(periods)}")
        filter_year, filter_state = st.columns(2)
        year = filter_year.select_slider("Reporting year", periods, value=periods[-1])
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
                view = st.radio("Map view", ("2D", "3D"), horizontal=True)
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
    recent_tab, historical_tab, provenance_tab = st.tabs(("Recent surveillance", "Historical species data", "Data provenance"))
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
