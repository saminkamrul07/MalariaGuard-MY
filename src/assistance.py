"""Official Malaysian assistance and directory links."""

EMERGENCY_URL = "https://www.malaysia.gov.my/en/topics/mers-999-emergency-line"
MOH_URL = "https://www.moh.gov.my/en/contact-us"
PKD_URL = "https://hq.moh.gov.my/fsq/xs/page.php?s=pejabat-kesihatan-daerah"
FACILITIES = "https://www.moh.gov.my/component/content/category/fasiliti-kesihatan-kkm"


def assistance_panel(st):
    with st.expander("Malaysian medical assistance · Bantuan perubatan Malaysia"):
        st.markdown(
            f"- Emergency services / Kecemasan · [999](tel:999) ([MERS 999]({EMERGENCY_URL}))\n"
            f"- MOH general enquiries / Pertanyaan umum KKM · [03-8000 8000](tel:+60380008000) "
            f"([MOH contact page]({MOH_URL})). For general enquiries; call 999 in an emergency.\n"
            f"- [Official District Health Office directory / Direktori Pejabat Kesihatan Daerah]({PKD_URL})\n"
            f"- [Government hospitals]({FACILITIES}/hospital) · [Klinik Kesihatan]({FACILITIES}/klinik-kesihatan)\n"
            "- Source information checked 28 November 2026. Confirm services with the facility."
        )
