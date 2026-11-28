"""Source links shared between questionnaire, prevention and surveillance modules."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Reference:
    number: int
    label: str
    url: str

    @property
    def link(self) -> str:
        return f"[{self.number}. {self.label}]({self.url})"


WHO = Reference(1, "WHO malaria fact sheet", "https://www.who.int/news-room/fact-sheets/detail/malaria")
GRIGG = Reference(2, "Grigg et al., Sabah case–control study", "https://doi.org/10.1016/S2542-5196(17)30031-1")
FORNACE = Reference(3, "Fornace et al., northern Sabah survey", "https://doi.org/10.1016/S2542-5196(19)30045-2")
KKM = Reference(4, "KKM knowlesi malaria guideline", "https://www.moh.gov.my/en/publications-and-reports/policies-act-policies-guide-lines/garis-panduan-umum-kkm/senarai-garis-panduan-umum-awam/garis-panduan-pengurusan-malaria-knowlesi-di-malaysia-edisi-1-2025")
CDC_BITES = Reference(5, "CDC mosquito bite prevention", "https://www.cdc.gov/mosquitoes/prevention/preventing-mosquito-bites-while-traveling.html")
CDC_TRAVEL = Reference(6, "CDC Malaysia travel guidance", "https://wwwnc.cdc.gov/travel/destinations/traveler/none/malaysia")
NLM = Reference(7, "NIH/NLM dataset documentation", "https://lhncbc.nlm.nih.gov/LHC-downloads/dataset.html")
RAJARAMAN = Reference(8, "Rajaraman et al., cell dataset study", "https://doi.org/10.7717/peerj.4568")
DOSM = Reference(9, "DOSM compendium, Table 5.25", "https://www.dosm.gov.my/uploads/release-content/file_20260330124122.pdf#page=371")
MOH_REPORTS = Reference(10, "MOH annual reports", "https://www.moh.gov.my/en/publications-and-reports/infographics-reports-statistics/annual-report/list-of-annual-report")
SPECIES_STUDY = Reference(11, "Hussin et al., species distribution", "https://doi.org/10.1186/s12936-020-3135-x")
KNOWLESI_STUDY = Reference(12, "Phang et al., Peninsular Malaysia", "https://doi.org/10.3390/ijerph17249271")
GEOGRAPHY = Reference(13, "geoBoundaries and OpenStreetMap contributors", "https://www.geoboundaries.org/api/current/gbOpen/MYS/ADM1/")
WMR = Reference(14, "WHO World Malaria Report 2025", "https://www.who.int/teams/global-malaria-programme/reports/world-malaria-report-2025")
PHIL = Reference(15, "CDC / Dr Greene, PHIL 4885", "https://wwwn.cdc.gov/phil/Details.aspx?pid=4885")
MOH_BULLETIN = Reference(16, "MOH epidemiology bulletin, December 2025", "https://www.moh.gov.my/images/04-penerbitan/buletin/epidemiologi/BULETIN_EPIDEMIOLOGI_BAHAGIAN_KAWALAN_PENYAKIT_EDISI_DISEMBER_2025_1.pdf#page=21")
