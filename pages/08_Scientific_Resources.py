"""Reference material for microscopy and malaria research."""

import streamlit as st

from src.microscopy import REFERENCES
from src.references import FORNACE, GRIGG, KKM, NLM, PHIL, RAJARAMAN, WHO
from src.ui import ASSETS, heading, source_line

heading("Scientific Resources", "Reference material for biomedical education and research.")
with st.expander("Parasite lifecycle", expanded=True):
    st.write("Infected Anopheles mosquitoes can transmit malaria parasites to humans. Parasites first develop in the liver, then infect red blood cells. Sexual blood-stage forms can be taken up during mosquito feeding and continue the lifecycle in the mosquito.")
    source_line(WHO)
with st.expander("Thick and thin films"):
    st.write("Thick films concentrate the blood sample for microscopy. Thin films preserve red-cell morphology and support species assessment and percentage parasitaemia. Trained readers interpret both using standard procedures.")
    st.markdown(f"[WHO microscopy counting procedure]({REFERENCES['WHO parasite counting SOP']})")
with st.expander("Species and morphology reference"):
    st.write("Common human malaria categories include P. falciparum, P. vivax, P. malariae, P. ovale and P. knowlesi. Early rings, trophozoites, schizonts and gametocytes are developmental forms. Appearance can overlap by species and stage. Expert microscopy and, where appropriate, molecular confirmation resolve uncertain findings.")
    st.image(str(ASSETS / "cdc-phil-4885.jpg"),
             caption="Educational reference image only · P. falciparum in a thin blood smear · CDC / Dr Greene, PHIL 4885")
    source_line(WHO, NLM, RAJARAMAN, PHIL)
with st.expander("Knowlesi malaria in Malaysia"):
    st.write("P. knowlesi is a zoonotic malaria parasite associated with macaque hosts and mosquito transmission. Studies in Sabah identified associations with forest and outdoor exposures; these are population-level findings.")
    source_line(KKM, GRIGG, FORNACE)
