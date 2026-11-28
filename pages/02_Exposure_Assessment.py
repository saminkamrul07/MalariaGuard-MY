"""Collect anonymous questionnaire answers and show the corresponding rules."""

import streamlit as st

from src.exposure_assessment import Answers, assess
from src.locations import STATES
from src.prevention import recommend
from src.references import KKM, WHO
from src.ui import heading, render_recommendations, source_line

FREQUENCIES = ("Not applicable", "Always", "Sometimes", "Never")
heading("Exposure Assessment", "Review recent travel, outdoor exposure and mosquito bite prevention for the past four weeks.")

STEPS = ("Travel and environment", "Work and recreation", "Mosquito bite protection", "Recent symptoms")
step = st.session_state.get("exposure_step", 0)
saved = st.session_state.get("exposure_answers", {})
if st.session_state.get("malaria_assessment") is None:
    st.progress((step + 1) / len(STEPS), text=f"Step {step + 1} of {len(STEPS)} · {STEPS[step]}")
    with st.form(f"exposure_step_{step}", border=True):
        st.subheader(STEPS[step])
        if step == 0:
            residence = saved.get("residence")
            responses = {
                "residence": st.selectbox("State or federal territory of residence", STATES,
                                          index=STATES.index(residence) if residence in STATES else None,
                                          placeholder="Choose if applicable"),
                "visited_states": st.multiselect("Malaysian states or territories visited", STATES,
                                                 default=saved.get("visited_states", [])),
                "international_travel": st.checkbox("Recent international travel", saved.get("international_travel", False)),
                "forest_or_rural": st.checkbox("Spent time in a forest or rural area", saved.get("forest_or_rural", False)),
            }
        elif step == 1:
            responses = {
                "work": st.multiselect("Outdoor work", ["Agriculture", "Plantation", "Forestry", "Other outdoor work"],
                                       default=saved.get("work", [])),
                "hiking_or_camping": st.checkbox("Went hiking or camping", saved.get("hiking_or_camping", False)),
                "dusk_or_night": st.checkbox("Spent time outdoors around dusk or at night", saved.get("dusk_or_night", False)),
                "sleeping_outside": st.checkbox("Slept outdoors", saved.get("sleeping_outside", False)),
            }
        elif step == 2:
            responses = {
                key: st.selectbox(label, FREQUENCIES, index=FREQUENCIES.index(saved.get(key, FREQUENCIES[0])))
                for key, label in (("repellent", "Used repellent"), ("protective_clothing", "Wore protective clothing"),
                                   ("bed_net", "Used a mosquito net when sleeping"))
            }
        else:
            responses = {key: st.checkbox(key.title(), saved.get(key, False)) for key in ("fever", "chills", "headache")}

        back, forward = st.columns(2)
        previous = back.form_submit_button("Previous", disabled=step == 0)
        submitted = forward.form_submit_button("Review my exposure" if step == len(STEPS) - 1 else "Next",
                                               type="primary")
    if submitted or previous:
        saved = {**saved, **responses}
        st.session_state.exposure_answers = saved
        if previous:
            st.session_state.exposure_step = step - 1
        elif step < len(STEPS) - 1:
            st.session_state.exposure_step = step + 1
        else:
            st.session_state.malaria_assessment = assess(Answers(
                **{**saved, "visited_states": tuple(saved["visited_states"]), "work": tuple(saved["work"])}
            ))
        st.rerun()

assessment = st.session_state.get("malaria_assessment")
if assessment is not None:
    st.subheader("Your assessment")
    st.caption("Seek prompt assessment" if assessment.urgent else
               "Exposure factors identified" if assessment.findings else "No covered exposure factors reported")
    if assessment.urgent:
        st.error(assessment.clinical_message)
    else:
        st.info(assessment.clinical_message)
    source_line(KKM, WHO)
    if assessment.findings:
        for finding in assessment.findings:
            st.markdown(f"**{finding.title}** · {finding.detail}")
            source_line(finding.source)
    else:
        st.write("Your answers did not identify the exposure activities covered by these rules. Some relevant exposures may be unknown.")
    geography = assessment.answers
    if geography.residence or geography.visited_states:
        st.caption("Residence and travel provide context. Exposure depends on your activities and itinerary within each area.")
        if geography.residence:
            st.write(f"Residence · {geography.residence}")
        if geography.visited_states:
            st.write(f"Domestic travel · {', '.join(geography.visited_states)}")
    st.subheader("Prevention actions for your answers")
    render_recommendations(recommend(assessment))
    st.page_link("pages/03_Prevention_Centre.py", label="Open Prevention Centre", icon=":material/shield:")
    edit, dismiss = st.columns(2)
    if edit.button("Review my answers"):
        st.session_state.exposure_step = 0
        st.session_state.pop("malaria_assessment", None)
        st.rerun()
    if dismiss.button("Start over"):
        st.session_state.pop("malaria_assessment", None)
        st.session_state.pop("exposure_answers", None)
        st.session_state.exposure_step = 0
        st.rerun()

st.caption("This questionnaire provides educational guidance. It does not diagnose malaria or estimate an individual infection probability. Answers stay in this Streamlit session.")
