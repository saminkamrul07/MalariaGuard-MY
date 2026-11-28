# MalariaGuard MY research V2

This page documents the V2 baseline. See the [later full thin-smear workflow](THIN_SMEAR_FIELD.md) for the separate field model.

## Implemented workflows

| Area | Scope |
| --- | --- |
| Detection | Up to six single-frame PNG, JPEG, TIFF or WebP images, each up to 8 MB and 16 megapixels. Pillow verifies decoded content. The technical screen reports contrast, median brightness and a Laplacian focus proxy. |
| Specimen routing | The supplied image type determines eligibility for the existing model. Unknown inputs, full fields and non-microscopy photos declared as such receive no model score. Only confirmed single-cell thin-film crops that pass the technical screen reach the model. |
| Abstention | Inputs of limited quality are indeterminate. A score within ±0.05 of the bundled decision threshold is also indeterminate. These are conservative engineering rules with no clinical calibration or independently measured performance. |
| Workstation | Pan and zoom preview, optional model-input comparison and a 4 × 4 occlusion sensitivity chart for scored crops. This shows the signed difference from the original cell score after replacing each input tile with the image median colour. The model does not produce coordinates, segmentation masks or parasite counts. |
| Reports | Per-image results and technical diagnostics, an anonymous session specimen ID, supplied stain and magnification, model hash prefix, limitations and references. PDF adds a reduced-resolution image preview. JSON preserves unavailable outputs as null and CSV leaves those fields empty. |
| Quantification | Separate educational calculators accept independently obtained microscopy counts. The thick-film calculator checks the 200- or 500-WBC rule, requires completed sampling and labels measured versus assumed WBC concentration. The thin-film calculator requires completed sampling and counts each infected erythrocyte once. Calculator results do not feed into AI reports or severity decisions. |
| Exposure | Ten questions, optional answers, backward navigation, English and Bahasa Melayu prompts and emergency guidance. Source-linked prevention recommendations and detailed citation text are in English. Results describe reported exposure factors and identify skipped or uncertain items. |
| Surveillance | Annual and regional 2D choropleth and WebGL 3D case-count view, year and geography controls, source table, historical species and 2D/table fallback. 3D markers are approximate polygon centroids. The capital aggregate appears once in the 3D view and table. Change is shown when the comparison uses the same source series. |
| Interface | Existing Streamlit dock, responsive overflow, dark mode, medical assistance and separate reports and education modules. |

The app processes uploaded images in its active Streamlit session, creates reports in memory, and provides deletion controls. Metadata-free preview and full-resolution PNGs are available for export. The application leaves source files intact. A hosted installation receives uploads over the connection to its Streamlit server. The app does not train on uploads or send them to third-party inference services. Use only de-identified research inputs. A clinical deployment would require a separate privacy, security, regulatory and retention review.

## Data and validation

The model, training split, and dataset scope are documented in the [dataset card](DATASET_CARD.md), [model card](MODEL_CARD.md) and [evaluation report](EVALUATION.md). The original NIH/NLM files were reacquired locally and checked against the published hashes. Held-out examples and patient-disjoint split tests run with the locally downloaded data. Raw microscopy and patient mappings are excluded from source control.

The saved weights were re-evaluated on all 4,962 held-out cells from 30 patients after reconstructing the split and matching its SHA-256 in the model manifest. The run reproduced the original confusion matrix and measured 93.7% accuracy, 91.9% sensitivity, 96.3% specificity, 94.1% balanced accuracy, 0.982 AUROC, 0.987 area under the precision–recall curve, 0.050 Brier score and 0.034 expected calibration error using ten equal-width score bins. These values characterise the original fixed-threshold cell benchmark. The app's technical screen and review band have separate, unmeasured operating characteristics. No retraining took place.

| Source reviewed | Use in this release |
| --- | --- |
| [NIH/NLM research data](https://data.lhncbc.nlm.nih.gov/public/Malaria/index.html) and [Rajaraman et al.](https://doi.org/10.7717/peerj.4568) | Bundled model and baseline evaluation use single-cell binary labels from Bangladesh. |
| [BBBC041](https://bbbc.broadinstitute.org/p-vivax-malaria-infected-human-blood-smears), [Ugandan thick/thin film publication](https://pmc.ncbi.nlm.nih.gov/articles/PMC11719325/) and [blood film dataset catalogue](https://itunuisewon.github.io/Malaria_Blood_Film_Images/All_Datasets/Summary_Table.html) | Candidate sources. No weights were trained or enabled from these sources. Before integration, verify specimen-level grouping, dataset reuse terms and annotation compatibility. |
| [Grigg et al.](https://pubmed.ncbi.nlm.nih.gov/28758162/) and [Fornace et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC6484808/) | Population-level exposure associations inform qualitative guidance. No individual-level model was fitted. |
| [WHO parasite counting SOP](https://www.who.int/publications/i/item/HTM-GMP-MM-SOP-09) | Reference for supervised microscopy counting. |
| [Malaysia government MERS 999](https://www.malaysia.gov.my/en/topics/mers-999-emergency-line), [MOH contact](https://www.moh.gov.my/en/contact-us), [MOH District Health Office directory](https://hq.moh.gov.my/fsq/xs/page.php?s=pejabat-kesihatan-daerah) | Official assistance links, checked 28 November 2026. MOH general-enquiries number was confirmed against the contact page. MERS 999 and the hospital and clinic directories were verified through indexed official government pages. |
| [Surveillance source inventory](DATA_SOURCES.md) | Bundled extracts and boundary file. WHO and KKMNOW were reviewed as discovery sources. The app uses versioned published observations and does not call a live malaria API. |

## Reference evidence for each image

MobileNetV2 scores supported cell crops using patterns learned from the NIH/NLM training split. The results page compares that score with class-labelled aggregate counts from the same model's held-out benchmark. There are ten fixed 0.10-wide intervals. Each includes its lower bound. The last interval includes 1.00. These counts describe how the model scored reference cells and do not measure visual similarity or a patient's probability of infection. The app verifies the model and evaluation identifiers before showing a comparison.

The repository bundles the model and aggregate benchmark results. The upload workflow does not need to download or scan the raw NIH/NLM image archive. The epidemiology datasets support the separate surveillance dashboard. The patient infection risk field remains "Cannot be estimated from this image", with a link to qualitative exposure and symptom assessment.

## Scientific and technical limits

Automatic smear recognition and out-of-distribution detection, full-field detection, stage/species classification, automated burden, calibrated clinical probability and independent Malaysian validation require additional data and experiments. Technical checks cannot establish whether a photo is microscopy. A user can mislabel an image, so specimen routing must not be relied on for patient care. The existing baseline has no validated patient-level interpretation.

The 3D view uses WebGL with the same bundled data as 2D. District layers, healthcare accessibility, environmental modelling, forecasting and scenario modelling are unavailable without compatible inputs and validation. The assistance module links the official PKD directory and does not maintain a local facility database. The UI remains Streamlit; no separate REST API or background service is required or implemented.

## Run and verify

On Windows, extract the branch ZIP and run `launch_windows.bat` with Python 3.12 installed. Once the environment is ready, open the address printed by Streamlit. To run the suite with reproducible NLM tests, acquire the data using `python -m training.dataset`, then run `python -m pytest -q`. For data kept elsewhere, set `MALARIAGUARD_TEST_DATA` to its directory.
