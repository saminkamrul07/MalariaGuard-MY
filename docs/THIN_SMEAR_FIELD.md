# Full thin-smear field analysis

Select **Thin-film field** in **AI Detection** and upload a focused Giemsa-stained microscope view. One upload can contain up to six fields from the same specimen. The app checks image quality, examines candidate cell regions and marks flags on the uploaded image for expert review. JSON contains the original pixel coordinates, CSV includes screened and flagged region counts, and the PDF marks flagged regions on its field preview.

This workflow covers the submitted microscope views. A field is one part of a slide. Complete physical-slide coverage and whole-slide scanner files are outside the model's scope. Thick-smear photos continue to receive a quality review. A flag does not establish a diagnosis, estimate a patient's infection risk, identify a species or confirm a parasite count or density.

## Dataset and method

Courtesy of the U.S. National Library of Medicine. **NIH-NLM-ThinBloodSmearsPf** contains 965 Giemsa-stained thin blood smear images from 193 participants in Bangladesh, with expert cell point or polygon annotations. The current model uses independently implemented Hough region proposals and logistic scoring. No RBCNet or MalariaGuard single-cell weights are used for full fields. [Dataset and license](https://data.lhncbc.nlm.nih.gov/public/Malaria/NIH-NLM-ThinBloodSmearsPf/index.html) · [Kassim et al. 2021](https://doi.org/10.1109/JBHI.2020.3034863) · [Bundled data license](NIH_NLM_THIN_SMEARS_LICENSE.txt)

The pipeline resizes while retaining aspect ratio, proposes approximately circular cell regions, and measures intensity, stain colour and local contrast. A class-balanced logistic model scores each region using standardized features. The score is uncalibrated.

The training script hashes images and excludes exact duplicates before grouping by parsed patient identifiers. It uses a fixed seed and samples two images per patient group to bound runtime. The training, validation and test splits contain 134, 29 and 29 groups. Region matches use annotated point or polygon centers and count each correctly matched cell once. Validation selected a threshold of 0.85 under a limit of two unmatched flags per field on average.

## Internal held-out benchmark

- **58 fields from 29 held-out patient groups.** 42 fields had at least one annotated parasitized cell.
- **361 of 538** annotated parasitized cells matched a flag (67.1%). **143 additional flags** did not match a unique annotated parasitized cell.
- **40 of 42** fields containing annotated parasitized cells had at least one correct flag. **12 of 16** fields without annotated parasitized cells still had flags.

The missed cells and false flags limit clinical interpretation. This benchmark uses one dataset. Performance on thick smears, other species, different microscopes and whole-slide scans is unmeasured.

## Reproduce

Download the original archive from NLM and run the command below. The source archive checksum is recorded in the bundled `models/thin-smear-field.json`. Raw images and annotations are omitted from the GitHub ZIP.

```sh
python -m training.train_thin_smear /path/to/NIH-NLM-ThinBloodSmearsPf.zip
```
