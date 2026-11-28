# Internal evaluation report

The experiment used the final frozen MobileNetV2 model on its preassigned patient-held-out test cells. Validation loss selected the checkpoint. The 0.50 cutoff was prespecified and applied once to the exported model. ROC-AUC was calculated from continuous test scores.

| Partition | Patients | Uninfected cells | Parasitized cells | Total cells |
| --- | ---: | ---: | ---: | ---: |
| Train | 140 | 9,671 | 9,014 | 18,685 |
| Validation | 30 | 2,063 | 1,848 | 3,911 |
| Test | 30 | 2,045 | 2,917 | 4,962 |

The audited archive contained 27,558 cells from 200 patients. No byte-identical duplicate cells were found. All eligible cells were used and the best validation checkpoint came from epoch 5. The source archive, model and split hashes are recorded in the [run manifest](../results/metrics/run_manifest.json).

| Cell-level metric | Held-out value |
| --- | ---: |
| Accuracy | 93.73% |
| Sensitivity | 91.94% |
| Specificity | 96.28% |
| Precision | 97.24% |
| Recall | 91.94% |
| F1-score | 0.945 |
| ROC-AUC | 0.982 |

| Dataset label | Predicted uninfected | Predicted parasitized |
| --- | ---: | ---: |
| Uninfected | 1,969 | 76 |
| Parasitized | 235 | 2,682 |

## Figures and error examples

![Training and validation accuracy and loss](../results/figures/learning_curves.png)

![Held-out cell confusion matrix](../results/figures/confusion_matrix.png)

![Held-out cell receiver operating characteristic](../results/figures/roc_curve.png)

| Dataset label | Predicted label | Parasitized-class score |
| --- | --- | ---: |
| Uninfected | Parasitized | 0.9996 |
| Uninfected | Parasitized | 0.9972 |
| Uninfected | Parasitized | 0.9964 |
| Parasitized | Uninfected | 0.0126 |
| Parasitized | Uninfected | 0.0148 |
| Parasitized | Uninfected | 0.0222 |

The selected rows show the most confidently incorrect predictions within each error type. They illustrate how misleading high scores can be, rather than representing typical errors. The local evaluation command generates a private montage of the actual crops. The public package includes the labels and scores and leaves the original microscopy images in the downloaded NLM dataset.

The original classes and the reported metrics are at cell level. Dependence between cells from a patient, the single source site and the lack of calibration or external validation limit interpretation. Performance from the final benchmark cannot establish accuracy for whole blood smears, individual patients or *P. knowlesi*.
