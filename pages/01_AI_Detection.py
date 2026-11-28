"""Upload microscopy images, screen quality and run the validated cell-task baseline."""

from base64 import b64encode
from hashlib import sha256
from io import BytesIO
from uuid import uuid4

import plotly.graph_objects as go
import streamlit as st

from src.classifier import CELL_LIMITATION, MANIFEST_FILENAME, MODEL_FILENAME, UNTRAINED, ModelError, load_model, model_metadata
from src.microscopy import SINGLE_CELL, TYPES, analyze_image, occlusion_effects, technical_quality
from src.preprocessing import ImageValidationError, decode_image, model_pixels
from src.references import NLM, RAJARAMAN
from src.reporting import TITLE, report_pdf, results_csv
from src.ui import MODELS, evaluation_record, heading, source_line

MAX_IMAGES = 6


@st.cache_resource
def cached_model(_paths, signature):
    return load_model(_paths), model_metadata(_paths)["model_sha256"][:12]


def preview_png(image):
    buffer = BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def clear_uploads():
    st.session_state.pop("cell_analysis", None)
    st.session_state["upload_generation"] = st.session_state.get("upload_generation", 0) + 1


heading("AI Detection", "Screen microscopy images for technical quality and analyse supported single-cell crops.")
st.warning(CELL_LIMITATION)

try:
    signature = tuple((path.stat().st_size, path.stat().st_mtime_ns)
                      for path in (MODELS / MODEL_FILENAME, MODELS / MANIFEST_FILENAME))
except OSError:
    signature = None
    st.warning(UNTRAINED if evaluation_record() is None else "The trained model is not installed in this app.")

with st.container(key="mg-analysis"):
    input_column, output_column = st.columns(2)
    with input_column, st.container(border=True, key="panel-image-input"):
        st.subheader("Microscopy input")
        uploads = st.file_uploader(
            "Microscopy images from one specimen", type=["png", "jpg", "jpeg", "tiff", "tif", "webp"],
            accept_multiple_files=True, key=f"microscopy_{st.session_state.get('upload_generation', 0)}",
            help="Up to six single-frame files. Each file is limited to 8 MB and 16 megapixels.",
        )
        specimen_type = st.selectbox("Supplied image type", TYPES,
                                     help="Full fields and unknown inputs receive a quality report. Only confirmed single-cell crops are routed to the cell model.")
        confirmed = specimen_type != SINGLE_CELL or st.checkbox(
            "These images each contain one segmented red blood cell from a thin blood film."
        )
        with st.expander("Advanced analysis"):
            stain = st.selectbox("Staining method", ("Unknown", "Giemsa", "Wright–Giemsa", "Other"))
            magnification = st.selectbox("Supplied total microscope magnification", ("Unknown", "400×", "600×", "1000×", "Other"))
            st.caption("Specimen type is supplied by you. The model and its evaluated threshold are fixed. A separate calculator accepts expert counts.")
            st.page_link("pages/07_Research_Reports.py", label="Open research reports and counts")
        if len(uploads) > MAX_IMAGES:
            st.error(f"Choose no more than {MAX_IMAGES} images at a time.")

        classify = st.button("Analyse Image", type="primary", icon=":material/biotech:",
                             disabled=not (0 < len(uploads) <= MAX_IMAGES and confirmed)
                             or (specimen_type == SINGLE_CELL and signature is None))
        if uploads:
            st.button("Clear specimen and reports", on_click=clear_uploads)

    key = None
    if 0 < len(uploads) <= MAX_IMAGES and confirmed:
        key = (tuple(sha256(upload.getbuffer()).hexdigest() for upload in uploads),
               signature, specimen_type, stain, magnification)
    cached = st.session_state.get("cell_analysis")
    if cached and cached["key"] != key:
        if uploads:
            st.session_state.pop("cell_analysis")
        cached = None

    with output_column, st.container(border=True, key="panel-image-output"):
        st.subheader("Specimen findings")
        if classify:
            reports, previews = [], []
            specimen_id = uuid4().hex[:12]
            if key is None:
                st.stop()
            with st.status("Validating microscopy files and checking image quality", expanded=True) as status:
                bundle, version = None, None
                for number, upload in enumerate(uploads, 1):
                    try:
                        image = decode_image(upload.getvalue())
                    except ImageValidationError as exc:
                        st.error(f"Image {number} · {exc}")
                        continue
                    quality = technical_quality(image)
                    if specimen_type == SINGLE_CELL and quality.status == "Passed basic technical checks" and bundle is None:
                        status.update(label="Loading the local cell model")
                        try:
                            bundle, version = cached_model(MODELS, signature)
                        except ModelError as exc:
                            st.error(str(exc))
                    status.update(label=f"Applying specimen routing to image {number}")
                    try:
                        report = analyze_image(
                            image, quality, specimen_type, specimen_id, number, bundle,
                            {"stain": stain, "magnification": magnification, "model_version": version},
                        )
                    except ModelError as exc:
                        st.error(f"Image {number} · {exc}")
                        continue
                    image.thumbnail((1000, 1000))
                    reports.append(report)
                    previews.append(preview_png(image))
                if reports:
                    status.update(label="Preparing research exports")
                    cached = {
                        "key": key, "reports": reports, "previews": previews, "submitted": len(uploads),
                        "pdf": report_pdf(reports, [decode_image(data) for data in previews]),
                    }
                    st.session_state["cell_analysis"] = cached
                else:
                    st.session_state.pop("cell_analysis", None)
                    cached = None
                status.update(label=f"Prepared {len(reports)} of {len(uploads)} image reports",
                              state="complete" if reports else "error", expanded=len(reports) != len(uploads))

        if not cached:
            st.info("Upload microscopy images, supply the image type and run the analysis.")
        else:
            reports = cached["reports"]
            st.caption(f"Anonymous specimen {reports[0]['specimen_id']} · Reports for {len(reports)} of {cached['submitted']} submitted images")
            selected = st.selectbox("Inspect image", range(len(reports)),
                                    format_func=lambda index: f"Image {reports[index]['image_number']}")
            report = reports[selected]
            st.markdown(f"**Research result** · {report['result']}")
            st.write(f"**Technical quality** · {report['image_quality']['status']}")
            st.write(report["clinical_referral"])
            score = report["model_score"]
            if score is not None:
                a, b = st.columns(2)
                a.metric("Uncalibrated cell score", f"{score:.3f}")
                b.metric("Model threshold", f"{report['decision_threshold']:.2f}")
            st.caption("Species, stages, localisation and parasite burden are unavailable for this model.")

if cached:
    reports = cached["reports"]
    report = reports[selected]
    uploaded_image = uploads[report["image_number"] - 1]
    st.subheader("Microscopy workstation")
    preview = cached["previews"][selected]
    figure = go.Figure(go.Image(source="data:image/png;base64," + b64encode(preview).decode("ascii")))
    figure.update_layout(height=450, dragmode="pan", margin=dict(l=0, r=0, b=0, t=0))
    figure.update_xaxes(visible=False)
    figure.update_yaxes(visible=False)
    st.plotly_chart(figure, config={"displaylogo": False, "scrollZoom": True, "doubleClick": "reset"})
    st.caption("Drag to pan. Scroll to zoom. Double-click to reset. The preview has no detection overlay.")
    if report["model_score"] is not None:
        with st.expander("Experimental model explanation"):
            st.caption("This measures sensitivity to masked tiles in the 224 × 224 model input. It is a score-attribution experiment, not a parasite location or a segmentation mask.")
            if st.checkbox("Compare with the model input"):
                st.image(model_pixels(decode_image(uploaded_image.getvalue())),
                         caption="Classifier input at 224 × 224 pixels", width=224)
            if st.button("Calculate occlusion explanation"):
                try:
                    bundle, _ = cached_model(MODELS, signature)
                    image = decode_image(uploaded_image.getvalue())
                    changes = occlusion_effects(bundle[0], image, report["model_score"])
                except (ImageValidationError, ModelError, ValueError, RuntimeError) as exc:
                    st.error(f"The explanation was unavailable. {exc}")
                else:
                    influence = go.Figure(go.Heatmap(z=changes, colorscale="RdBu", zmid=0,
                                                     colorbar=dict(title="Score change")))
                    influence.update_yaxes(autorange="reversed", title="Tile row")
                    influence.update_xaxes(title="Tile column")
                    st.plotly_chart(influence, config={"displaylogo": False})
    with st.expander(TITLE, expanded=True):
        st.caption("AI-generated research output. The PDF embeds a preview for each reported image. The PNG preview removes image metadata; local original files remain on your device.")
        st.json(report, expanded=False)
        st.download_button("Download selected image preview", cached["previews"][selected],
                           file_name=f"microscopy-preview-{report['image_number']}.png", mime="image/png")
        if st.button("Prepare full-resolution PNG"):
            original = decode_image(uploaded_image.getvalue())
            st.download_button("Download full-resolution image without metadata", preview_png(original),
                               file_name=f"microscopy-image-{report['image_number']}.png", mime="image/png")
        st.page_link("pages/07_Research_Reports.py", label="Open specimen exports")

with st.expander("Model scope and upload privacy"):
    st.write("Model performance is based on a Bangladesh P. falciparum cell dataset. Images are processed in the active Streamlit server session. Use only de-identified research material. This app does not write uploads to disk or train on them.")
    source_line(NLM, RAJARAMAN)
