# Research methodology

## Scientific objectives

MalariaGuard MY evaluates a binary classifier for cropped red blood cells and links the demonstration to Malaysian exposure education, prevention guidance and surveillance. The intended users include biomedical science students, educators and public health researchers.

## Transmission and Malaysian context

Malaria usually follows a bite from an infected female *Anopheles* mosquito. Parasites first multiply in the liver and then infect red blood cells, where blood-stage infection can cause fever and other symptoms. Malaysia continues to report zoonotic malaria. *Plasmodium knowlesi* has a macaque reservoir, and forest use, plantation work and sleeping outdoors are relevant in Malaysian studies. These studies describe associations in their study populations [1–4, 14, 16].

## Cell data and partitioning

The NIH/NLM archive contains 27,558 segmented cell crops from Giemsa-stained thin smears collected at Chittagong Medical College Hospital, Bangladesh. The source population comprised 150 *P. falciparum*-infected patients and 50 uninfected controls. Uninfected cells can come from either group. The official mappings resolve image membership. Microscope variants for the same patient are grouped together. SHA-256 detects byte-identical duplicates. The audit retains one copy of within-patient duplicates and excludes cross-patient or conflicting-label copies [7, 8].

Patient groups are assigned in a 70/15/15 split with seed 42. Stratification uses whether the patient has parasitized cells. Test groups are isolated from fitting and model selection. The exact split and input checksums are recorded by the training pipeline.

## MobileNetV2

Pillow verifies PNG or JPEG content, corrects EXIF orientation, converts to RGB and resizes to 224 × 224. The exported model scales pixels to the MobileNetV2 range of −1 to +1. A frozen ImageNet-initialised MobileNetV2 extracts features, followed by global average pooling, dropout at 0.25 and a sigmoid output. One seeded flipped and mildly rotated view per training cell is encoded and cached. Validation and test cells use the standard resize only [17].

The classifier head is trained with Adam and binary cross-entropy. Validation loss determines the best checkpoint. Early stopping and a learning-rate reduction use validation loss as well. The saved Keras model includes both the frozen feature extractor and the trained head. Fine-tuning was outside this experiment.

## Evaluation

The threshold was fixed at 0.50 before evaluation. Accuracy, sensitivity, specificity, precision, recall and F1 are measured per cell at that threshold. ROC-AUC uses the continuous model output. The confusion matrix uses reference labels on rows and predictions on columns. Sensitivity is recall for the parasitized class. Cells from a patient are correlated, so the metrics describe this cell benchmark. The Model performance tab gives the sample sizes, plots and actual error examples.

## Exposure and prevention

The four-week recall window is an interface choice informed by the Sabah studies. The rules flag activities and practices that can affect mosquito exposure. State and travel history give context. The questionnaire offers no numerical probability and treats fever after possible exposure as a reason to seek professional assessment today. Guidance pairs each action with a rationale and a source [1–6].

## Surveillance analysis

The dashboard presents reported counts, with source and geography stated for each view. DOSM 2020–2024 and the 2025 epidemiology bulletin use different reporting products, so their points have distinct source labels. Historical species counts and the Peninsular Malaysia knowlesi series keep their published date ranges and case definitions. The prototype does not calculate incidence because it does not include a matched population denominator [9–13, 16].

## Limitations and ethics

- The cell model has only an internal Bangladesh benchmark. Differences in microscopy, staining, instruments, preparation, cell segmentation and population can change performance.
- Both false positives and false negatives occur. A score represents the output for one cropped cell. Patient diagnosis requires clinical assessment and appropriate testing across the specimen.
- The training labels represent a *P. falciparum* source. Performance for *P. knowlesi*, other species, mixed infections and Malaysian samples remains unestablished.
- The project has no prospective clinical validation or regulatory approval. The public health questionnaire is educational and has not been validated as a triage tool.
- The application keeps uploads and questionnaire responses in the active session. Public reports use aggregate surveillance records. Use de-identified and appropriately authorised cell images.

## Future research

A follow-up study should use ethically approved, independently collected Malaysian samples, with adequate *P. knowlesi* representation, whole-smear protocols and independent reference diagnoses. Prespecify patient-level metrics, report uncertainty by resampling patients, assess generalisability across sites and check calibration. Surveillance forecasting would require compatible denominators, validated time-varying data, forward-in-time evaluation and a simple baseline.
