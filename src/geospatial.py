"""Offline Plotly 3D view over the same boundaries and reporting counts as the 2D map."""

import pandas as pd
import plotly.graph_objects as go

from src.epidemiology import COMBINED_CAPITAL, regional_case_counts
from src.locations import ADM1
from src.visualisation import boundary_coordinates, style


def largest_exterior(geometry):
    polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]

    def area_terms(ring):
        return [x0*y1 - x1*y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:])]

    ring = max((polygon[0] for polygon in polygons), key=lambda points: abs(sum(area_terms(points))))
    cross = area_terms(ring)
    area = sum(cross)
    if not area:
        return ring[0]
    return tuple(sum((a[axis] + b[axis]) * c for a, b, c in zip(ring, ring[1:], cross)) / (3 * area)
                 for axis in (0, 1))


def case_scene(data, boundaries, year, *, selected=None, dark=False):
    counts = {}
    for row in regional_case_counts(data, year).itertuples():
        region = "Kuala Lumpur" if row.region == COMBINED_CAPITAL else row.region
        if region in ADM1 and not pd.isna(row.cases):
            counts[ADM1[region]] = (row.region, int(row.cases))

    outline_x, outline_y = [], []
    for item in boundaries["features"]:
        x, y = boundary_coordinates(item["geometry"])
        outline_x.extend(x)
        outline_y.extend(y)
    fig = go.Figure(go.Scatter3d(
        x=outline_x, y=outline_y, z=[None if x is None else 0 for x in outline_x],
        mode="lines", line=dict(color="#738ca5", width=2), hoverinfo="skip", showlegend=False,
    ))
    maximum = max((value for _, value in counts.values()), default=0)
    maximum = max(maximum, 1)
    for item in boundaries["features"]:
        code = item["properties"]["shapeISO"]
        if code not in counts:
            continue
        name, count = counts[code]
        x, y = largest_exterior(item["geometry"])
        color = "#7ce6d5" if dark else "#06766c"
        opacity = 1 if selected in (None, name) else 0.35
        fig.add_scatter3d(
            x=[x, x], y=[y, y], z=[0, count], name=name, opacity=opacity,
            mode="lines+markers", line=dict(color=color, width=10), marker=dict(color=color, size=[2, 5]),
            customdata=[count, count], showlegend=False,
            hovertemplate=f"{name} · {year}<br>%{{customdata:,}} reported cases<extra></extra>",
        )
    style(fig, height=450)
    background = "#101d29" if dark else "#f0f6fb"
    foreground = "#eef7fa" if dark else "#26445c"
    fig.update_layout(
        paper_bgcolor=background, font_color=foreground, margin=dict(l=5, r=5, t=5, b=5),
        scene=dict(
            bgcolor=background, dragmode="orbit", aspectmode="manual", aspectratio=dict(x=2.8, y=1, z=0.8),
            xaxis=dict(title="Longitude °E", gridcolor="#738ca5"),
            yaxis=dict(title="Latitude °N", gridcolor="#738ca5"),
            zaxis=dict(title="Reported cases", range=[0, maximum * 1.1], gridcolor="#738ca5"),
            camera=dict(eye=dict(x=1.1, y=-1.7, z=1.25)),
        ),
    )
    return fig
