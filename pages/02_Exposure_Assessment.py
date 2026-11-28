"""Bilingual, qualitative ten-question exposure questionnaire."""

import streamlit as st

from src.exposure_assessment import Answers, EMERGENCY, LAB_POSITIVE, assess
from src.locations import STATES
from src.prevention import recommend
from src.references import KKM, WHO
from src.ui import heading, render_recommendations, source_line

BM = st.radio("Language / Bahasa", ("English", "Bahasa Melayu"), horizontal=True) == "Bahasa Melayu"


def tr(en, ms):
    return ms if BM else en


STEPS = (
    ("Current symptoms", "Gejala semasa"),
    ("Symptom timing", "Masa gejala bermula"),
    ("Serious warning signs", "Tanda amaran serius"),
    ("Residence and travel", "Tempat tinggal dan perjalanan"),
    ("Forest and plantation exposure", "Pendedahan di hutan dan ladang"),
    ("Outdoor work and recreation", "Kerja dan rekreasi luar"),
    ("Macaque environments", "Kawasan kera liar"),
    ("Mosquito exposure and prevention", "Pendedahan dan pencegahan gigitan nyamuk"),
    ("Previous malaria or testing", "Sejarah malaria atau ujian"),
    ("Individual health context", "Keadaan kesihatan individu"),
)
NONE = ("None", "Tiada")
UNSURE = ("Unsure", "Tidak pasti")
SYMPTOMS = (
    ("Fever", "Demam"), ("Chills", "Menggigil"), ("Excessive sweating", "Berpeluh berlebihan"),
    ("Headache", "Sakit kepala"), ("Muscle or joint pain", "Sakit otot atau sendi"),
    ("Fatigue or weakness", "Lesu atau lemah"), ("Nausea or vomiting", "Loya atau muntah"),
    ("Abdominal discomfort", "Ketidakselesaan perut"), ("Other symptoms", "Gejala lain"), NONE, UNSURE,
)
SIGNS = (
    ("Difficulty breathing", "Sukar bernafas"), ("Confusion or altered consciousness", "Keliru atau kesedaran berubah"),
    ("Seizures", "Sawan"), ("Unable to stand due to extreme weakness", "Terlalu lemah untuk berdiri"),
    ("Persistent vomiting or unable to drink", "Muntah berterusan atau tidak boleh minum"),
    ("Yellow skin or eyes", "Kulit atau mata kekuningan"), ("Dark or bloody urine", "Air kencing gelap atau berdarah"),
    ("Unusual bleeding", "Pendarahan luar biasa"), NONE, UNSURE,
)
ACTIVITIES = (
    ("Agriculture", "Pertanian"), ("Plantation", "Kerja ladang"), ("Forestry", "Perhutanan"),
    ("Logging", "Pembalakan"), ("Rural construction", "Pembinaan di kawasan luar bandar"),
    ("Hiking", "Mendaki"), ("Camping", "Berkhemah"), ("Outdoors at dusk or night", "Di luar pada senja atau malam"),
    ("Sleeping outdoors", "Tidur di luar"), NONE, UNSURE,
)
FREQUENCIES = (("Never", "Tidak pernah"), ("Occasionally", "Kadang-kadang"), ("Weekly", "Setiap minggu"),
               ("Frequently", "Kerap"), ("Daily", "Setiap hari"), UNSURE)
LAB_POSITIVE_MS = (
    "Jika makmal melaporkan keputusan malaria positif, hubungi doktor atau makmal hari ini "
    "untuk mendapatkan rawatan dan ikut arahan mereka."
)
EMERGENCY_MS = ("Gejala yang dilaporkan mungkin menandakan keadaan serius. Dapatkan rawatan kecemasan dengan segera. "
                "Jangan tunggu analisis AI atau keputusan soal selidik.")

heading("Exposure Assessment", tr("Research-based exposure assessment — not a validated diagnostic probability.",
                                  "Penilaian pendedahan berasaskan penyelidikan — bukan kebarangkalian diagnostik yang disahkan."))
st.caption(tr("This experimental tool cannot confirm or exclude malaria. Seek evaluation from a qualified healthcare professional.",
              "Alat eksperimen ini tidak boleh mengesahkan atau menolak malaria. Dapatkan penilaian daripada profesional kesihatan yang berkelayakan."))

def clear_answers():
    st.session_state.pop("malaria_assessment", None)
    st.session_state.pop("exposure_answers", None)
    st.session_state.exposure_step = 0


step = st.session_state.get("exposure_step", 0)
draft = st.session_state.setdefault("exposure_answers", {})


def remember(name, options=None, many=False):
    """Save independently of Streamlit's off-page widget cleanup."""
    key = f"screening_{name}"
    st.session_state[key] = draft.get(name, [] if many else "" if len(options) == 1 else None)
    def save():
        draft[name] = st.session_state[key]

    label = tr(*options[0])
    if len(options) == 1:
        value = st.text_input(label, key=key, max_chars=80, on_change=save)
    else:
        choices = dict(options[1:])
        display = lambda code: choices[code] if BM else code
        if many:
            value = st.multiselect(label, choices, format_func=display, key=key, on_change=save)
        else:
            value = st.selectbox(label, choices, index=None, format_func=display, key=key, on_change=save)
    draft[name] = value
    return value


def serious_signs():
    return tuple(sign for sign in draft.get("signs", ()) if sign not in {NONE[0], UNSURE[0]})


def complete_assessment():
    symptoms = set(draft.get("symptoms", ()))
    activities = set(draft.get("activities", ()))
    prevention = set(draft.get("prevention", ()))
    work = activities & {"Agriculture", "Plantation", "Forestry"}
    if activities & {"Logging", "Rural construction"}:
        work.add("Other outdoor work")
    return assess(Answers(
        residence=draft.get("residence"), visited_states=tuple(draft.get("travel", ())),
        international_travel=draft.get("overseas") == "Yes",
        forest_or_rural=draft.get("forest") in {"Occasionally", "Weekly", "Frequently", "Daily"},
        work=tuple(sorted(work)), hiking_or_camping=bool(activities & {"Hiking", "Camping"}),
        dusk_or_night="Outdoors at dusk or night" in activities, sleeping_outside="Sleeping outdoors" in activities,
        repellent="Sometimes" if "Repellent" in prevention else "Not applicable",
        protective_clothing="Sometimes" if prevention & {"Long sleeves", "Long trousers"} else "Not applicable",
        bed_net="Sometimes" if "Treated bed net" in prevention else "Not applicable",
        fever="Fever" in symptoms, chills="Chills" in symptoms, headache="Headache" in symptoms,
        other_symptoms=bool(symptoms - {"Fever", "Chills", "Headache", NONE[0], UNSURE[0]}),
        warning_signs=serious_signs(), reported_positive_lab=draft.get("lab_result") == "Reported positive",
        vulnerability=tuple(item for item in draft.get("vulnerability", ()) if item not in {"None", "Prefer not to answer"}),
    ))


result = st.session_state.get("malaria_assessment")
if result is None:
    title = tr(*STEPS[step])
    st.progress((step + 1) / 10, text=f"{step + 1} / 10 · {title}")
    with st.container(border=True, key="panel-exposure-screen"):
        st.subheader(title)
        if step == 0:
            remember("symptoms", (("Which symptoms have you experienced recently?", "Apakah gejala yang anda alami baru-baru ini?"), *SYMPTOMS), True)
        elif step == 1:
            remember("onset", (("When did symptoms begin?", "Bilakah gejala bermula?"), ("Past 24 hours", "Dalam 24 jam"),
                               ("1–3 days ago", "1–3 hari lalu"), ("4–7 days ago", "4–7 hari lalu"),
                               ("8–14 days ago", "8–14 hari lalu"), ("More than 14 days", "Lebih 14 hari"), NONE, UNSURE))
            remember("temperature", (("Measured temperature in °C, if available", "Suhu yang diukur dalam °C, jika ada"),))
        elif step == 2:
            remember("signs", (("Select any current warning signs", "Pilih tanda amaran yang sedang dialami"), *SIGNS), True)
        elif step == 3:
            states = tuple((state, state) for state in STATES)
            remember("residence", (("State or federal territory of residence", "Negeri atau wilayah persekutuan tempat tinggal"), *states))
            remember("travel", (("Malaysian states visited", "Negeri di Malaysia yang dikunjungi"), *states), True)
            remember("overseas", (("Any relevant overseas travel?", "Ada perjalanan luar negara yang berkaitan?"), ("Yes", "Ya"), ("No", "Tidak"), UNSURE))
            remember("itinerary", (("Optional district, setting and travel dates (no addresses)", "Daerah, jenis kawasan dan tarikh perjalanan (pilihan, tanpa alamat)"),))
        elif step == 4:
            frequency = remember("forest", (("How often did you visit or work in forest or plantation areas?", "Berapa kerap anda mengunjungi atau bekerja di kawasan hutan atau ladang?"), *FREQUENCIES))
            if frequency and frequency not in {"Never", "Unsure"}:
                remember("forest_date", (("Most recent exposure date, if known", "Tarikh pendedahan terkini, jika diketahui"),))
        elif step == 5:
            remember("activities", (("Which activities apply?", "Aktiviti manakah yang berkenaan?"), *ACTIVITIES), True)
            remember("activity_timing", (("Optional timing or frequency", "Masa atau kekerapan (pilihan)"),))
        elif step == 6:
            remember("macaques", (("How often were you in areas with wild macaques?", "Berapa kerap anda berada di kawasan yang mempunyai kera liar?"), *FREQUENCIES))
            st.caption(tr("Knowlesi malaria is transmitted by infected mosquitoes. Ordinary proximity to macaques does not directly transmit malaria.",
                          "Malaria knowlesi disebarkan oleh nyamuk yang dijangkiti. Berdekatan dengan kera tidak menyebarkan malaria secara langsung."))
        elif step == 7:
            remember("prevention", (("Which measures did you use?", "Apakah langkah pencegahan yang digunakan?"),
                                    ("Repellent", "Penghalau nyamuk"), ("Long sleeves", "Baju berlengan panjang"),
                                    ("Long trousers", "Seluar panjang"), ("Treated bed net", "Kelambu berinsektisid"),
                                    ("Window screens", "Jaring tingkap"), ("Indoor mosquito control", "Kawalan nyamuk dalam rumah"), NONE, UNSURE), True)
            remember("mosquito_bites", (("How often were you bitten by mosquitoes?", "Berapa kerap anda digigit nyamuk?"), *FREQUENCIES))
            remember("housing", (("Was sleeping accommodation open or unscreened?", "Adakah tempat tidur terbuka atau tanpa jaring?"), ("Yes", "Ya"), ("No", "Tidak"), UNSURE))
        elif step == 8:
            remember("history", (("Select any relevant history", "Pilih sejarah kesihatan yang berkaitan"),
                                 ("Previous malaria", "Pernah menghidap malaria"), ("Blood film test", "Ujian filem darah"),
                                 ("Rapid diagnostic test", "Ujian diagnostik pantas"), ("Prescribed antimalarial", "Ubat antimalaria dipreskripsi"),
                                 ("Blood transfusion", "Transfusi darah"), NONE, UNSURE), True)
            remember("lab_result", (("Optional result reported by a qualified laboratory",
                                     "Keputusan yang dilaporkan oleh makmal bertauliah (pilihan)"),
                                    ("Reported positive", "Dilaporkan positif"), ("Reported negative", "Dilaporkan negatif"),
                                    ("Pending", "Belum diterima"), UNSURE))
            remember("lab_date", (("Optional test date (no identifiers)", "Tarikh ujian (pilihan, tanpa pengenalan diri)"),))
        else:
            remember("vulnerability", (("Optional health circumstances", "Keadaan kesihatan (pilihan)"),
                                       ("Young child", "Kanak-kanak kecil"), ("Older adult", "Warga emas"),
                                       ("Pregnancy", "Kehamilan"), ("Immunocompromised", "Imuniti lemah"),
                                       ("Chronic condition", "Penyakit kronik"), NONE,
                                       ("Prefer not to answer", "Tidak mahu menjawab")), True)
            remember("age", (("Optional age range", "Julat umur (pilihan)"), ("Under 5", "Bawah 5 tahun"),
                             ("5–17", "5–17 tahun"), ("18–64", "18–64 tahun"), ("65+", "65 tahun ke atas"),
                             ("Prefer not to answer", "Tidak mahu menjawab")))
        if serious_signs():
            st.error(tr(EMERGENCY, EMERGENCY_MS))
            st.markdown(tr("[Call 999 in Malaysia](tel:999)", "[Hubungi 999 di Malaysia](tel:999)"))
        elif draft.get("lab_result") == "Reported positive":
            st.warning(tr(LAB_POSITIVE, LAB_POSITIVE_MS))
        back, forward = st.columns(2)
        if back.button(tr("Previous", "Sebelumnya"), disabled=step == 0, key=f"exposure_back_{step}"):
            st.session_state.exposure_step = step - 1
            st.rerun()
        if forward.button(tr("Review my exposure", "Lihat penilaian") if step == 9 else tr("Next", "Seterusnya"), type="primary", key=f"exposure_next_{step}"):
            if step == 9:
                st.session_state.malaria_assessment = complete_assessment()
            else:
                st.session_state.exposure_step = step + 1
            st.rerun()
    if any(draft.values()):
        st.button(tr("Clear all responses", "Padam semua jawapan"), on_click=clear_answers)
else:
    st.subheader(tr("Your assessment", "Penilaian anda"))
    if result.answers.warning_signs:
        st.error(tr(EMERGENCY, EMERGENCY_MS))
        st.markdown(tr("[Call 999 in Malaysia](tel:999)", "[Hubungi 999 di Malaysia](tel:999)"))
    elif result.answers.reported_positive_lab:
        st.error(tr(LAB_POSITIVE, LAB_POSITIVE_MS))
    elif result.urgent:
        st.error(result.clinical_message if not BM else
                 "Dapatkan nasihat perubatan segera untuk demam. Jika terdapat kemungkinan pendedahan kepada malaria, dapatkan pemeriksaan hari ini.")
    else:
        st.info(result.clinical_message if not BM else
                "Hubungi profesional kesihatan jika gejala berterusan atau bertambah teruk. Dapatkan pemeriksaan segera jika demam berlaku selepas kemungkinan pendedahan kepada malaria.")
    source_line(KKM, WHO)
    st.write(tr("Reported symptoms", "Gejala dilaporkan"), ": " + ", ".join((dict(SYMPTOMS).get(value, value) if BM else value)
                                                                          for value in draft.get("symptoms", ())))
    prompts = ("symptoms", "onset", "signs", "residence", "forest", "activities", "macaques", "prevention", "history", "vulnerability")
    missing = sum(not draft.get(key) or draft.get(key) in ("Unsure", ["Unsure"], ["Prefer not to answer"]) for key in prompts)
    st.write(tr(f"Primary items with no answer or explicit uncertainty: {missing} of 10.",
                f"Soalan utama tanpa jawapan atau tidak pasti: {missing} daripada 10."))
    if result.answers.vulnerability:
        st.caption(tr("Tell a clinician about the health circumstances you reported.", "Maklumkan keadaan kesihatan yang dilaporkan kepada profesional kesihatan."))
    if result.answers.residence or result.answers.visited_states:
        st.write(tr("Location context", "Konteks lokasi"), " · ".join(filter(None, (result.answers.residence, *result.answers.visited_states))))
    if result.findings:
        st.subheader(tr("Identified exposure factors", "Faktor pendedahan yang dikenal pasti"))
        st.caption(tr("See the source-linked findings below.", "Penemuan dan rujukan penyelidikan di bawah dipaparkan dalam bahasa Inggeris."))
        for finding in result.findings:
            st.markdown(f"**{finding.title}** · {finding.detail}")
            source_line(finding.source)
    else:
        st.caption(tr("No covered exposure indicators were identified from the answers provided.", "Tiada petunjuk pendedahan yang dikenal pasti daripada jawapan yang diberikan."))
    with st.expander(tr("Symptoms can overlap", "Gejala boleh bertindih")):
        st.write(tr("Dengue, leptospirosis, enteric fever and other febrile illnesses can have overlapping symptoms. Clinical assessment and testing are needed to distinguish them.",
                    "Denggi, leptospirosis, demam enterik dan penyakit demam lain boleh mempunyai gejala yang serupa. Penilaian klinikal dan ujian diperlukan."))
    st.subheader(tr("Prevention actions", "Langkah pencegahan (bahasa Inggeris)"))
    render_recommendations(recommend(result))
    edit, dismiss = st.columns(2)
    if edit.button(tr("Review my answers", "Semak jawapan")):
        st.session_state.exposure_step = 0
        st.session_state.pop("malaria_assessment", None)
        st.rerun()
    dismiss.button(tr("Clear answers and start over", "Padam jawapan dan mula semula"), on_click=clear_answers)
