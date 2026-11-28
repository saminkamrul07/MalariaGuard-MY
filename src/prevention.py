"""Select source-linked prevention actions from reported activities and practices."""

from dataclasses import dataclass

from src.exposure_assessment import Answers, Assessment
from src.references import CDC_BITES, CDC_TRAVEL, FORNACE, GRIGG, KKM, WHO, Reference


@dataclass(frozen=True)
class Recommendation:
    title: str
    action: str
    rationale: str
    sources: tuple[Reference, ...]


REPELLENT = Recommendation(
    "Apply mosquito repellent",
    "Choose a locally authorised repellent containing DEET or picaridin. Apply it to exposed skin and follow "
    "the label for application and reapplication.",
    "Repellent reduces bites on skin that clothing leaves exposed.", (CDC_BITES, KKM),
)
CLOTHING = Recommendation(
    "Cover exposed skin",
    "Wear long sleeves, long trousers and socks, especially for outdoor activities from dusk onward.",
    "Covering the skin reduces exposure to mosquito bites. Repellent adds protection on exposed areas.",
    (CDC_BITES, WHO),
)
NET = Recommendation(
    "Protect your sleeping area",
    "Use screened accommodation when available. In unscreened sleeping areas, hang and tuck in an "
    "insecticide-treated net and check it for holes.",
    "A correctly fitted net provides a protective barrier while you sleep.", (CDC_BITES, WHO),
)
FOREST = Recommendation(
    "Prepare for forest and plantation activities",
    "Pack repellent and protective clothing and apply bite protection before going outdoors. "
    "If staying overnight in an unscreened area, also arrange a treated net.",
    "Studies in Sabah linked forest use, plantation work and sleeping outdoors with markers of exposure or "
    "symptomatic knowlesi malaria.", (GRIGG, FORNACE, KKM),
)
TRAVEL = Recommendation(
    "Check malaria guidance for your itinerary",
    "Before travelling, check destination-specific guidance and ask a travel health professional about prevention "
    "appropriate to your route and activities.",
    "Transmission varies between areas, including within Malaysia. A professional can consider your health history "
    "and itinerary.", (CDC_TRAVEL, WHO),
)
SYMPTOMS = Recommendation(
    "Recognise symptoms and seek assessment",
    "If fever develops after possible exposure, seek prompt medical assessment and tell the clinician where and "
    "when you travelled or spent time outdoors.",
    "Fever, chills and headache can occur with malaria and other illnesses. Early testing and care matter.", (WHO, KKM),
)
ALL_RECOMMENDATIONS = (REPELLENT, CLOTHING, NET, FOREST, TRAVEL, SYMPTOMS)


def recommend(assessment: Assessment | None = None) -> tuple[Recommendation, ...]:
    if assessment is None:
        return ALL_RECOMMENDATIONS
    answer: Answers = assessment.answers
    outings = answer.forest_or_rural or answer.hiking_or_camping or bool(answer.work)
    overnight = answer.sleeping_outside or answer.hiking_or_camping
    items = []
    if answer.fever or answer.chills or answer.headache:
        items.append(SYMPTOMS)
    if answer.repellent != "Always" and (assessment.findings or answer.repellent in {"Sometimes", "Never"}):
        items.append(REPELLENT)
    if answer.protective_clothing != "Always" and (
        outings or answer.dusk_or_night or answer.sleeping_outside or answer.protective_clothing in {"Sometimes", "Never"}
    ):
        items.append(CLOTHING)
    if answer.bed_net != "Always" and (overnight or answer.bed_net in {"Sometimes", "Never"}):
        items.append(NET)
    if outings or answer.sleeping_outside:
        items.append(FOREST)
    if answer.international_travel or answer.visited_states:
        items.append(TRAVEL)
    if SYMPTOMS not in items:
        items.append(SYMPTOMS)
    return tuple(items)
