"""Apply transparent exposure and symptom rules without estimating infection risk."""

from dataclasses import dataclass

from src.references import CDC_TRAVEL, FORNACE, GRIGG, KKM, Reference

EMERGENCY = (
    "Your reported symptoms may indicate a serious medical condition. Seek emergency medical attention immediately. "
    "Do not wait for AI analysis or further questionnaire results."
)

LAB_POSITIVE = (
    "If a qualified laboratory reported a positive malaria result, contact the clinician or laboratory "
    "promptly today to arrange care and follow their instructions."
)

FEVER_EXPOSURE = (
    "Seek prompt professional medical assessment today. Tell the clinician about your fever, recent travel, "
    "and forest, rural or other outdoor exposure. Malaria can become severe and requires clinical testing."
)
FEVER_UNCLEAR = (
    "Seek prompt medical advice for fever. If malaria exposure is possible, seek assessment today "
    "and tell the clinician about recent travel or outdoor activities."
)
SYMPTOMS_EXPOSURE = (
    "Contact a healthcare professional promptly about your symptoms and possible exposure. "
    "If you develop fever, seek assessment today."
)
SYMPTOMS_UNCLEAR = (
    "If symptoms persist or worsen, contact a healthcare professional. If fever follows possible exposure, "
    "seek prompt assessment."
)
NO_SYMPTOMS = "If you develop fever after possible malaria exposure, seek prompt medical assessment."


@dataclass(frozen=True)
class Answers:
    residence: str | None = None
    visited_states: tuple[str, ...] = ()
    international_travel: bool = False
    forest_or_rural: bool = False
    work: tuple[str, ...] = ()
    hiking_or_camping: bool = False
    dusk_or_night: bool = False
    sleeping_outside: bool = False
    repellent: str = "Not applicable"
    protective_clothing: str = "Not applicable"
    bed_net: str = "Not applicable"
    fever: bool = False
    chills: bool = False
    headache: bool = False
    other_symptoms: bool = False
    warning_signs: tuple[str, ...] = ()
    vulnerability: tuple[str, ...] = ()
    reported_positive_lab: bool = False


@dataclass(frozen=True)
class Finding:
    title: str
    detail: str
    source: Reference


@dataclass(frozen=True)
class Assessment:
    answers: Answers
    findings: tuple[Finding, ...]
    clinical_message: str
    urgent: bool


def assess(answers: Answers) -> Assessment:
    work = set(answers.work)
    outdoor_work = work.intersection({"Agriculture", "Forestry", "Other outdoor work"})
    rules = (
        (answers.forest_or_rural or answers.hiking_or_camping, "Forest, rural or recreational exposure",
         "Wooded and rural settings can bring people into contact with mosquitoes that transmit zoonotic malaria.",
         FORNACE),
        ("Plantation" in work, "Plantation work",
         "A Sabah case–control study found an association between plantation work and symptomatic knowlesi malaria.",
         GRIGG),
        (outdoor_work, "Outdoor occupation",
         "Work outdoors can increase opportunities for mosquito bites. Exposure varies by location and activity.",
         KKM),
        (answers.dusk_or_night, "Outdoor activity after dusk",
         "Malaria prevention guidance emphasises bite protection during evening and night-time activity.", KKM),
        (answers.sleeping_outside, "Sleeping outdoors",
         "Sleeping outside was associated with symptomatic knowlesi malaria in a Sabah case–control study.", GRIGG),
        (answers.international_travel, "International travel",
         "Malaria risk varies by destination, itinerary and activity. Review your travel history with a clinician "
         "if symptoms develop.", CDC_TRAVEL),
    )
    findings = tuple(Finding(title, detail, source) for active, title, detail, source in rules if active)
    possible_exposure = bool(findings or answers.visited_states)
    if answers.warning_signs:
        message = EMERGENCY
    elif answers.reported_positive_lab:
        message = LAB_POSITIVE
    elif answers.fever:
        message = FEVER_EXPOSURE if possible_exposure else FEVER_UNCLEAR
    elif answers.chills or answers.headache or answers.other_symptoms:
        message = SYMPTOMS_EXPOSURE if possible_exposure else SYMPTOMS_UNCLEAR
    else:
        message = NO_SYMPTOMS
    return Assessment(answers, findings, message, urgent=bool(answers.fever or answers.warning_signs or answers.reported_positive_lab))
