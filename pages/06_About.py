"""Explain the portfolio project's purpose and use boundaries."""

import os
from pathlib import Path

import streamlit as st

from src.references import PHIL
from src.ui import ROOT, heading, source_line

heading("About the Project", "An AI-Assisted Malaria Detection, Epidemiological Surveillance and Prevention System for Malaysia")
with st.container(border=True, key="panel-purpose"):
    st.subheader("Project purpose")
    st.write("MalariaGuard MY is an undergraduate biomedical sciences portfolio project for students, educators and public health researchers. It combines a cell-image benchmark, a Malaysian exposure questionnaire, evidence-based prevention information and historical surveillance datasets.")
    st.write("The Malaysian public health modules address zoonotic malaria, including P. knowlesi. The image model was trained on NLM data from Bangladesh and has yet to undergo external clinical validation.")
with st.container(border=True, key="panel-privacy"):
    st.subheader("Data and privacy")
    st.write("The application processes images and questionnaire responses in the active Streamlit session. Use de-identified, appropriately authorised cell images and avoid including any patient details in filenames.")
    st.write("The application uses historical aggregate surveillance counts. Each data view identifies its reporting period and source.")
with st.container(key="mg-about"):
    objectives, stack = st.columns(2, gap="medium")
    with objectives, st.container(border=True, key="panel-objectives"):
        st.subheader("Research objectives")
        st.write("Evaluate a cropped-cell classifier and make Malaysian surveillance, exposure education and prevention guidance accessible in a single research prototype.")
    with stack, st.container(border=True, key="panel-technology"):
        st.subheader("Technology")
        st.write("Python and Streamlit power the interface. TensorFlow and Keras run MobileNetV2 inference. Pandas and Plotly support surveillance exploration.")
with st.expander("Study limitations and future work"):
    st.write("The cell benchmark requires external validation on Malaysian samples, including appropriate representation of P. knowlesi. The research methodology describes patient-level evaluation and compatible data for future surveillance work.")
source_line(PHIL)
st.page_link("pages/05_Research_Methodology.py", label="View methodology and references", icon=":material/science:")
report = ROOT / "docs" / "PROJECT_REPORT.md"
if report.is_file():
    st.download_button("Download the scientific report", report.read_text(encoding="utf-8"),
                       file_name="MalariaGuard-MY-report.md", mime="text/markdown")


archive_path = os.environ.get("MALARIAGUARD_PROJECT_ARCHIVE")
if archive_path:
    archive = Path(archive_path)
    if archive.is_file() and archive.suffix == ".zip":
        st.download_button("Download the complete project ZIP", archive.read_bytes(),
                           file_name="MalariaGuard-MY.zip", mime="application/zip")
