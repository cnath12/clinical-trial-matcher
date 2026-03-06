"""
Fast unit tests for deterministic ranking guardrails.
No API calls - runs in <1s.

    pytest tests/test_ranking_guardrails.py -v
"""

from app.models.schemas import PatientData, TrialMatch
from app.services.ranking import _apply_guardrail_penalties, _extract_patient_markers


def _patient(markers: list[str], **kwargs) -> PatientData:
    defaults = dict(
        age=54,
        sex="FEMALE",
        primary_condition="Cancer",
        biomarkers=markers,
        prior_treatments=[],
        location="San Francisco",
    )
    defaults.update(kwargs)
    return PatientData(**defaults)


def _trial(
    score: float,
    title: str,
    eligibility: str = "",
    summary: str = "",
    conditions: list[str] | None = None,
    interventions: list[str] | None = None,
) -> TrialMatch:
    return TrialMatch(
        nct_id="NCT_TEST",
        title=title,
        status="RECRUITING",
        brief_summary=summary,
        eligibility_criteria=eligibility,
        conditions=conditions or [],
        interventions=interventions or [],
        relevance_score=score,
        locations=[],
    )


# -------------------------------------------------------------------
# _extract_patient_markers
# -------------------------------------------------------------------

class TestExtractPatientMarkers:
    def test_extracts_egfr(self):
        assert "egfr" in _extract_patient_markers(_patient(["EGFR exon 19 deletion"]))

    def test_extracts_kras(self):
        assert "kras" in _extract_patient_markers(_patient(["KRAS G12C mutation"]))

    def test_extracts_alk_plus_token(self):
        assert "alk" in _extract_patient_markers(_patient(["ALK+ rearrangement"]))

    def test_normalizes_her2_to_erbb2(self):
        assert "erbb2" in _extract_patient_markers(_patient(["HER2 positive disease"]))

    def test_extracts_multiple(self):
        markers = _extract_patient_markers(_patient(["EGFR exon 19 deletion", "MET amplification"]))
        assert markers == {"egfr", "met"}

    def test_ignores_non_driver_markers(self):
        markers = _extract_patient_markers(_patient(["PD-L1 expression 60%"]))
        assert len(markers) == 0

    def test_empty_biomarkers(self):
        assert _extract_patient_markers(_patient([])) == set()


# -------------------------------------------------------------------
# Rule 1: explicit exclusion of patient's marker
# -------------------------------------------------------------------

class TestExclusionGuardrail:
    def test_egfr_patient_excluded_by_trial(self):
        patient = _patient(["EGFR exon 19 deletion"])
        trial = _trial(70, "Pembrolizumab in NSCLC", eligibility="Excludes EGFR or ALK mutations.")
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score == 15

    def test_alk_patient_excluded_by_trial(self):
        patient = _patient(["ALK rearrangement"])
        trial = _trial(65, "IO trial", eligibility="Excluding patients with ALK-positive tumors.")
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score == 15

    def test_braf_patient_excluded_by_trial(self):
        patient = _patient(["BRAF V600E mutation"])
        trial = _trial(60, "MEK trial", eligibility="Exclusion criteria: BRAF mutant tumors.")
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score == 15

    def test_no_penalty_when_exclusion_does_not_match_patient(self):
        patient = _patient(["EGFR exon 19 deletion"])
        trial = _trial(70, "Trial excluding ALK", eligibility="Excludes ALK-positive patients.")
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score == 70


# -------------------------------------------------------------------
# Rule 2: trial targets wrong mutation
# -------------------------------------------------------------------

class TestWrongMutationGuardrail:
    def test_kras_trial_for_egfr_patient(self):
        patient = _patient(["EGFR exon 19 deletion"])
        trial = _trial(55, "Sotorasib in KRAS G12C NSCLC", conditions=["KRAS-mutated NSCLC"])
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score == 20

    def test_egfr_trial_for_kras_patient(self):
        patient = _patient(["KRAS G12C mutation"])
        trial = _trial(50, "Osimertinib in EGFR-mutated NSCLC", conditions=["EGFR NSCLC"])
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score == 20

    def test_alk_trial_for_egfr_patient(self):
        patient = _patient(["EGFR exon 19 deletion"])
        trial = _trial(60, "Alectinib in ALK-positive NSCLC", conditions=["ALK NSCLC"])
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score == 20

    def test_no_penalty_when_trial_mentions_patient_marker(self):
        patient = _patient(["EGFR exon 19 deletion"])
        trial = _trial(80, "Novel EGFR inhibitor for EGFR-mutated NSCLC")
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score == 80

    def test_no_penalty_for_generic_trial(self):
        patient = _patient(["EGFR exon 19 deletion"])
        trial = _trial(50, "Phase 1 study in advanced solid tumors")
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score == 50

    def test_multi_target_trial_mentioning_patient_marker(self):
        patient = _patient(["EGFR exon 19 deletion"])
        trial = _trial(75, "EGFR + MET inhibitor combination in NSCLC")
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score == 75

    def test_no_penalty_for_her2_erbb2_alias_overlap(self):
        patient = _patient(["HER2 positive breast cancer"])
        trial = _trial(78, "ERBB2-targeting ADC in metastatic breast cancer")
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score == 78


# -------------------------------------------------------------------
# Edge cases
# -------------------------------------------------------------------

class TestGuardrailEdgeCases:
    def test_none_score_skipped(self):
        patient = _patient(["EGFR exon 19 deletion"])
        trial = _trial(0, "Some trial")
        trial.relevance_score = None
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score is None

    def test_no_biomarkers_skips_all_rules(self):
        patient = _patient([])
        trial = _trial(70, "KRAS trial", conditions=["KRAS NSCLC"])
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score == 70

    def test_score_already_below_cap(self):
        patient = _patient(["EGFR exon 19 deletion"])
        trial = _trial(10, "KRAS G12C study", conditions=["KRAS NSCLC"])
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score == 10

    def test_exclusion_takes_priority_over_wrong_mutation(self):
        patient = _patient(["EGFR exon 19 deletion"])
        trial = _trial(
            80,
            "KRAS trial excluding EGFR",
            eligibility="Excludes EGFR mutations. KRAS G12C required.",
        )
        _apply_guardrail_penalties(patient, trial)
        assert trial.relevance_score == 15
