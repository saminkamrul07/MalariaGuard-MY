import pandas as pd
import pytest

from src.epidemiology import (
    CASE_FIELDS, DATA_DIR, SPECIES_FIELDS, DataError, annual_case_counts, load_boundaries,
    read_observations, regional_case_counts,
)
from src.locations import ADM1
from src.visualisation import case_map, case_trend


def test_verified_surveillance_values_and_reconciliation():
    data = read_observations(DATA_DIR / "malaysia_cases.csv", CASE_FIELDS)
    national = annual_case_counts(data, "Malaysia")
    assert national["cases"].tolist() == [2839, 3688, 2807, 3629, 2384, 2592]
    for row in national.itertuples():
        assert regional_case_counts(data, row.year)["cases"].sum(min_count=1) == row.cases
    assert data.loc[data["category"].ne("All malaria")].groupby("year")["cases"].sum().tolist() == [2384, 2592]
    species = read_observations(DATA_DIR / "historical_species.csv", SPECIES_FIELDS)
    assert species["cases"].sum() == 16_500
    knowlesi = read_observations(DATA_DIR / "peninsular_knowlesi.csv", CASE_FIELDS)
    assert knowlesi["cases"].sum() == 2_767


def test_explicit_zero_and_missing_are_distinct(tmp_path):
    file = tmp_path / "partial.csv"
    file.write_text("year,region,category,cases,source_id\n"
                    "2020,Malaysia,All malaria,0,DOSM25\n"
                    "2022,Malaysia,All malaria,,DOSM25\n"
                    "2023,Malaysia,All malaria,5,DOSM25\n", encoding="utf-8")
    observed = annual_case_counts(read_observations(file, CASE_FIELDS), "Malaysia")
    assert observed.iloc[0]["cases"] == 0
    assert pd.isna(observed.iloc[1]["cases"])
    assert list(case_trend(observed).data[0].y) == [0, None, None, 5]


def test_missing_and_malformed_files(tmp_path):
    file = tmp_path / "partial.csv"
    with pytest.raises(DataError, match="unavailable"):
        read_observations(file, CASE_FIELDS)
    file.write_text("year,region,category,cases,source_id\n2022,Malaysia,All malaria,-5,DOSM25\n", encoding="utf-8")
    with pytest.raises(DataError, match="invalid format"):
        read_observations(file, CASE_FIELDS)


def test_map_distinguishes_zero_from_no_separate_figure():
    data = read_observations(DATA_DIR / "malaysia_cases.csv", CASE_FIELDS)
    boundaries = load_boundaries()
    assert {f["properties"]["shapeISO"] for f in boundaries["features"]} == set(ADM1.values())
    traces = {trace.name: trace for trace in case_map(data, boundaries, 2025).data}
    assert traces["Putrajaya · No separate figure"].fillcolor == "#D9E1E8"
    assert traces["Labuan · 0 reported cases"].fillcolor != "#D9E1E8"
    assert traces["Sabah · 1,192 reported cases"].fill == "toself"
