"""Generate research exports in memory from observed outputs and supplied metadata."""

import csv
from io import BytesIO, StringIO
from textwrap import wrap

from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure

from src.microscopy import DISCLAIMER, explain_image_result, reference_band_description

TITLE = "AI-Assisted Malaria Blood Film Analysis Report"


def results_csv(reports):
    fields = ("specimen_id", "image_number", "analyzed_utc", "supplied_specimen_type", "result",
              "model_score", "decision_threshold", "model_id", "model_version", "validation_status",
              "patient_infection_risk_status", "patient_infection_risk_explanation",
              "species", "developmental_stage", "parasite_count", "parasite_density", "parasitaemia")
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(reports)
    return stream.getvalue()


def report_pdf(reports, previews):
    output = BytesIO()
    with PdfPages(output) as pdf:
        for result, preview in zip(reports, previews, strict=True):
            score = result["model_score"]
            quality = result["image_quality"]
            headline, explanation = explain_image_result(result)
            evidence = result.get("reference_evidence")
            reference_lines = []
            if evidence:
                reference_lines.append(
                    f"NIH/NLM Bangladesh benchmark: {evidence['held_out_images']:,} held-out cells "
                    f"from {evidence['held_out_patients']} people."
                )
                if band := evidence.get("score_band"):
                    reference_lines.append(reference_band_description(band))
                    reference_lines.append("Counts describe reference cells, not an individual’s infection risk.")
            lines = [
                DISCLAIMER,
                "",
                f"Specimen {result['specimen_id']} | Image {result['image_number']} of {len(reports)}",
                f"Processed {result['analyzed_utc']}",
                f"Supplied type: {result['supplied_specimen_type']}",
                f"Dimensions: {' × '.join(map(str, result['dimensions_px']))} pixels",
                f"Stain: {result['stain'] or 'Not supplied'} | Magnification: {result['magnification'] or 'Not supplied'}",
                f"Technical image quality: {quality['status']}",
                f"Focus proxy {quality['focus_proxy']} | Contrast span {quality['contrast_span']} | Median brightness {quality['median_brightness']}",
                f"Research result: {headline}",
                explanation,
                f"Patient infection risk: {result['patient_infection_risk_status']}.",
                result["patient_infection_risk_explanation"],
                *reference_lines,
                f"Model: {result['model_id'] or 'Not run'} | Version: {result['model_version'] or 'Not available'}",
                f"Uncalibrated cell score: {f'{score:.3f}' if score is not None else 'Unavailable'}",
                f"Decision threshold: {result['decision_threshold'] if score is not None else 'Unavailable'}",
                "Species, stage, localisation, parasite counts, density and parasitaemia: unavailable.",
                result["validation_status"],
                result["clinical_referral"],
                *result["limitations"][1:],
                "Sources: WHO malaria microscopy SOP 09, NLM malaria dataset and Malaysia MOH knowlesi guideline.",
            ]
            figure = Figure(figsize=(8.27, 11.69), layout=None)
            figure.text(.07, .95, TITLE, fontsize=16, weight="bold", color="#075b56")
            rows = [line for item in lines for line in (wrap(item, 91) or [""])]
            figure.text(.07, .91, "\n".join(rows), fontsize=9.5, va="top", linespacing=1.45)
            preview_height = min(.39, .83 - len(rows) * 14 / (11.69 * 72))
            axes = figure.add_axes([.07, .055, .55, preview_height])
            axes.imshow(preview)
            axes.set_title("Submitted image preview · no localisation overlay", fontsize=9)
            axes.axis("off")
            pdf.savefig(figure)
    return output.getvalue()
