# MalariaGuard MY model card

## Intended use

An educational benchmark for one RGB crop of a red blood cell from a prepared thin smear. It can demonstrate the behaviour of a binary classifier on inputs that resemble the source data. It has no established clinical utility. It does not analyse whole slides, identify species or provide a diagnosis or treatment recommendation.

## Model and training

The model accepts 224 × 224 × 3 RGB pixels, applies its own MobileNetV2 rescaling, and returns a sigmoid score for a parasitized cell. It uses frozen ImageNet MobileNetV2, global average pooling, 0.25 dropout and a single dense output. The head is trained with Adam and binary cross-entropy and selected by validation loss. A fixed decision threshold of 0.50 defines a positive prediction.

The released run used the full dataset. Training used 18,685 cells from 140 patients. Validation used 3,911 cells from 30 patients. The selected checkpoint came from epoch 5. Held-out accuracy was 93.7%, sensitivity was 91.9%, and ROC-AUC was 0.982 across 4,962 cells from 30 patients. The [evaluation report](EVALUATION.md) contains all metrics and the error counts.

## Limitations

A held-out split from the same institution reduces overlap between individual patients, while sharing collection conditions with training. The model could exploit stain, imaging or crop artefacts that vary across hospitals. The observed dataset cell balance and microscopy process differ from clinical workflows. False positives and false negatives are documented. No species-level inference or generalisation to *P. knowlesi*, other species, or Malaysian clinical samples has been established.

Clinical use would require external validation, an ethically governed collection, calibration and an assessment protocol at the specimen or patient level. A score for an isolated cell cannot measure clinical infection probability. [Dataset card](DATASET_CARD.md)
