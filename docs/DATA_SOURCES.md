# Surveillance and boundary data

The application uses versioned historical CSVs and checks Malaysia's MOH bulletin index for new published malaria tables. The table below and `data/sources.csv` give source locators, dates, geography, definitions and limitations. Source tables were cross-checked against their published PDFs or original journal pages on 26 November 2026.

| File | Original source and period | Coverage and measure |
| --- | --- | --- |
| `malaysia_cases.csv` | DOSM Compendium of Environment Statistics, Malaysia 2025, Table 5.25 (printed p. 345, PDF p. 371), imprint December 2025. Calendar years 2020–2024. | Malaysia total and first-level report units. Counts of reported malaria cases, all types. DOSM cites MOH as the original source. |
| `malaysia_cases.csv` | MOH epidemiology bulletin, October–December 2025 issue (printed p. 18, PDF p. 21). Epidemiological weeks 1–53 of 2025 and the comparison weeks 1–52 of 2024. | All-malaria national and first-level counts for 2025. National zoonotic and human malaria category counts for 2024 and 2025. |
| `historical_species.csv` | Hussin et al., published 31 January 2020, Table 3. January 2013 to December 2017. | Malaysia-wide totals across five years, by species or mixed infections. Confirmed cases notified to MOH. |
| `peninsular_knowlesi.csv` | Phang et al., published 11 December 2020, Table 4, Malaysia total row for the study area. Calendar years 2011–2018. | Confirmed *P. knowlesi* monoinfections reported in Peninsular Malaysia, including imported cases. |
| `malaysia_adm1.geojson` | geoBoundaries gbOpen ADM1 MYS-ADM1-15666254, simplified, boundary reference year 2017. | Thirteen states and three federal territories, matched by `shapeISO`. Boundaries provide historical geographic context. |

## Latest published MOH data

The **Latest published** tab checks the MOH bulletin index on open, with a 30-minute refresh while the app is open and a manual check button. Updates appear when a supported bulletin is published and its extracted totals reconcile. This is publication-based surveillance. A disruption or unsupported PDF layout falls back to the last verified data available in the session or the bundled snapshot.

At the 28 November 2026 check, issues 1/2026 and 2/2026 supplied **1,293 Malaysia notifications for epidemiological weeks 1–25 of 2026**, compared with **1,108** for the same weeks of 2025. Issue 1 (PDF page 8) reports 590 notifications for 2026 weeks 1–12, and issue 2 (PDF page 11) adds 703 for weeks 13–25. MOH's latest table says its data were confirmed on 1 July 2026. The dashboard shows the table's date separately from the app's source-check timestamp. [MOH bulletin index](https://www.moh.gov.my/penerbitan-dan-laporan/buletin-rujukan/buletin/senarai-buletin/buletin-epidemiologi-bahagian-kawalan-penyakit-4)

The latest verified state and transmission table is issue 1/2026 (PDF page 12), covering **weeks 1–12**. It reports 100 human and 490 zoonotic cases, summing to 590. The regional table omits a separate Putrajaya count. The source data for notification windows and state snapshots are bundled in `data/processed/moh_notifications.json`. Partial-year totals are shown separately from the historical annual series and same-week comparisons use matching windows.

## Extract and reconcile

1. Read DOSM Table 5.25 into one row per geography and calendar year. The Appendix 9 legend identifies the dash as nil, blank or no cases and separately marks unavailable values with two dots. In this count table the dash was recorded as 0. The resulting state figures sum to the reported national total for each year. Kuala Lumpur and Putrajaya form a combined row in the table.
2. Read the 2025 bulletin state table’s last column for all-malaria counts. Read its adjacent national comparison table for human and zoonotic categories. The 2025 state values and the two category counts reconcile to 2,592. The report gives 2,384 all-malaria notifications for its 2024 comparator, matching DOSM. The bulletin does not give a standalone figure for Putrajaya. The map shows that gap and preserves Labuan’s explicit zero.
3. Read the national species totals from Hussin et al. and the study-area total by year from Phang et al. Those extracts reconcile to 16,500 and 2,767 respectively. They describe different geographies, case categories and periods.
4. Match simplified boundary geometry by ISO subdivision codes. For the combined DOSM capital row, the map repeats the same colour and combined label on both polygons. Tables count this row once.

The `cases` field holds a nonnegative count. A blank field or an absent observation is missing. `year` is reporting year, `region` is the source-derived reporting unit, `category` is the case grouping and `source_id` joins to `data/sources.csv`. `start_year` and `end_year` bound an aggregate period in the historical species file. For future updates preserve source editions, definitions and any revision dates.

## Comparability and missingness

Annual-report totals differ from the displayed series in overlapping years. The MOH 2024 annual report gives 2,246, whereas the later 2025 bulletin comparison and DOSM table give 2,384. The reasons for differences were not documented in the consulted sections, so figures are attributed to their individual sources. The 2025 national all-malaria count also appears in the MOH 2025 annual report. WHO series may use different case definitions, particularly for zoonotic malaria. No WHO estimate was combined with the MOH/DOSM notification series.

State totals reflect reporting geography, which may differ from place of infection. Counts depend on healthcare access, diagnosis, laboratory practices, case classification and reporting completeness. There are no matched population denominators in the app. The 2013–2017 species totals and the 2011–2018 regional knowlesi series do not provide recent national annual species-specific estimates.

## Attribution

The repository contains factual numeric extracts with citations. The original reports retain their publishers’ terms. The geoBoundaries file contains OpenStreetMap-derived data under ODbL 1.0. Credit geoBoundaries, Wambacher and OpenStreetMap contributors when reusing the map. [OpenStreetMap copyright and licence](https://www.openstreetmap.org/copyright)

The header photograph is a public-domain thin blood smear from CDC PHIL, credited to CDC / Dr Greene. Inter is distributed under the SIL Open Font License. [CDC image record](https://wwwn.cdc.gov/phil/Details.aspx?pid=4885)
