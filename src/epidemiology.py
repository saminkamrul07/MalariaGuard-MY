"""Load versioned surveillance observations with explicit missingness."""

import json
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"
CASE_FIELDS = ("year", "region", "category", "cases", "source_id")
SPECIES_FIELDS = ("start_year", "end_year", "species", "cases", "source_id")
TOTAL = "All malaria"
COUNTRY = "Malaysia"
COMBINED_CAPITAL = "Kuala Lumpur incl. Putrajaya"
SOURCES = {"DOSM25", "MOHB25", "HUSSIN20", "PHANG20"}


class DataError(ValueError):
    """A surveillance file is unavailable or violates the data contract."""


def read_observations(path: Path, fields: tuple[str, ...]) -> pd.DataFrame:
    try:
        data = pd.read_csv(path, dtype="string", keep_default_na=False)
        if not set(fields).issubset(data.columns):
            raise ValueError("Missing required columns")
        data = data.loc[:, list(fields)].copy()
        keys = [column for column in fields if column != "cases"]
        if data.empty or data[keys].eq("").any().any() or data.duplicated(keys).any():
            raise ValueError("Empty or duplicate data keys")
        if not set(data["source_id"]).issubset(SOURCES):
            raise ValueError("Unrecognised source ID")
        for column in ("cases", "year", "start_year", "end_year"):
            if column not in data:
                continue
            values = data[column].str.strip()
            present = values.ne("") if column == "cases" else pd.Series(True, index=data.index)
            if not values[present].str.fullmatch(r"[0-9]+").all():
                raise ValueError(f"Invalid {column}")
            data[column] = pd.to_numeric(values.where(present), errors="raise").astype("Int64")
    except (OSError, ValueError, TypeError, OverflowError) as exc:
        raise DataError(f"{path.name} is unavailable or has an invalid format.") from exc
    return data


def annual_case_counts(data: pd.DataFrame, region: str) -> pd.DataFrame:
    filtered = data.loc[data["region"].eq(region) & data["category"].eq(TOTAL)].sort_values("year")
    if filtered["year"].duplicated().any():
        raise DataError("Multiple observations exist for the same geography and year.")
    return filtered


def regional_case_counts(data: pd.DataFrame, year: int) -> pd.DataFrame:
    return data.loc[data["year"].eq(year) & data["category"].eq(TOTAL)
                    & data["region"].ne(COUNTRY)].sort_values("cases", ascending=False)


def load_boundaries(directory: Path = DATA_DIR) -> dict:
    try:
        shape = json.loads((directory / "malaysia_adm1.geojson").read_text(encoding="utf-8"))
        if shape["type"] != "FeatureCollection" or not shape["features"]:
            raise ValueError("Missing geographical features")
        for entry in shape["features"]:
            if entry["geometry"]["type"] not in {"Polygon", "MultiPolygon"} or not entry["properties"]["shapeISO"]:
                raise ValueError("Invalid ADM1 feature")
        return shape
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise DataError("The state boundary file is unavailable.") from exc
