"""Plotly figures for Malaysian historical surveillance."""

import pandas as pd
import plotly.graph_objects as go
from plotly.colors import sample_colorscale

from src.epidemiology import COMBINED_CAPITAL, regional_case_counts
from src.locations import ADM1

TEAL = "#087F76"
NAVY = "#294B73"
GRID = "#E4EDF1"
SOURCE_LABEL = {"DOSM25": "DOSM compendium", "MOHB25": "MOH epidemiology bulletin",
                "HUSSIN20": "Hussin et al.", "PHANG20": "Phang et al."}


def style(fig, height=340):
    fig.update_layout(height=height, margin=dict(l=20, r=20, t=24, b=24),
                      font=dict(family="Inter, sans-serif", color="#334155", size=13),
                      paper_bgcolor="white", plot_bgcolor="white",
                      legend=dict(orientation="h", y=1.14, x=0))
    fig.update_xaxes(gridcolor=GRID, zeroline=False, automargin=True)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, automargin=True)
    return fig


def case_trend(data):
    fig = go.Figure()
    for index, (source, frame) in enumerate(data.groupby("source_id", sort=False)):
        years = list(range(int(frame["year"].min()), int(frame["year"].max()) + 1))
        counts = frame.set_index("year")["cases"].reindex(years)
        fig.add_scatter(x=years, y=[None if pd.isna(x) else int(x) for x in counts],
                        name=SOURCE_LABEL[source], mode="lines+markers", connectgaps=False,
                        line=dict(color=(TEAL, NAVY)[index % 2], width=3),
                        marker=dict(size=8, symbol="circle" if len(frame) > 1 else "diamond"),
                        hovertemplate="%{x} · %{y:,} reported cases<extra>%{fullData.name}</extra>")
    style(fig)
    fig.update_xaxes(dtick=1, title="Reporting year")
    fig.update_yaxes(rangemode="tozero", title="Reported cases", tickformat=",d")
    fig.update_layout(showlegend=data["source_id"].nunique() > 1)
    return fig


def case_type_chart(data):
    fig = go.Figure()
    for category, color in (("Zoonotic malaria", TEAL), ("Human malaria", NAVY)):
        group = data.loc[data["category"].eq(category)].sort_values("year")
        fig.add_bar(x=group["year"].astype(str).tolist(),
                    y=[None if pd.isna(x) else int(x) for x in group["cases"]],
                    name=category, marker_color=color, hovertemplate="%{x} · %{y:,} cases<extra>%{fullData.name}</extra>")
    style(fig)
    fig.update_layout(barmode="stack")
    fig.update_xaxes(title="Reporting year", type="category")
    fig.update_yaxes(title="Reported cases", tickformat=",d")
    return fig


def category_chart(data, category, *, height=360):
    shown = data.dropna(subset=["cases"]).sort_values("cases")
    fig = go.Figure(go.Bar(x=shown["cases"].astype(int).tolist(), y=shown[category].tolist(),
                           orientation="h", marker_color=TEAL,
                           hovertemplate="%{y} · %{x:,} reported cases<extra></extra>"))
    style(fig, height)
    fig.update_xaxes(title="Reported cases", tickformat=",d")
    return fig


def boundary_coordinates(geometry):
    """Flatten polygon rings while keeping separate islands and interior boundaries."""
    polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    longitudes, latitudes = [], []
    for polygon in polygons:
        for ring in polygon:
            for longitude, latitude in ring:
                longitudes.append(longitude)
                latitudes.append(latitude)
            longitudes.append(None)
            latitudes.append(None)
    return longitudes, latitudes


def case_map(data, boundaries, year, *, selected=None):
    counts = {}
    for row in regional_case_counts(data, year).itertuples():
        names = ("Kuala Lumpur", "Putrajaya") if row.region == COMBINED_CAPITAL else (row.region,)
        for name in names:
            if name in ADM1 and not pd.isna(row.cases):
                counts[ADM1[name]] = (row.region, int(row.cases))

    colors = [[0.0, "rgb(198,232,229)"], [0.23, "rgb(102,196,185)"], [1.0, "rgb(7,95,88)"]]
    maximum = max(1, max((value for _, value in counts.values()), default=0))
    fig = go.Figure()
    features = sorted(boundaries["features"], key=lambda feature: feature["properties"]["shapeISO"])
    names_by_code = {code: name for name, code in ADM1.items()}
    for feature in features:
        code = feature["properties"]["shapeISO"]
        region, count = counts.get(code, (names_by_code.get(code, feature["properties"]["shapeName"]), None))
        if count is None:
            color, description = "#D9E1E8", "No separate figure"
        elif selected is not None and region != selected:
            color, description = "#EAF0F4", "Outside selection"
        else:
            color = sample_colorscale(colors, [count / maximum])[0]
            description = f"{count:,} reported cases"
        x, y = boundary_coordinates(feature["geometry"])
        fig.add_scatter(x=x, y=y, mode="lines", fill="toself", fillcolor=color,
                        line=dict(color="#FFFFFF", width=0.8), name=f"{region} · {description}",
                        hoveron="fills", hoverinfo="name", showlegend=False)
    if counts:
        fig.add_scatter(x=[None, None], y=[None, None], mode="markers", hoverinfo="skip", showlegend=False,
                        marker=dict(color=[0, maximum], colorscale=colors, cmin=0, cmax=maximum,
                                    showscale=True, colorbar=dict(title="Cases", thickness=12,
                                                                 tickformat=",d", len=0.72)))
    style(fig, 350)
    fig.update_layout(margin=dict(l=5, r=5, t=0, b=0), dragmode="pan")
    fig.update_xaxes(visible=False, range=[98.4, 120.1], constrain="domain")
    fig.update_yaxes(visible=False, range=[0.5, 7.8], scaleanchor="x", scaleratio=1, constrain="domain")
    return fig


def apply_dark(figure):
    """Give a surveillance figure the same palette as the dark interface."""
    figure.update_layout(font_color="#EAF1FA", paper_bgcolor="#162235", plot_bgcolor="#162235")
    figure.update_xaxes(gridcolor="#364861")
    figure.update_yaxes(gridcolor="#364861")
    line_colors = {TEAL: "#65D9C5", NAVY: "#8EB3FF"}
    for trace in figure.data:
        if trace.type == "bar":
            trace.marker.color = line_colors.get(trace.marker.color, trace.marker.color)
        elif trace.type == "scatter" and trace.fill == "toself":
            trace.line.color = "#162235"
        elif trace.type == "scatter" and trace.line.color in line_colors:
            trace.line.color = line_colors[trace.line.color]
