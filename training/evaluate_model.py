"""Evaluate the exported model once on its untouched, patient-held-out split."""

import argparse
import json
import os
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score, auc, brier_score_loss, confusion_matrix, f1_score, precision_recall_curve,
    precision_score, recall_score, roc_auc_score, roc_curve,
)

from src.classifier import file_digest, load_model, model_metadata
from src.microscopy import SCORE_BAND_COUNT, score_band_index
from training.train_model import read_batch

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def score_band_counts(labels, scores):
    counts = [{"uninfected": 0, "parasitized": 0} for _ in range(SCORE_BAND_COUNT)]
    for label, score in zip(labels, scores, strict=True):
        class_label = "parasitized" if label == 1 else "uninfected"
        counts[score_band_index(float(score))][class_label] += 1
    return counts


def extended_metrics(labels, scores, sensitivity, specificity):
    precision, recall, _ = precision_recall_curve(labels, scores)
    bins = np.minimum((scores * 10).astype(int), 9)
    calibration_error = 0.0
    for index in range(10):
        member = bins == index
        if member.any():
            calibration_error += member.mean() * abs(scores[member].mean() - labels[member].mean())
    predictive_values = []
    for prevalence in (.01, .05, .10):
        true_positive = sensitivity * prevalence
        true_negative = specificity * (1 - prevalence)
        positive = true_positive + (1 - specificity) * (1 - prevalence)
        negative = true_negative + (1 - sensitivity) * prevalence
        predictive_values.append({"assumed_cell_prevalence": prevalence,
                                  "ppv": true_positive / positive, "npv": true_negative / negative})
    return {
        "balanced_accuracy": (sensitivity + specificity) / 2,
        "pr_auc": float(auc(recall, precision)),
        "brier_score": float(brier_score_loss(labels, scores)),
        "ece_10_equal_width": float(calibration_error),
        "predictive_values": predictive_values,
        "score_band_counts": score_band_counts(labels, scores),
    }


def metrics_for(labels, scores, threshold):
    predictions = scores >= threshold
    tn, fp, fn, tp = confusion_matrix(labels, predictions, labels=[0, 1]).ravel()
    sensitivity = float(recall_score(labels, predictions, zero_division=0))
    specificity = float(tn / (tn + fp))
    return {
        "test_images": int(len(labels)),
        "threshold": threshold,
        "accuracy": float(accuracy_score(labels, predictions)),
        "sensitivity": sensitivity,
        "specificity": specificity,
        "precision": float(precision_score(labels, predictions, zero_division=0)),
        "recall": sensitivity,
        "f1": float(f1_score(labels, predictions, zero_division=0)),
        "roc_auc": float(roc_auc_score(labels, scores)),
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        **extended_metrics(labels, scores, sensitivity, specificity),
    }


def save_plot(fig, destination):
    fig.savefig(destination, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def save_figures(results, labels, scores, history, directory):
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.3), layout="constrained")
    for ax, metric in zip(axes, ("accuracy", "loss")):
        epochs = range(1, len(history[metric]) + 1)
        ax.plot(epochs, history[metric], color="#0d9488", label="Training")
        ax.plot(epochs, history[f"val_{metric}"], color="#335985", label="Validation")
        ax.set(xlabel="Epoch", ylabel=metric.capitalize(), title=metric.capitalize())
        ax.axvline(results["best_epoch"], color="#64748b", linestyle=":", label="Best validation loss")
    axes[0].legend(frameon=False, fontsize=8)
    save_plot(fig, directory / "learning_curves.png")

    fig, ax = plt.subplots(figsize=(5, 4))
    fpr, tpr, _ = roc_curve(labels, scores)
    ax.plot(fpr, tpr, color="#0d9488", label=f"AUC {results['roc_auc']:.3f}")
    ax.plot([0, 1], [0, 1], "--", color="#64748b")
    ax.set(xlabel="False-positive rate", ylabel="True-positive rate", title="Held-out cell ROC curve")
    ax.legend(loc="lower right", frameon=False)
    save_plot(fig, directory / "roc_curve.png")

    fig, ax = plt.subplots(figsize=(5, 4))
    matrix = np.array(results["confusion_matrix"])
    ax.imshow(matrix, cmap="GnBu", vmin=0)
    classes = ["Uninfected", "Parasitized"]
    ax.set(xticks=[0, 1], yticks=[0, 1], xticklabels=classes, yticklabels=classes,
           xlabel="Predicted cell label", ylabel="Dataset cell label", title="Held-out confusion matrix")
    for row, col in np.ndindex(matrix.shape):
        ax.text(col, row, f"{matrix[row, col]:,}", ha="center", va="center",
                color="white" if matrix[row, col] > matrix.max() / 2 else "#0f172a", fontsize=14)
    save_plot(fig, directory / "confusion_matrix.png")


def score_images(model, root, frame, batch_size):
    scores = []
    paths = frame["path"].tolist()
    for start in range(0, len(paths), batch_size):
        batch = read_batch(root, paths[start:start + batch_size])
        outputs = np.asarray(model(batch, training=False))
        if outputs.shape != (len(batch), 1) or not np.isfinite(outputs).all():
            raise ValueError("The model returned invalid scores.")
        scores.append(outputs[:, 0])
        if (start // batch_size + 1) % 32 == 0 or start + batch_size >= len(paths):
            print(f"Scored {min(start + batch_size, len(paths)):,}/{len(paths):,} held-out cells", flush=True)
    return np.concatenate(scores)


def evaluate(args):
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
    import tensorflow as tf

    if args.threads:
        tf.config.threading.set_intra_op_parallelism_threads(args.threads)
        tf.config.threading.set_inter_op_parallelism_threads(1)
    model_info = model_metadata(args.run)
    split_file = args.run / "split_manifest.csv"
    if file_digest(split_file) != model_info["split_sha256"]:
        raise ValueError("The split manifest differs from the one recorded when the model was trained.")
    frame = pd.read_csv(split_file)
    if set(frame["split"]) != {"train", "validation", "test"}:
        raise ValueError("Expected training, validation and test partitions.")
    if frame.groupby("patient")["split"].nunique().gt(1).any() or frame["sha256"].duplicated().any():
        raise ValueError("Patient or exact duplicate leakage found.")
    test = frame.loc[frame["split"].eq("test")].reset_index(drop=True)
    for row in test.itertuples():
        if file_digest(args.data_dir / row.path) != row.sha256:
            raise ValueError(f"Image content differs from the audited split manifest: {row.path}")
    model, threshold = load_model(args.run)
    labels = test["label"].to_numpy()
    scores = score_images(model, args.data_dir, test, args.batch_size)
    raw = test.assign(score=scores, predicted=(scores >= threshold).astype(int))
    mistakes = raw.loc[raw["label"].ne(raw["predicted"])]
    examples = []
    selected = []
    for label, ascending in ((0, False), (1, True)):
        group = mistakes.loc[mistakes["label"].eq(label)].sort_values("score", ascending=ascending).head(3)
        for column, row in enumerate(group.itertuples()):
            examples.append({"reference_label": int(row.label), "predicted_label": int(row.predicted),
                             "score": float(row.score)})
            selected.append((label, column, row.path, row.score))
    history = json.loads((args.run / "history.json").read_text(encoding="utf-8"))
    results = metrics_for(labels, scores, threshold)
    results.update({"test_patients": int(test["patient"].nunique()), "errors": examples,
                    "model_sha256": model_info["model_sha256"], "best_epoch": model_info["best_epoch"]})
    figures = args.output / "figures"
    metrics = args.output / "metrics"
    private = args.output / "private"
    for directory in (figures, metrics, private):
        directory.mkdir(parents=True, exist_ok=True)
    save_figures(results, labels, scores, history, figures)
    raw.to_csv(private / "test_predictions.csv", index=False)
    if selected:
        fig, axes = plt.subplots(2, 3, figsize=(8, 5), squeeze=False, layout="constrained")
        for ax in axes.ravel():
            ax.axis("off")
        for label, column, path, score in selected:
            ax = axes[label, column]
            ax.imshow(read_batch(args.data_dir, [path])[0])
            ax.set_title(f"{'False positive' if label == 0 else 'False negative'}\nScore {score:.3f}")
        save_plot(fig, private / "misclassified_cells.png")
    (metrics / "evaluation.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2), flush=True)


if __name__ == "__main__":
    from training.train_model import positive

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data/raw/nih"))
    parser.add_argument("--run", type=Path, default=Path("models/runs/full"))
    parser.add_argument("--output", type=Path, default=Path("results"))
    parser.add_argument("--batch-size", type=positive, default=32)
    parser.add_argument("--threads", type=int, default=0)
    arguments = parser.parse_args()
    if arguments.threads < 0:
        parser.error("The thread limit must be nonnegative.")
    evaluate(arguments)
