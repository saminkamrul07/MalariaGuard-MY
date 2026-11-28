"""MalariaGuard MY Streamlit entry point."""

import streamlit as st

from src.ui import chrome
from src.assistance import assistance_panel

st.set_page_config(page_title="MalariaGuard MY", page_icon=":material/health_and_safety:", layout="wide",
                   initial_sidebar_state="collapsed")

pages = [
    st.Page("pages/00_Overview.py", title="Overview", icon=":material/home:", default=True),
    st.Page("pages/01_AI_Detection.py", title="AI Detection", icon=":material/biotech:", url_path="detection"),
    st.Page("pages/02_Exposure_Assessment.py", title="Exposure Assessment", icon=":material/assignment:", url_path="exposure"),
    st.Page("pages/03_Prevention_Centre.py", title="Prevention Centre", icon=":material/health_and_safety:", url_path="prevention"),
    st.Page("pages/04_Surveillance_Dashboard.py", title="Epidemiological Dashboard",
            icon=":material/monitoring:", url_path="surveillance"),
    st.Page("pages/05_Research_Methodology.py", title="Research and Methodology",
            icon=":material/science:", url_path="research"),
    st.Page("pages/07_Research_Reports.py", title="Research Reports", icon=":material/description:", url_path="reports"),
    st.Page("pages/08_Scientific_Resources.py", title="Scientific Resources", icon=":material/menu_book:", url_path="resources"),
    st.Page("pages/06_About.py", title="About the Project", icon=":material/info:", url_path="about"),
]
page = st.navigation(pages, position="hidden")
chrome(pages, page)
assistance_panel(st)
page.run()
