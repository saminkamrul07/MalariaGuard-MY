"""Shared Streamlit typography, page headings and citation rendering."""

import base64
import html
import json
from pathlib import Path

import streamlit as st
from streamlit.components.v1 import declare_component

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
MODELS = ROOT / "models"
RESULTS = ROOT / "results"
appearance_preference = declare_component("appearance_preference", path=str(ASSETS / "appearance"))


@st.cache_data
def embedded_asset(name: str) -> str:
    return base64.b64encode((ASSETS / name).read_bytes()).decode("ascii")


def dark_mode():
    return st.session_state.get("appearance", False)


def save_appearance():
    st.session_state.appearance = st.session_state.appearance_toggle


def chrome(pages, active):
    with st.container(key="mg-preference"):
        saved = appearance_preference(preference=st.session_state.get("appearance"), key="mg-browser-appearance")
    if isinstance(saved, bool) and "appearance" not in st.session_state:
        st.session_state.appearance = saved
    dark = dark_mode()

    font = embedded_asset("InterVariable.woff2")
    css = (ASSETS / "styles.css").read_text(encoding="utf-8")
    st.html(f"""<style>
      @font-face {{font-family: Inter; font-style: normal; font-weight: 100 900;
      font-display: swap; src: url(data:font/woff2;base64,{font}) format('woff2')}}
      {css}
      </style>""")
    if dark:
        st.html('<span class="mg-dark" hidden></span>')
    with st.container(key="mg-header"):
        brand, tools = st.columns([4, 1], vertical_alignment="center")
        brand.html("""
        <div class="mg-brand"><span class="mg-monogram" aria-hidden="true">M<span>+</span></span>
            <div><strong>MalariaGuard MY</strong><small>Malaysian Malaria Intelligence Platform</small></div>
        </div>""")
        with tools, st.popover("Settings", icon=":material/tune:"):
            st.session_state.appearance_toggle = dark
            st.toggle("Dark mode", key="appearance_toggle", on_change=save_appearance)
            st.page_link(pages[-1], label="About the Project")
    st.html('<aside class="mg-notice"><strong>Research prototype</strong>'
            '<span>For education and research only. Clinical diagnosis requires a qualified healthcare professional.</span></aside>')

    with st.container(key="mg-dock"):
        with st.container(key="mg-dock-main"):
            for item in pages:
                route = item.url_path or "home"
                with st.container(key=f"dock-{route}"):
                    if st.button(item.title, icon=item.icon, help=item.title, key=f"go-{route}",
                                 type="primary" if item == active else "secondary"):
                        st.switch_page(item)
            with st.container(key="mg-more"):
                with st.popover("More", icon=":material/more_horiz:"):
                    for item in (pages[3], *pages[5:]):
                        st.page_link(item, label=item.title, icon=item.icon)


def heading(title, subtitle):
    st.html(f'<header class="mg-heading"><h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></header>')


def source_line(*references):
    st.caption(" · ".join(reference.link for reference in references))


def render_recommendations(items):
    for item in items:
        with st.container(border=True):
            st.markdown(f"### {item.title}")
            st.write(item.action)
            st.markdown(f"**Why it helps** {item.rationale}")
            source_line(*item.sources)


def evaluation_record():
    try:
        directory = RESULTS / "metrics"
        record = json.loads((directory / "evaluation.json").read_text(encoding="utf-8"))
        run_info = json.loads((directory / "run_manifest.json").read_text(encoding="utf-8"))
        keys = ("test_images", "test_patients", "threshold", "accuracy", "sensitivity",
                "specificity", "roc_auc", "precision", "f1", "best_epoch")
        if record["model_sha256"] == run_info["model_sha256"] and all(
            isinstance(record[key], (int, float)) for key in keys
        ):
            return record
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None
