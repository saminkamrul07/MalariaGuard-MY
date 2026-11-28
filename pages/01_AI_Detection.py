"""Upload microscopy images, screen quality and run the validated cell-task baseline."""

from base64 import b64encode
from hashlib import sha256
from io import BytesIO
from uuid import uuid4

import plotly.graph_objects as go
import streamlit as st

from src.classifier import CELL_LIMITATION, MANIFEST_FILENAME, MODEL_FILENAME, UNTRAINED, ModelError, file_digest, load_model, model_metadata
from src.microscopy import (
    SINGLE_CELL, THIN_FIELD, TYPES, analyze_image, explain_image_result, occlusion_effects, reference_band_description, technical_quality,
)
from src.preprocessing import ImageValidationError, decode_image, model_pixels
from src.references import NLM, RAJARAMAN
from src.reporting import TITLE, report_pdf
from src.thin_smear import BUNDLE_FILENAME, DATASET_URL, add_field_findings, load_field_model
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


def check_uploads(uploads, fingerprint, thin_field):
    check_key = (fingerprint, thin_field)
    prior = st.session_state.get("cell_upload_checks")
    if prior and prior[0] == check_key:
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
                qualities[number] = technical_quality(image, thin_field=thin_field)
        status.update(label=f"File checks complete · {len(qualities)} of {len(uploads)} readable",
                      state="complete" if qualities else "error")
    st.session_state["cell_upload_checks"] = (check_key, qualities, failures)
    return qualities, failures


def show_evidence(report):
    st.markdown("#### Patient infection risk")
    st.write(f"**{report['patient_infection_risk_status']}**")
    st.write(report["patient_infection_risk_explanation"])
    st.page_link("pages/02_Exposure_Assessment.py", label="Review symptoms and exposure factors",
                 icon=":material/assignment:")
    with st.expander("Data behind this result", expanded=True):
        evidence = report["reference_evidence"]
        if field := report.get("field_analysis"):
            held_out = field["held_out"]
            st.write(f"The separate field model was evaluated on {held_out['fields']} microscope fields "
                     f"from {held_out['patients']} held-out patients. It matched "
                     f"{held_out['matched_positive_cells']:,} of {held_out['annotated_positive_cells']:,} "
                     f"annotated parasitized cells and flagged {held_out['unmatched_flagged_regions']:,} other regions.")
            other = held_out["fields"] - held_out["positive_fields"]
            st.caption(f"It also flagged regions in {held_out['other_fields_with_a_flag']} of {other} fields "
                       "with no annotated parasitized cells. Flags require expert review.")
            st.markdown(f"[Courtesy of the U.S. National Library of Medicine · thin-smear field dataset]({DATASET_URL})")
        elif evidence:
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
        st.caption("Malaysian surveillance records describe regional trends. They are not inputs to the image models.")
        if not report.get("field_analysis"):
            source_line(NLM, RAJARAMAN)
        if not report.get("field_analysis"):
            st.page_link("pages/05_Research_Methodology.py", label="See the cell benchmark and its limitations")


heading("AI Detection", "Analyse a complete thin-smear microscope field or a cropped red blood cell.")
st.warning(CELL_LIMITATION)

try:
    signature = tuple((path.stat().st_size, path.stat().st_mtime_ns)
                      for path in (MODELS / MODEL_FILENAME, MODELS / MANIFEST_FILENAME))
except OSError:
    signature = None
    st.warning(UNTRAINED if evaluation_record() is None else "The trained model is not installed in this app.")

field_path = MODELS / BUNDLE_FILENAME
try:
    field_signature = field_path.stat().st_mtime_ns
except OSError:
    field_signature = None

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
                                     help="Select Thin-film field to analyse a complete microscope view. Thick-film fields receive a quality review.")
        confirmed = specimen_type != SINGLE_CELL or st.checkbox(
            "These images each contain one segmented red blood cell from a thin blood film."
        )
        if specimen_type == THIN_FIELD:
            st.caption("Upload a sharp, Giemsa-stained thin-smear microscope view. You can upload up to six views of the same specimen without cropping individual cells.")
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
            qualities, failures = check_uploads(uploads, fingerprint, specimen_type == THIN_FIELD)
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

    model_signature = field_signature if specimen_type == THIN_FIELD else signature
    key = (fingerprint, model_signature, specimen_type, stain, magnification) if qualities and confirmed else None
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
                field_model, field_version = None, None
                if specimen_type == THIN_FIELD and any(
                    quality.status != "Insufficient image quality" for quality in qualities.values()
                ):
                    status.update(label="Loading the model for full thin-smear fields")
                    try:
                        field_model = load_field_model(field_path)
                        field_version = file_digest(field_path)[:12]
                    except (ModelError, OSError):
                        field_model = None
                        st.warning("The thin-smear field model could not be loaded.")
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
                    if specimen_type == THIN_FIELD and field_model is not None:
                        status.update(label=f"Searching the thin-smear field · Image {number} of {len(uploads)}")
                    elif candidate and bundle is not None:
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
                        if specimen_type == THIN_FIELD:
                            add_field_findings(report, image, field_model, field_version)
                    except ModelError as exc:
                        st.error(f"Image {number} · {exc}")
                        continue
                    image.thumbnail((1000, 1000))
                    report["preview_dimensions_px"] = list(image.size)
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
                if specimen_type == THIN_FIELD:
                    detail = "Select Analyse Image to screen the full thin-smear field and see flagged regions for review."
                elif specimen_type == SINGLE_CELL and confirmed:
                    detail = "Select Analyse Image to run the cell model on any crops that pass the technical checks."
                elif specimen_type == SINGLE_CELL:
                    detail = "Confirm that each image shows one cropped red blood cell, then select Analyse Image."
                else:
                    detail = ("Choose Thin-film field for a full microscope view, or choose a single-cell crop. "
                              "Choose Unknown or other for a quality-only review.")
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
            field = report.get("field_analysis")
            label = "AI analysis complete" if field or report["model_score"] is not None else "Image review complete"
            outcome(label, *explain_image_result(report))
            st.write(f"**Technical quality** · {report['image_quality']['status']}")
            st.write(report["clinical_referral"])
            score = report["model_score"]
            if score is not None:
                a, b = st.columns(2)
                a.metric("Uncalibrated cell score", f"{score:.3f}")
                b.metric("Model threshold", f"{report['decision_threshold']:.2f}")
            if field:
                a, b = st.columns(2)
                a.metric("Candidate regions screened", f"{field['assessed']:,}")
                b.metric("Regions flagged for review", f"{len(field['flagged']):,}")
            show_evidence(report)
            st.caption("Species, stages and parasite burden are unavailable from these models.")

if cached:
    reports = cached["reports"]
    report = reports[selected]
    uploaded_image = uploads[report["image_number"] - 1]
    st.subheader("Microscopy workstation")
    preview = cached["previews"][selected]
    figure = go.Figure(go.Image(source="data:image/png;base64," + b64encode(preview).decode("ascii")))
    field = report.get("field_analysis")
    if field and field["flagged"]:
        preview_width, preview_height = report["preview_dimensions_px"]
        width, height = report["dimensions_px"]
        figure.add_scatter(
            x=[region["x"] * preview_width / width for region in field["flagged"]],
            y=[region["y"] * preview_height / height for region in field["flagged"]],
            mode="markers", name="Flagged region", marker=dict(symbol="circle-open", color="#00e5ba", size=15,
                                                               line=dict(width=2)),
            customdata=[region["score"] for region in field["flagged"]],
            hovertemplate="Flagged region · uncalibrated score %{customdata:.3f}<extra></extra>",
        )
    figure.update_layout(height=450, dragmode="pan", margin=dict(l=0, r=0, b=0, t=0), showlegend=False)
    figure.update_xaxes(visible=False)
    figure.update_yaxes(visible=False)
    st.plotly_chart(figure, config={"displaylogo": False, "scrollZoom": True, "doubleClick": "reset"})
    st.caption("Drag to pan. Scroll to zoom. Double-click to reset.")
    if field and field["flagged"]:
        st.caption("Teal rings mark candidate regions for review. Hover over a ring to see its model score.")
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
    st.write("The cell and thin-smear field models use separate benchmarks. A microscope field covers part of a slide, "
             "and the app cannot establish whole-slide coverage. Use only de-identified research material. "
             "Images remain in the active Streamlit session and are not used for training.")
    source_line(NLM, RAJARAMAN)
