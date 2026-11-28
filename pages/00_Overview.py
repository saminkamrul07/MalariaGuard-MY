"""Overview of the MalariaGuard MY research modules and published data."""

import streamlit as st

from src.epidemiology import CASE_FIELDS, COUNTRY, DATA_DIR, TOTAL, DataError, annual_case_counts, read_observations
from src.references import DOSM, MOH_BULLETIN, PHIL
from src.ui import dark_mode, embedded_asset, evaluation_record
from src.visualisation import apply_dark, case_trend


def module_icon(name):
    return f'<i style="--mg-icon-image:url(data:image/svg+xml;base64,{embedded_asset(f"icons/{name}.svg")})"></i>'


photograph = embedded_asset("cdc-phil-4885.jpg")
st.html(f"""
<section class="mg-hero">
  <div>
    <div class="mg-eyebrow">AI-POWERED MALARIA RESEARCH</div>
    <h1>Intelligence for a <span>Malaria-Free Future.</span></h1>
    <p>An interdisciplinary research platform combining artificial intelligence, epidemiological
    surveillance and evidence-based malaria prevention, with a focus on Malaysia.</p>
    <div class="mg-actions">
      <a href="detection" target="_self">Launch AI Detection</a>
      <a href="surveillance" target="_self">Explore Epidemiological Data</a>
    </div>
  </div>
  <figure>
    <img src="data:image/jpeg;base64,{photograph}" width="700" height="466"
         alt="Thin blood smear photomicrograph showing red blood cells and Plasmodium falciparum parasites">
    <figcaption>Thin blood smear · <a href="{PHIL.url}" target="_blank" rel="noopener noreferrer">CDC / Dr Greene</a></figcaption>
  </figure>
</section>""")

stats = []
cases = None
try:
    cases = read_observations(DATA_DIR / "malaysia_cases.csv", CASE_FIELDS)
    national = cases.loc[cases["region"].eq(COUNTRY)]
    snapshot_year = national.loc[national["category"].eq(TOTAL), "year"].max()
    recent = national.loc[national["year"].eq(snapshot_year)].set_index("category")["cases"].dropna()
    for category, label in ((TOTAL, "Reported malaria cases"), ("Zoonotic malaria", "Zoonotic cases"),
                            ("Human malaria", "Human malaria cases")):
        if category in recent.index:
            source = "MOH bulletin" if snapshot_year == 2025 else "DOSM"
            stats.append((f"{recent[category]:,}", label, f"Malaysia · {snapshot_year} · {source}", "activity"))
except DataError:
    st.info("The surveillance snapshot is temporarily unavailable.")

benchmark = evaluation_record()
if benchmark is not None:
    stats.append((f"{benchmark['accuracy']:.1%}", "Held-out cell accuracy",
                  f"Internal benchmark · {benchmark['test_images']:,} cells", "microscope"))
if stats:
    cards = "".join(f'<div class="mg-stat"><span class="mg-stat-icon" aria-hidden="true">{module_icon(icon)}</span>'
                    f'<strong>{value}</strong><span>{label}</span><small>{source}</small></div>'
                    for value, label, source, icon in stats)
    st.html(f'<section class="mg-section"><h2>Research at a glance</h2><div class="mg-grid">{cards}</div></section>')
    if cases is not None and recent.size:
        st.caption((MOH_BULLETIN if snapshot_year == 2025 else DOSM).link)

MODULES = (
    ("detection", "AI Detection", "Analyse a cropped microscopy cell image with MobileNetV2.", "Open laboratory", True, "microscope"),
    ("exposure", "Exposure Assessment", "Review recent travel, outdoor activities and bite protection.", "Start assessment", False, "clipboard-list"),
    ("prevention", "Prevention Centre", "Find evidence-based guidance for work, travel and outdoor stays.", "Browse guidance", False, "shield-check"),
    ("surveillance", "Epidemiological Dashboard", "Compare Malaysian case notifications across years, states and parasite species.", "Explore surveillance", True, "chart-no-axes-combined"),
)
module_cards = "".join(
    f'<a class="mg-card{" mg-wide" if wide else ""}" href="{route}" target="_self">'
    f'<span class="mg-icon" aria-hidden="true">{module_icon(icon)}</span><h3>{title}</h3><p>{description}</p>'
    f'<small>{action} <span aria-hidden="true">↗</span></small></a>'
    for route, title, description, action, wide, icon in MODULES
)
st.html(f'<section class="mg-section"><h2>Research modules</h2><div class="mg-grid">{module_cards}</div></section>')

if cases is not None:
    with st.expander("Preview national case trends"):
        figure = case_trend(annual_case_counts(cases, COUNTRY))
        if dark_mode():
            apply_dark(figure)
        st.plotly_chart(figure, theme=None, config={"displaylogo": False, "scrollZoom": False})

highlights = (
    ("Deep learning", "MobileNetV2 and patient-separated evaluation.", "research"),
    ("Parasitology", "Blood-stage infection and zoonotic transmission.", "research"),
    ("Epidemiology", "Malaysian notifications and historical species data.", "surveillance"),
    ("Prevention evidence", "Source-linked actions for mosquito bite prevention.", "prevention"),
)
editorial_cards = "".join(
    f'<a class="mg-card" href="{route}" target="_self"><h3>{title}</h3><p>{copy}</p>'
    '<small>Explore <span aria-hidden="true">↗</span></small></a>'
    for title, copy, route in highlights
)
st.html(f'<section class="mg-section mg-editorial"><h2>Research foundations</h2>'
        f'<div class="mg-grid">{editorial_cards}</div></section>')
