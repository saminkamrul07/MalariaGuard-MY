# MalariaGuard MY
## An AI-Assisted Malaria Detection, Epidemiological Surveillance and Prevention System for Malaysia

### Abstract

MalariaGuard MY combines a deep-learning microscopy benchmark with an exposure questionnaire, a prevention centre and a dashboard of Malaysian notifications. A frozen MobileNetV2 model was trained on the NLM thin-smear cell dataset and assessed on a patient-held-out split. The public health components draw on Malaysian observational studies and institutional guidance. The completed prototype is intended for biomedical education and reproducible machine-learning research.

### Introduction

Malaria is caused by *Plasmodium* parasites and is typically transmitted by infected female *Anopheles* mosquitoes. Zoonotic *P. knowlesi* malaria remains important in Malaysia. Research in Sabah identified associations with activities including plantation work, forest use and sleeping outdoors. Machine-learning demonstrations can help learners interpret microscopy classification, while population-level data show the importance of considering local transmission patterns [1–4, 14, 16].

### Objectives

1. Train and internally evaluate a binary classifier for cropped red blood cells.
2. Translate documented Malaysian exposures into interpretable rules and cite each prevention action.
3. Display historical malaria notifications, case categories and species data with their provenance and coverage.

### Materials and methods

The study used the official NLM archive of 27,558 Giemsa-stained thin-smear cell crops from 200 patients in Bangladesh [7, 8]. Patient mappings and SHA-256 hashes were used to audit partition membership and byte-identical duplication. The 70/15/15 split assigned patients before fitting. RGB inputs were resized to 224 × 224 and rescaled for a frozen, pretrained MobileNetV2 model [17]. A flipped and rotated view was cached for each training cell. A sigmoid output was fitted with Adam and binary cross-entropy. Validation loss selected the checkpoint. The 0.50 threshold preceded held-out evaluation.

Exposure guidance used the Sabah studies and WHO, KKM and CDC recommendations [1–6]. Surveillance combined published numeric extracts from DOSM, MOH and historical research. Each chart retains its respective period, definition and geography [9–13, 16].

### Results

The held-out set contained 4,962 cells from 30 patients. Cell-level accuracy was 93.73%, sensitivity was 91.94%, and ROC-AUC was 0.982. The model classified 2,682 parasitized cells correctly and missed 235. It classified 1,969 uninfected cells correctly and flagged 76 as potentially parasitized.

The 2025 MOH epidemiology bulletin reports 2,592 malaria notifications, including 2,088 zoonotic and 504 human malaria cases. The historical species series and Peninsular Malaysia *P. knowlesi* trend provide context for different periods. These views use observed report counts and have no matched population denominator [9, 11, 12, 16].

### Discussion

The benchmark shows that ImageNet features can distinguish many parasitized and uninfected cells from the source collection. The misclassifications show the importance of reporting errors and avoiding diagnostic confidence claims. A patient may have uninfected cells despite having malaria. The prevention modules make a separate contribution by connecting reported activities to bite-prevention measures and prompt medical assessment.

### Limitations

Demographic coverage, staining, acquisition equipment and segmentation reflect one institution. The model has no external clinical, Malaysian or *P. knowlesi* validation. The questionnaire flags educational prompts and does not estimate an individual probability of infection. In the dashboard, changing definitions, diagnostic methods and reporting systems can affect comparability. Notification geography can differ from where infection occurred.

### Conclusion

MalariaGuard MY links reproducible cell classification, Malaysian surveillance and cited prevention guidance in a working research prototype. A future Malaysian validation study should use ethically approved multi-site specimens, include *P. knowlesi*, and prespecify patient-level endpoints and uncertainty estimates.

### References

1. World Health Organization. Malaria [Internet]. Geneva: WHO [cited 2026 Nov 26]. [Fact sheet](https://www.who.int/news-room/fact-sheets/detail/malaria)
2. Grigg MJ, Cox J, William T, Jelip J, Fornace KM, Brock PM, et al. Individual-level factors associated with the risk of acquiring human Plasmodium knowlesi malaria in Malaysia: a case-control study. Lancet Planet Health. 2017;1(3):e97–104. [doi:10.1016/S2542-5196(17)30031-1](https://doi.org/10.1016/S2542-5196(17)30031-1)
3. Fornace KM, Brock PM, Abidin TR, Grignard L, Herman LS, Chua TH, et al. Environmental risk factors and exposure to the zoonotic malaria parasite Plasmodium knowlesi across northern Sabah, Malaysia: a population-based cross-sectional survey. Lancet Planet Health. 2019;3(4):e179–86. [doi:10.1016/S2542-5196(19)30045-2](https://doi.org/10.1016/S2542-5196(19)30045-2)
4. Ministry of Health Malaysia. Garis panduan pengurusan malaria knowlesi di Malaysia. Edisi 1 [Internet]. Putrajaya: KKM; 2025 [cited 2026 Nov 26]. [Guideline](https://www.moh.gov.my/en/publications-and-reports/policies-act-policies-guide-lines/garis-panduan-umum-kkm/senarai-garis-panduan-umum-awam/garis-panduan-pengurusan-malaria-knowlesi-di-malaysia-edisi-1-2025)
5. Centers for Disease Control and Prevention. Preventing mosquito bites while traveling [Internet]. Atlanta: CDC [cited 2026 Nov 26]. [Mosquito bite guidance](https://www.cdc.gov/mosquitoes/prevention/preventing-mosquito-bites-while-traveling.html)
6. Centers for Disease Control and Prevention. Malaysia: traveler view [Internet]. Atlanta: CDC [cited 2026 Nov 26]. [Travel health guidance](https://wwwnc.cdc.gov/travel/destinations/traveler/none/malaysia)
7. National Library of Medicine. LHNCBC downloads: datasets [Internet]. Bethesda (MD): NLM [cited 2026 Nov 26]. [Dataset documentation](https://lhncbc.nlm.nih.gov/LHC-downloads/dataset.html)
8. Rajaraman S, Antani SK, Poostchi M, Silamut K, Hossain MA, Maude RJ, et al. Pre-trained convolutional neural networks as feature extractors toward improved malaria parasite detection in thin blood smear images. PeerJ. 2018;6:e4568. [doi:10.7717/peerj.4568](https://doi.org/10.7717/peerj.4568)
9. Department of Statistics Malaysia. Compendium of environment statistics, Malaysia 2025. Putrajaya: DOSM; 2025. Table 5.25, p. 345 [cited 2026 Nov 26]. [Report](https://www.dosm.gov.my/uploads/release-content/file_20260330124122.pdf#page=371)
10. Ministry of Health Malaysia. List of annual report [Internet]. Putrajaya: MOH [cited 2026 Nov 26]. [Report catalogue](https://www.moh.gov.my/en/publications-and-reports/infographics-reports-statistics/annual-report/list-of-annual-report)
11. Hussin N, Lim YAL, Goh PP, William T, Jelip J, Mudin RN. Updates on malaria incidence and profile in Malaysia from 2013 to 2017. Malar J. 2020;19:55. [doi:10.1186/s12936-020-3135-x](https://doi.org/10.1186/s12936-020-3135-x)
12. Phang WK, Abdul Hamid MH, Jelip J, Mudin RN, Chuang TW, Lau YL, et al. Spatial and temporal analysis of Plasmodium knowlesi infection in Peninsular Malaysia, 2011 to 2018. Int J Environ Res Public Health. 2020;17(24):9271. [doi:10.3390/ijerph17249271](https://doi.org/10.3390/ijerph17249271)
13. geoBoundaries. Malaysia ADM1, gbOpen, boundary ID MYS-ADM1-15666254 [Internet]. Original geometry from OpenStreetMap contributors and Wambacher [cited 2026 Nov 26]. [Boundary metadata](https://www.geoboundaries.org/api/current/gbOpen/MYS/ADM1/)
14. World Health Organization. World malaria report 2025. Geneva: WHO; 2025. [Report](https://www.who.int/teams/global-malaria-programme/reports/world-malaria-report-2025)
15. Greene. Plasmodium falciparum blood-smear photomicrograph [image on the Internet]. Atlanta: Centers for Disease Control and Prevention; 1967 [cited 2026 Nov 26]. Public Health Image Library identifier 4885. [Image record](https://wwwn.cdc.gov/phil/Details.aspx?pid=4885)
16. Ministry of Health Malaysia, Disease Control Division. Buletin Epidemiologi. Edisi Oktober–Disember 2025. Putrajaya: MOH; 2025 (issue date). Malaria, p. 18 [cited 2026 Nov 26]. [Bulletin](https://www.moh.gov.my/images/04-penerbitan/buletin/epidemiologi/BULETIN_EPIDEMIOLOGI_BAHAGIAN_KAWALAN_PENYAKIT_EDISI_DISEMBER_2025_1.pdf#page=21)
17. Sandler M, Howard A, Zhu M, Zhmoginov A, Chen LC. MobileNetV2: inverted residuals and linear bottlenecks. In: Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition. 2018. p. 4510–20. [doi:10.1109/CVPR.2018.00474](https://doi.org/10.1109/CVPR.2018.00474)
