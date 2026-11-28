"""Show source-linked guidance for general use or matched to an assessment."""

import streamlit as st

from src.prevention import CLOTHING, FOREST, NET, REPELLENT, SYMPTOMS, TRAVEL, recommend
from src.references import KKM, WHO
from src.ui import heading, source_line

heading("Prevention Centre", "Practical ways to reduce mosquito bites and recognise when to seek medical assessment.")

assessment = st.session_state.get("malaria_assessment")
if assessment and assessment.urgent:
    st.error(assessment.clinical_message)
    source_line(KKM, WHO)

if assessment:
    display = st.radio("Show guidance", ("Matched to your answers", "All recommendations"), horizontal=True)
    actions = recommend(assessment if display == "Matched to your answers" else None)
else:
    st.page_link("pages/02_Exposure_Assessment.py", label="Complete the assessment for tailored guidance",
                 icon=":material/assignment:")
    actions = recommend()

sections = (
    ("Mosquito bite prevention", ":material/shield:", (REPELLENT, CLOTHING)),
    ("Environmental protection", ":material/bed:", (NET,)),
    ("Travel precautions", ":material/travel:", (TRAVEL,)),
    ("Symptoms and medical consultation", ":material/medical_services:", (SYMPTOMS,)),
    ("Zoonotic malaria awareness", ":material/forest:", (FOREST,)),
)

with st.container(key="mg-prevention"):
    for title, icon, choices in sections:
        relevant = [item for item in choices if item in actions]
        if relevant:
            with st.expander(title, icon=icon, expanded=len(actions) < 4):
                for item in relevant:
                    st.markdown(f"### {item.title}")
                    st.write(item.action)
                    st.markdown(f"**Why it helps** {item.rationale}")
                    source_line(*item.sources)
