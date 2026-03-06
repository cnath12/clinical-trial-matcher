"""
Prompt evaluation tests for the ranking pipeline.
Tests that ranking correctly orders trials by relevance to patient profile.

    pytest tests/test_ranking.py -v -s

Requires ANTHROPIC_API_KEY in .env
"""

import pytest
import os
from app.models.schemas import PatientData, TrialMatch
from app.services.ranking import rank_trials

pytestmark = pytest.mark.skipif(
    not os.environ.get("ANTHROPIC_API_KEY", ""),
    reason="ANTHROPIC_API_KEY not set — skipping LLM tests",
)
pytestmark = [pytest.mark.slow, pytestmark]

_RANKING_CACHE: dict[str, list[TrialMatch]] = {}


def _make_trial(nct_id, title, conditions, interventions, phase="PHASE2", locations=None):
    return TrialMatch(
        nct_id=nct_id,
        title=title,
        status="RECRUITING",
        phase=phase,
        conditions=conditions,
        interventions=interventions,
        brief_summary=f"Study: {title}",
        eligibility_criteria="Adults 18+",
        sponsor="Test Sponsor",
        enrollment=100,
        locations=locations or [{"city": "San Francisco", "state": "California", "country": "United States"}],
        url=f"https://clinicaltrials.gov/study/{nct_id}",
        min_age="18 Years",
        max_age="75 Years",
        sex="ALL",
    )


@pytest.fixture
def egfr_patient():
    return PatientData(
        age=54,
        sex="FEMALE",
        primary_condition="Non-Small Cell Lung Cancer Adenocarcinoma",
        conditions=["NSCLC Adenocarcinoma"],
        stage="Stage IIIA",
        biomarkers=["EGFR exon 19 deletion", "PD-L1 expression 60%"],
        proposed_interventions=["osimertinib", "carboplatin", "pemetrexed"],
        intervention_types=["DRUG"],
        location="San Francisco",
        ecog_status=1,
        age_group="adult",
    )


@pytest.fixture
def test_trials():
    """A diverse set of trials that should be ranked in a specific order."""
    return [
        # Should rank HIGH — exact match
        _make_trial(
            "NCT_EGFR_EXACT",
            "Osimertinib Plus Chemo in EGFR Exon 19 Deletion NSCLC Stage III",
            ["EGFR-mutated Non-Small Cell Lung Cancer"],
            ["DRUG: Osimertinib", "DRUG: Carboplatin", "DRUG: Pemetrexed"],
        ),
        # Should rank HIGH — right mutation, different drug
        _make_trial(
            "NCT_EGFR_OTHER",
            "Novel EGFR Inhibitor in EGFR-Mutated NSCLC",
            ["EGFR-mutated NSCLC"],
            ["DRUG: Lazertinib"],
        ),
        # Should rank LOW — wrong mutation
        _make_trial(
            "NCT_KRAS",
            "Sotorasib in KRAS G12C Mutated NSCLC",
            ["KRAS-mutated Non-Small Cell Lung Cancer"],
            ["DRUG: Sotorasib"],
        ),
        # Should rank LOW — wrong mutation
        _make_trial(
            "NCT_ALK",
            "Alectinib in ALK-Rearranged NSCLC",
            ["ALK-positive Non-Small Cell Lung Cancer"],
            ["DRUG: Alectinib"],
        ),
        # Should rank MEDIUM — right cancer, generic approach
        _make_trial(
            "NCT_NSCLC_GENERIC",
            "Pembrolizumab Plus Chemo in Advanced NSCLC",
            ["Non-Small Cell Lung Cancer"],
            ["DRUG: Pembrolizumab", "DRUG: Carboplatin"],
        ),
        # Should rank LOW — observational/biobank
        _make_trial(
            "NCT_BIOBANK",
            "National Cancer Moonshot Biobank Specimen Collection",
            ["Lung Cancer", "Breast Cancer", "Colon Cancer"],
            ["PROCEDURE: Biospecimen Collection"],
            phase="NA",
        ),
        # Should rank LOW — completely different cancer
        _make_trial(
            "NCT_PROSTATE",
            "Enzalutamide in Metastatic Castration-Resistant Prostate Cancer",
            ["Prostate Cancer"],
            ["DRUG: Enzalutamide"],
        ),
        # Should rank MEDIUM-LOW — generic basket trial
        _make_trial(
            "NCT_BASKET",
            "Phase 1 Study of Novel Agent in Advanced Solid Tumors",
            ["Advanced Solid Tumors"],
            ["DRUG: XYZ-001"],
            phase="PHASE1",
        ),
    ]


class TestRankingOrder:
    """Test that ranking produces the correct relative ordering."""

    @pytest.fixture(autouse=True)
    async def run_ranking(self, egfr_patient, test_trials):
        cache_key = "egfr_patient_default_trials"
        if cache_key not in _RANKING_CACHE:
            _RANKING_CACHE[cache_key] = await rank_trials(egfr_patient, test_trials)
        self.trials = _RANKING_CACHE[cache_key]
        self.scores = {t.nct_id: t.relevance_score for t in self.trials}

    async def test_egfr_exact_match_scores_highest(self):
        assert self.scores["NCT_EGFR_EXACT"] >= 75

    async def test_egfr_other_drug_scores_high(self):
        assert self.scores["NCT_EGFR_OTHER"] >= 60

    async def test_kras_trial_scores_low(self):
        """KRAS trial MUST score low for an EGFR patient."""
        assert self.scores["NCT_KRAS"] <= 25

    async def test_alk_trial_scores_low(self):
        assert self.scores["NCT_ALK"] <= 25

    async def test_egfr_beats_kras(self):
        """EGFR trials must rank above wrong-mutation trials."""
        assert self.scores["NCT_EGFR_EXACT"] > self.scores["NCT_KRAS"]
        assert self.scores["NCT_EGFR_OTHER"] > self.scores["NCT_KRAS"]

    async def test_egfr_beats_generic_basket(self):
        assert self.scores["NCT_EGFR_EXACT"] > self.scores["NCT_BASKET"]

    async def test_nsclc_generic_beats_wrong_cancer(self):
        """Generic NSCLC trial should beat a prostate cancer trial."""
        assert self.scores["NCT_NSCLC_GENERIC"] > self.scores["NCT_PROSTATE"]

    async def test_prostate_trial_scores_very_low(self):
        assert self.scores["NCT_PROSTATE"] <= 15

    async def test_biobank_scores_low(self):
        assert self.scores["NCT_BIOBANK"] <= 30

    async def test_all_trials_have_scores(self):
        for t in self.trials:
            assert t.relevance_score is not None
            assert 0 <= t.relevance_score <= 100

    async def test_all_trials_have_rationale(self):
        for t in self.trials:
            assert t.relevance_rationale
            assert len(t.relevance_rationale) > 10

    async def test_results_sorted_descending(self):
        scores = [t.relevance_score for t in self.trials]
        assert scores == sorted(scores, reverse=True)
