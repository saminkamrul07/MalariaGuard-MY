"""Show the methodology and measured model performance."""

import pandas as pd
import streamlit as st

from src.classifier import UNTRAINED
from src.ui import RESULTS, ROOT, evaluation_record, heading

heading("Research and Methodology", "A cell-image classification experiment and its Malaysian public health context.")
result = evaluation_record()

with st.container(border=True, key="panel-study-summary"):
    st.subheader("Hypothesis")
    st.write("A MobileNetV2-based classifier can distinguish parasitized from uninfected red blood cell crops "
             "from Giemsa-stained thin blood smears when evaluated on patients held out from model development.")

    st.subheader("Experimental basis")
    st.markdown("**Dataset.** The NIH/NLM archive contains 27,558 segmented cell images from Chittagong Medical "
                "College Hospital, Bangladesh. The dataset represents 150 patients with *P. falciparum* and "
                "50 uninfected controls. Patients were grouped before splitting the data into training, validation and test sets.")
    st.markdown("**Algorithm.** An ImageNet-initialized, frozen MobileNetV2 feature extractor fed a trained "
                "binary classification head. The decision threshold was fixed before test evaluation.")

    st.subheader("Findings")
    if result is None:
        st.info("The benchmark results are unavailable in this copy of the app.")
    else:
        st.markdown(
            f"On **{result['test_images']:,} held-out cells from {result['test_patients']} patients**, "
            f"the model achieved **{result['accuracy']:.1%} accuracy**, **{result['sensitivity']:.1%} sensitivity**, "
            f"and **{result['roc_auc']:.3f} ROC-AUC**."
        )
    st.caption("These findings describe an internal cell-level benchmark. Clinical performance in Malaysia and "
               "performance on P. knowlesi remain unestablished. Malaysian surveillance data provide public "
               "health context and were separate from the classifier experiment.")

st.subheader("Study methods and supporting evidence")
methods, metrics, refs = st.tabs(("Methods", "Model performance", "References"))
with methods:
    path = ROOT / "docs" / "METHODOLOGY.md"
    if path.is_file():
        _, *sections = path.read_text(encoding="utf-8").split("\n## ")
        for section in sections:
            title, body = section.split("\n", 1)
            with st.expander(title, expanded=title == "Scientific objectives"):
                if title == "MobileNetV2":
                    st.graphviz_chart("""
                    digraph {
                      graph [bgcolor=transparent, rankdir=TB]
                      node [shape=box, style="rounded,filled", fillcolor="#E0F5EF",
                            color="#06766C", fontname="sans-serif", fontsize=12]
                      edge [color="#668998"]
                      "RGB input · 224 × 224" -> "Frozen MobileNetV2" -> "Global average pooling"
                        -> "Dropout · 0.25" -> "Sigmoid · cell score"
                    }
                    """)
                st.markdown(body.strip())
with metrics:
    if result is None:
        st.info(UNTRAINED)
    else:
        st.subheader("Held-out cell evaluation")
        st.write(f"The test set contained **{result['test_images']:,} cells from {result['test_patients']} patients**. "
                 f"The decision threshold of **{result['threshold']:.2f}** was fixed before evaluation.")
        for choices in (("Accuracy", "accuracy"), ("Sensitivity / recall", "sensitivity"),
                        ("Specificity", "specificity"), ("ROC-AUC", "roc_auc")), (
                        ("Precision", "precision"), ("F1-score", "f1"), ("Best checkpoint epoch", "best_epoch")):
            for column, (label, key) in zip(st.columns(len(choices)), choices):
                column.metric(label, f"{result[key]:.3f}" if key in {"roc_auc", "f1"}
                              else str(result[key]) if key == "best_epoch" else f"{result[key]:.1%}", border=True)
        st.caption("Sensitivity and recall are the same measure for the parasitized class. These results come from an internal cell-level benchmark.")
        if "balanced_accuracy" in result:
            with st.expander("Additional held-out metrics and prevalence assumptions"):
                st.markdown(
                    f"**Balanced accuracy** {result['balanced_accuracy']:.1%}  \n"
                    f"**Area under the precision–recall curve** {result['pr_auc']:.3f}  \n"
                    f"**Brier score** {result['brier_score']:.3f}  \n"
                    f"**Expected calibration error (10 equal-width bins)** {result['ece_10_equal_width']:.3f}"
                )
                estimates = pd.DataFrame([
                    {"Assumed parasitized-cell prevalence": f"{row['assumed_cell_prevalence']:.0%}",
                     "Positive predictive value": f"{row['ppv']:.1%}",
                     "Negative predictive value": f"{row['npv']:.1%}"}
                    for row in result["predictive_values"]
                ])
                st.dataframe(estimates, hide_index=True, use_container_width=True)
                st.caption("Illustrative cell-level calculations assume the benchmark sensitivity and specificity transport to a different cell prevalence. These are not patient-level estimates. The deployed review band and technical screening are separate from the baseline threshold evaluation.")
        for name, title in (("learning_curves.png", "Training and validation curves"),
                            ("confusion_matrix.png", "Confusion matrix"),
                            ("roc_curve.png", "Receiver operating characteristic")):
            path = RESULTS / "figures" / name
            if path.is_file():
                with st.expander(title, expanded=name == "confusion_matrix.png"):
                    st.image(str(path), caption=title)
        if result.get("errors"):
            st.subheader("Examples of incorrect classifications")
            labels = {0: "Uninfected", 1: "Parasitized"}
            errors = pd.DataFrame([{"Dataset label": labels[row["reference_label"]],
                                    "Predicted label": labels[row["predicted_label"]],
                                    "Model output": round(row["score"], 3)} for row in result["errors"]])
            st.dataframe(errors, hide_index=True, use_container_width=True)
            st.caption("Examples are the highest-scoring false positives and lowest-scoring false negatives. Local evaluation also generates a microscopy montage.")
with refs:
    path = ROOT / "docs" / "REFERENCES.md"
    if path.is_file():
        st.markdown(path.read_text(encoding="utf-8").split("\n", 1)[1])
