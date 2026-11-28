# NIH/NLM Malaria Cell Images dataset card

## Provenance and sample

The classifiers in this repository use the NLM single-cell archive and the accompanying mappings, cited as references 7 and 8. The primary source covers segmented red blood cell crops from Giemsa-stained thin smears imaged at Chittagong Medical College Hospital in Bangladesh. The official archive contains 13,779 parasitized and 13,779 uninfected cells. It draws on 150 *P. falciparum*-infected patients and 50 uninfected patients. Non-parasitized cells from infected patients are included in the uninfected class.

- Official files, accessed 26 November 2026. [NLM archive directory](https://data.lhncbc.nlm.nih.gov/public/Malaria/index.html)
- Original collection and documentation. [NLM dataset documentation](https://lhncbc.nlm.nih.gov/LHC-downloads/dataset.html)
- Original study. [Rajaraman et al.](https://doi.org/10.7717/peerj.4568)
- Community mirror, referenced for discoverability. Training used the original NIH files. [Kaggle mirror](https://www.kaggle.com/datasets/iarunava/cell-images-for-detecting-malaria)

## Files and integrity

| Official filename | SHA-256 of the download used |
| --- | --- |
| cell_images.zip | `0a949556b2414159b5100192609805376654c4266d8d187be9b1922fad43c668` |
| patientid_cellmapping_parasitized.csv | `d0367e513397404e980baee2a641bce9ce329a22e62ea9007962dfca2f8418d3` |
| patientid_cellmapping_uninfected.csv | `a8577b21e7154724f4bbd18326218e2c63a99b22ab372b79a7530d36df6dab78` |

The parasitized mapping has 151 entries across 150 infected patients. Patient 8 appears under two microscope variants. The uninfected cell mapping has 201 entries, including mappings for infected patients. The parser uses the documented P code for infected patients and the collection number in control mappings. These identities are established from published identifiers, whose accuracy depends on the original documentation and labelling. The program requires exact correspondence between delivered PNG files and both mappings. It assigns its own reproducible 70/15/15 patient split. The paper describes its own patient-level cross-validation, so these results should not be compared as if they came from the same test partition.

This run audited every PNG by byte hash. Byte equality checks cannot identify near-duplicates, crops that overlap on a single source image, or visual duplicates with different encoding. Grouping by patient controls leakage from related cells of the same documented patient.

## Access and reuse

The official provider publicly supplies this cell archive and its mappings. The archive listing and linked single-cell documentation do not state a separate explicit redistribution licence for these exact files. The journal article has its own open-access licence. Separate NLM projects and mirrors may have different terms. Obtain clarification from the provider before republishing microscopy files or related assets whose reuse terms are uncertain. The Git and handoff archives omit the raw dataset, patient mappings, split manifest with filenames and example-cell montage.

## Representativeness and intended use

This is a single-institution Bangladesh dataset with a nearly equal class balance at image level. Real specimen prevalence, scanning workflows, staining and crop quality can differ substantially. Normal cells from infected specimens make clear why a negative cell cannot rule out disease in a person. The dataset provides no basis for claims about reliable *P. knowlesi* detection or clinical performance in Malaysia.
