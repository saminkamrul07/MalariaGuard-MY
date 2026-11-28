"""Upload and classify a single, cropped blood-smear cell."""

from hashlib import sha256

import streamlit as st

from src.classifier import CELL_LIMITATION, MANIFEST_FILENAME, MODEL_FILENAME, UNTRAINED, ModelError, load_model, predict_cell
from src.preprocessing import ImageValidationError, decode_image
from src.references import NLM, RAJARAMAN
from src.ui import MODELS, evaluation_record, heading, source_line


@st.cache_resource
def cached_model(_paths, signature):
    return load_model(_paths)


heading("AI Detection", "Analyse one cropped red blood cell from a prepared thin blood smear with the research model.")
st.warning(CELL_LIMITATION)

try:
    signature = tuple((path.stat().st_size, path.stat().st_mtime_ns)
                      for path in (MODELS / MODEL_FILENAME, MODELS / MANIFEST_FILENAME))
except OSError:
    signature = None
    st.warning(UNTRAINED if evaluation_record() is None else "The trained model is not installed in this app.")
    st.caption("Install the local Keras model and matching manifest to enable inference.")

with st.container(key="mg-analysis"):
    input_column, output_column = st.columns(2)
    with input_column, st.container(border=True, key="panel-image-input"):
        st.subheader("Microscopy input")
        upload = st.file_uploader("Microscopy cell image", type=["png", "jpg", "jpeg"],
                                  help="A single cropped cell in PNG or JPEG format, up to 8 MB and 16 megapixels.")
        st.caption("PNG or JPEG · Up to 8 MB and 16 megapixels. Use one prepared, cropped cell.")
        image = None
        fingerprint = None
        if upload is not None:
            file_bytes = upload.getvalue()
            try:
                image = decode_image(file_bytes)
            except ImageValidationError as exc:
                st.error(str(exc))
            else:
                fingerprint = sha256(file_bytes).hexdigest()
                caption = f"Uploaded cell preview · {image.width} × {image.height} pixels"
                st.image(image, caption=caption, width=min(max(image.width, 140), 300))
                with st.expander("Inspect a larger preview"):
                    st.image(image, caption=caption, use_container_width=True)
        classify = st.button("Analyse Image", type="primary", icon=":material/biotech:",
                             disabled=image is None or signature is None)

    result_key = (fingerprint, signature)
    cached_result = st.session_state.get("cell_analysis")
    if cached_result and cached_result[0] != result_key:
        st.session_state.pop("cell_analysis")
        cached_result = None

    with output_column, st.container(border=True, key="panel-image-output"):
        st.subheader("Analysis results")
        if classify:
            try:
                with st.spinner("Analysing the uploaded cell…"):
                    model, threshold = cached_model(MODELS, signature)
                    label, score = predict_cell(model, image, threshold)
            except ModelError as exc:
                st.error(str(exc))
            else:
                cached_result = (result_key, label, score, threshold)
                st.session_state["cell_analysis"] = cached_result
        if cached_result:
            _, label, score, threshold = cached_result
            st.markdown(f"**Cell classification** · {label}")
            a, b = st.columns(2)
            a.metric("Model output score", f"{score:.3f}")
            b.metric("Classification threshold", f"{threshold:.2f}")
            st.progress(score, text="Parasitized-class model score")
            st.write("The score is the model’s output for the parasitized-cell class. Its clinical probability calibration has not been established.")
        elif not classify:
            st.info("Upload a cropped cell and select Analyse Image to see its classification and model score.")

with st.expander("Model scope and upload privacy", expanded=True):
    st.write("The model was developed using a Bangladesh *P. falciparum* dataset. Performance for *P. knowlesi*, other species or Malaysian clinical samples has not been established. Uploaded image bytes are held in the active Streamlit session and the application does not write them to disk.")
    source_line(NLM, RAJARAMAN)
    st.page_link("pages/05_Research_Methodology.py", label="Read the evaluation and limitations", icon=":material/science:")
