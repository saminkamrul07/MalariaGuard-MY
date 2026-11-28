"""Upload microscopy images, screen quality and run the validated cell-task baseline."""

from base64 import b64encode
from hashlib import sha256
from io import BytesIO
from uuid import uuid4

import plotly.graph_objects as go
import streamlit as st

from src.classifier import CELL_LIMITATION, MANIFEST_FILENAME, MODEL_FILENAME, UNTRAINED, ModelError, load_model, model_metadata
from src.microscopy import (
    SINGLE_CELL, TYPES, analyze_image, explain_image_result, occlusion_effects, reference_band_description, technical_quality,
)
from src.preprocessing import ImageValidationError, decode_image, model_pixels
from src.references import NLM, RAJARAMAN
from src.reporting import TITLE, report_pdf
from src.ui import MODELS, evaluation_record, heading, source_line

MAX_IMAGES = 6


@st.cache_resource
def cached_model(_paths, signature):
    return load_model(_paths), model_metadata(_paths)


def preview_png(image):
    buffer = BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def clear_uploads():
    st.session_state.pop("cell_analysis", None)
    st.session_state.pop("cell_upload_checks", None)
    st.session_state["upload_generation"] = st.session_state.get("upload_generation", 0) + 1


def outcome(label, title, description):
    with st.container(key="mg-image-outcome"):
        st.caption(label)
        st.header(title)
        st.write(description)


def check_uploads(uploads, fingerprint):
    prior = st.session_state.get("cell_upload_checks")
    if prior and prior[0] == fingerprint:
        return prior[1:]

    qualities, failures = {}, {}
    with st.status("Checking uploaded images", expanded=False) as status:
        for number, upload in enumerate(uploads, 1):
            status.update(label=f"Checking image {number} of {len(uploads)}")
            try:
                image = decode_image(upload.getvalue())
            except ImageValidationError as exc:
                failures[number] = str(exc)
            else:
                qualities[number] = technical_quality(image)
        status.update(label=f"File checks complete · {len(qualities)} of {len(uploads)} readable",
                      state="complete" if qualities else "error")
    st.session_state["cell_upload_checks"] = (fingerprint, qualities, failures)
    return qualities, failures


def show_evidence(report):
    st.markdown("#### Patient infection risk")
    st.write(f"**{report['patient_infection_risk_status']}**")
    st.write(report["patient_infection_risk_explanation"])
    st.page_link("pages/02_Exposure_Assessment.py", label="Review symptoms and exposure factors",
                 icon=":material/assignment:")
    with st.expander("Data behind this result", expanded=True):
        evidence = report["reference_evidence"]
        if evidence:
            st.write(f"The model learned from {evidence['training_images']:,} labelled cell crops from "
                     f"{evidence['training_patients']} people in the NIH/NLM dataset from Bangladesh. "
                     f"Its benchmark used {evidence['held_out_images']:,} separate cells from "
                     f"{evidence['held_out_patients']} people.")
            if band := evidence.get("score_band"):
                st.write(reference_band_description(band))
                st.caption("This compares model scores across reference cells. It does not measure image similarity "
                           "or an individual’s chance of infection.")
        elif report["model_score"] is not None:
            st.info("The reference benchmark is unavailable for this installed model.")
        else:
            st.write("This image did not receive a cell score, so there is no comparison with the reference cells.")
        st.caption("Malaysian surveillance records describe regional trends. They are not inputs to the cell model.")
        source_line(NLM, RAJARAMAN)
        st.page_link("pages/05_Research_Methodology.py", label="See the benchmark and its limitations")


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
        qualities, failures = {}, {}
        fingerprint = None
        if len(uploads) > MAX_IMAGES:
            st.error(f"Choose no more than {MAX_IMAGES} images at a time.")
        elif uploads:
            fingerprint = tuple(sha256(upload.getbuffer()).hexdigest() for upload in uploads)
            qualities, failures = check_uploads(uploads, fingerprint)
            st.caption(f"Upload status · {len(qualities)} of {len(uploads)} files readable")
            for number in range(1, len(uploads) + 1):
                if number in failures:
                    st.error(f"Image {number} · File rejected. {failures[number]}")
                elif len(uploads) > 1:
                    st.caption(f"Image {number} · {qualities[number].status}")
        else:
            st.session_state.pop("cell_upload_checks", None)

        classify = st.button("Analyse Image", type="primary", icon=":material/biotech:",
                             disabled=not (qualities and confirmed))
        if uploads:
            st.button("Clear specimen and reports", on_click=clear_uploads)

    key = (fingerprint, signature, specimen_type, stain, magnification) if qualities and confirmed else None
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
            with st.status("Preparing the analysis", expanded=True) as status:
                bundle, manifest = None, {}
                evaluation = evaluation_record()
                attempted_load = False
                for number, quality in qualities.items():
                    image = decode_image(uploads[number - 1].getvalue())
                    candidate = specimen_type == SINGLE_CELL and quality.status == "Passed basic technical checks"
                    if candidate and signature is not None and not attempted_load:
                        status.update(label="Loading the local cell model")
                        attempted_load = True
                        try:
                            bundle, manifest = cached_model(MODELS, signature)
                        except ModelError as exc:
                            st.error(str(exc))
                    if candidate and bundle is not None:
                        status.update(label=f"Running the AI cell model · Image {number} of {len(uploads)}")
                    else:
                        status.update(label=f"Preparing image quality findings · Image {number} of {len(uploads)}")
                    try:
                        report = analyze_image(
                            image, quality, specimen_type, specimen_id, number, bundle,
                            {"stain": stain, "magnification": magnification,
                             "model_version": manifest.get("model_sha256", "")[:12] or None,
                             "model_manifest": manifest, "evaluation": evaluation},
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

        if cached is None:
            if classify:
                outcome("Analysis status", "Analysis unavailable", "The app could not finish an image report. See the error shown above.")
            elif len(uploads) > MAX_IMAGES:
                outcome("Upload status", "Too many images", f"Remove images until the batch has {MAX_IMAGES} files or fewer.")
            elif failures and not qualities:
                outcome("Upload status", "Unreadable image", "The app could not open the uploaded file. Choose a readable image in a supported format.")
            elif qualities:
                if specimen_type == SINGLE_CELL and confirmed:
                    detail = "Select Analyse Image to run the cell model on any crops that pass the technical checks."
                elif specimen_type == SINGLE_CELL:
                    detail = "Confirm that each image shows one cropped red blood cell, then select Analyse Image."
                else:
                    detail = ("Choose the image type, then select Analyse Image. The AI model runs only on confirmed "
                              "single-cell crops. Choose Unknown or other for a quality-only review.")
                outcome("Upload status", "Images received" if len(uploads) > 1 else "Image received", detail)
                if len(qualities) == 1:
                    st.caption(next(iter(qualities.values())).status)
            else:
                outcome("Upload status", "Waiting for an image", "Upload an image to see its file and quality checks here.")
        else:
            reports = cached["reports"]
            st.caption(f"Anonymous specimen {reports[0]['specimen_id']} · Reports for {len(reports)} of {cached['submitted']} submitted images")
            selected = st.selectbox("Inspect image", range(len(reports)),
                                    format_func=lambda index: f"Image {reports[index]['image_number']}")
            report = reports[selected]
            label = "AI analysis complete" if report["model_score"] is not None else "Image review complete"
            outcome(label, *explain_image_result(report))
            st.write(f"**Technical quality** · {report['image_quality']['status']}")
            st.write(report["clinical_referral"])
            score = report["model_score"]
            if score is not None:
                a, b = st.columns(2)
                a.metric("Uncalibrated cell score", f"{score:.3f}")
                b.metric("Model threshold", f"{report['decision_threshold']:.2f}")
            show_evidence(report)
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
