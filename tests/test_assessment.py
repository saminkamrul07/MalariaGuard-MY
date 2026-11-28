from src.exposure_assessment import Answers, FEVER_EXPOSURE, FEVER_UNCLEAR, assess
from src.prevention import CLOTHING, FOREST, NET, REPELLENT, SYMPTOMS, TRAVEL, recommend


def test_no_reported_exposure():
    outcome = assess(Answers())
    assert not outcome.urgent
    assert not outcome.findings
    assert recommend(outcome) == (SYMPTOMS,)


def test_multiple_exposures_receive_relevant_actions():
    outcome = assess(Answers(
        residence="Sabah", visited_states=("Sarawak",), international_travel=True,
        work=("Plantation", "Agriculture"), hiking_or_camping=True, dusk_or_night=True,
        sleeping_outside=True, repellent="Sometimes", protective_clothing="Never", bed_net="Never"
    ))
    assert len(outcome.findings) == 6
    assert set(recommend(outcome)) == {REPELLENT, CLOTHING, NET, FOREST, TRAVEL, SYMPTOMS}


def test_fever_after_exposure_requires_prompt_assessment():
    for answers in (Answers(fever=True, forest_or_rural=True), Answers(fever=True, visited_states=("Kedah",))):
        result = assess(answers)
        assert result.urgent
        assert result.clinical_message == FEVER_EXPOSURE
        assert "today" in result.clinical_message
        assert recommend(result)[0] == SYMPTOMS


def test_fever_with_no_reported_exposure_never_clears_patient():
    result = assess(Answers(fever=True))
    assert result.urgent
    assert result.clinical_message == FEVER_UNCLEAR


def test_recommendations_include_action_rationale_source_and_respect_existing_protection():
    for item in recommend():
        assert item.action and item.rationale
        assert all(source.url.startswith("https://") for source in item.sources)
    outcomes = recommend(assess(Answers(
        repellent="Always", protective_clothing="Always", bed_net="Always", sleeping_outside=True
    )))
    assert not {REPELLENT, CLOTHING, NET}.intersection(outcomes)
