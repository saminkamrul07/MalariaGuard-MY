"""Download session reports and calculate metrics from expert-supplied counts."""

import json

import streamlit as st

from src.microscopy import REFERENCES
from src.quantification import thick_density, thin_parasitaemia
from src.reporting import TITLE, results_csv
from src.ui import heading

heading("Research Reports", "Export an analysed specimen or work through independent microscopy counts.")
st.caption("AI-generated research outputs are not certified laboratory reports.")

report = st.session_state.get("cell_analysis")
if report:
    st.subheader(TITLE)
    st.caption(f"Anonymous specimen {report['reports'][0]['specimen_id']} · {len(report['reports'])} image reports")
    st.download_button("Download print-ready PDF", report["pdf"], "malariaguard-research.pdf", "application/pdf")
    st.download_button("Download structured JSON", json.dumps(report["reports"], indent=2),
                       "malariaguard-research.json", "application/json")
    st.download_button("Download findings CSV", results_csv(report["reports"]),
                       "malariaguard-findings.csv", "text/csv")
    if st.button("Delete this specimen report"):
        st.session_state.pop("cell_analysis", None)
        st.session_state.upload_generation = st.session_state.get("upload_generation", 0) + 1
        st.rerun()
else:
    st.info("Run an image analysis in this session to make its exports available here.")
    st.page_link("pages/01_AI_Detection.py", label="Open AI Detection")

st.subheader("Educational microscopy calculations")
st.write("Use independently examined counts from a qualified microscopy workflow. These calculations do not use AI scores, establish a diagnosis, or indicate clinical severity.")
film = st.radio("Blood film", ("Thick film", "Thin film"), horizontal=True)
fields = st.number_input("Microscope fields examined", min_value=0, step=1)
complete = st.checkbox("A qualified reader confirmed that the sampling and counting protocol was completed.")
if film == "Thick film":
    parasites = st.number_input("Asexual parasites counted", min_value=0, step=1)
    wbc = st.number_input("White blood cells counted", min_value=0, step=1)
    assumed = st.checkbox("Use the WHO protocol assumption of 8,000 white blood cells per µL.")
    concentration = 8000 if assumed else st.number_input("Laboratory WBC concentration (cells per µL)", min_value=0.0)
else:
    infected = st.number_input("Infected red blood cells (each counted once)", min_value=0, step=1)
    total = st.number_input("Total red blood cells examined", min_value=0, step=1)

if st.button("Calculate from supplied counts", type="primary"):
    try:
        if film == "Thick film":
            value = thick_density(parasites, wbc, concentration, protocol_complete=complete and fields > 0)
            st.metric("Parasite density from supplied counts", f"{value:,.1f} parasites/µL")
            st.caption(f"{fields} sampled fields · {'Assumed' if assumed else 'Supplied laboratory'} WBC concentration of {concentration:,.0f} cells/µL.")
        else:
            value = thin_parasitaemia(infected, total, protocol_complete=complete and fields > 0)
            st.metric("Parasitaemia from supplied counts", f"{value:.3f}%")
            st.caption(f"{infected:,} infected red blood cells out of {total:,} examined across {fields} fields.")
    except ValueError as exc:
        st.warning(str(exc))
st.markdown(f"[WHO malaria microscopy parasite counting SOP]({REFERENCES['WHO parasite counting SOP']})")
