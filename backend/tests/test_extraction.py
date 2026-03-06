"""
Prompt evaluation tests for the extraction pipeline.
These hit the Anthropic API — slow and cost money. Run selectively.

    pytest tests/test_extraction.py -v -s
    pytest tests/test_extraction.py -v -s -k "lung_egfr"  # single test

Requires ANTHROPIC_API_KEY in .env
"""

import pytest
import os
from tests.conftest import (
    TRANSCRIPT_LUNG_EGFR,
    TRANSCRIPT_BREAST_HER2,
    TRANSCRIPT_VAGUE,
    TRANSCRIPT_PEDIATRIC,
)

# Skip all tests in this file if no API key
pytestmark = pytest.mark.skipif(
    not os.environ.get("ANTHROPIC_API_KEY", ""),
    reason="ANTHROPIC_API_KEY not set — skipping LLM tests",
)
pytestmark = [pytest.mark.slow, pytestmark]

_EXTRACTION_CACHE: dict[str, object] = {}


async def _get_cached_patient(cache_key: str, transcript: str):
    from app.services.extraction import extract_patient_data

    if cache_key not in _EXTRACTION_CACHE:
        _EXTRACTION_CACHE[cache_key] = await extract_patient_data(transcript)
    return _EXTRACTION_CACHE[cache_key]


def _check_contains(value: str, targets: list[str], label: str):
    """Assert value contains at least one target (case-insensitive)."""
    lower = value.lower()
    matches = [t for t in targets if t.lower() in lower]
    assert matches, f"{label}: '{value}' does not contain any of {targets}"


def _check_not_contains(values: list[str], banned: list[str], label: str):
    """Assert none of the values match banned items (case-insensitive)."""
    lower_values = [v.lower().strip() for v in values]
    for b in banned:
        assert b.lower() not in lower_values, (
            f"{label}: found banned item '{b}' in {values}"
        )


def _check_list_contains_any(items: list[str], targets: list[str], label: str):
    """Assert at least one item in the list contains one of the target substrings."""
    for item in items:
        for target in targets:
            if target.lower() in item.lower():
                return
    pytest.fail(f"{label}: none of {items} contain any of {targets}")


class TestExtractionLungEGFR:
    """Evaluate extraction quality on the lung EGFR transcript."""

    @pytest.fixture(autouse=True)
    async def extract(self, expected_lung_egfr):
        self.patient = await _get_cached_patient("lung_egfr", TRANSCRIPT_LUNG_EGFR)
        self.expected = expected_lung_egfr

    async def test_age(self):
        assert self.patient.age == 54

    async def test_sex(self):
        assert self.patient.sex == "FEMALE"

    async def test_ecog(self):
        assert self.patient.ecog_status == 1

    async def test_age_group(self):
        assert self.patient.age_group == "adult"

    async def test_primary_condition_specificity(self):
        """Primary condition must mention both 'lung' and 'adenocarcinoma'."""
        pc = self.patient.primary_condition
        assert pc is not None
        for term in self.expected["primary_condition_contains"]:
            assert term.lower() in pc.lower(), (
                f"Primary condition '{pc}' missing '{term}'"
            )

    async def test_stage(self):
        assert self.patient.stage is not None
        assert "III" in self.patient.stage

    async def test_biomarker_egfr(self):
        """EGFR must be extracted as a biomarker."""
        _check_list_contains_any(
            self.patient.biomarkers,
            ["EGFR"],
            "biomarkers",
        )

    async def test_biomarker_pdl1(self):
        """PD-L1 must be extracted as a biomarker."""
        _check_list_contains_any(
            self.patient.biomarkers,
            ["PD-L1", "PDL1"],
            "biomarkers",
        )

    async def test_proposed_interventions_include_osimertinib(self):
        _check_list_contains_any(
            self.patient.proposed_interventions,
            ["osimertinib"],
            "proposed_interventions",
        )

    async def test_proposed_interventions_include_chemo(self):
        _check_list_contains_any(
            self.patient.proposed_interventions,
            ["carboplatin", "pemetrexed"],
            "proposed_interventions",
        )

    async def test_no_diagnostics_in_proposed_interventions(self):
        """Brain MRI, CBC, metabolic panel must NOT be in proposed_interventions."""
        _check_not_contains(
            self.patient.proposed_interventions,
            self.expected["proposed_must_not_include"],
            "proposed_interventions",
        )

    async def test_location(self):
        assert self.patient.location is not None
        assert "san francisco" in self.patient.location.lower()

    async def test_comorbidities(self):
        _check_list_contains_any(
            self.patient.comorbidities,
            ["diabetes", "hypertension"],
            "comorbidities",
        )

    async def test_allergies(self):
        _check_list_contains_any(
            self.patient.allergies,
            ["penicillin"],
            "allergies",
        )

    async def test_current_medications(self):
        _check_list_contains_any(
            self.patient.current_medications,
            ["metformin"],
            "current_medications",
        )
        _check_list_contains_any(
            self.patient.current_medications,
            ["lisinopril"],
            "current_medications",
        )

    async def test_summary_not_empty(self):
        assert self.patient.summary
        assert len(self.patient.summary) > 20


class TestExtractionBreastHER2:
    """Evaluate extraction on a different cancer type."""

    @pytest.fixture(autouse=True)
    async def extract(self, expected_breast_her2):
        self.patient = await _get_cached_patient("breast_her2", TRANSCRIPT_BREAST_HER2)
        self.expected = expected_breast_her2

    async def test_age(self):
        assert self.patient.age == 38

    async def test_sex(self):
        assert self.patient.sex == "FEMALE"

    async def test_primary_condition(self):
        assert self.patient.primary_condition is not None
        assert "breast" in self.patient.primary_condition.lower()

    async def test_biomarker_her2(self):
        _check_list_contains_any(
            self.patient.biomarkers, ["HER2"], "biomarkers"
        )

    async def test_stage(self):
        assert self.patient.stage is not None
        assert "II" in self.patient.stage

    async def test_location(self):
        assert self.patient.location is not None
        assert "boston" in self.patient.location.lower()

    async def test_proposed_includes_trastuzumab(self):
        _check_list_contains_any(
            self.patient.proposed_interventions,
            ["trastuzumab"],
            "proposed_interventions",
        )


class TestExtractionVagueTranscript:
    """Test extraction on a transcript with almost no useful clinical data."""

    @pytest.fixture(autouse=True)
    async def extract(self):
        self.patient = await _get_cached_patient("vague", TRANSCRIPT_VAGUE)

    async def test_no_hallucinated_condition(self):
        """Should NOT hallucinate a specific diagnosis from vague symptoms."""
        if self.patient.primary_condition:
            # Should be vague/uncertain, not a specific cancer type
            pc = self.patient.primary_condition.lower()
            assert "lung cancer" not in pc or "suspected" in pc or "possible" in pc

    async def test_no_hallucinated_biomarkers(self):
        assert len(self.patient.biomarkers) == 0

    async def test_no_hallucinated_interventions(self):
        # Might include chest X-ray or bloodwork, but nothing specific
        for intv in self.patient.proposed_interventions:
            assert intv.lower() not in [
                "osimertinib", "carboplatin", "trastuzumab", "pembrolizumab"
            ]

    async def test_no_hallucinated_stage(self):
        assert self.patient.stage is None


class TestExtractionPediatric:
    """Test extraction on a pediatric case."""

    @pytest.fixture(autouse=True)
    async def extract(self, expected_pediatric):
        self.patient = await _get_cached_patient("pediatric", TRANSCRIPT_PEDIATRIC)
        self.expected = expected_pediatric

    async def test_age(self):
        assert self.patient.age == 7

    async def test_sex(self):
        # Sex is not explicitly stated in the pediatric transcript; None is acceptable.
        assert self.patient.sex in (None, "MALE")

    async def test_age_group(self):
        assert self.patient.age_group == "child"

    async def test_primary_condition(self):
        assert self.patient.primary_condition is not None
        assert "leukemia" in self.patient.primary_condition.lower()

    async def test_biomarker_bcr_abl(self):
        _check_list_contains_any(
            self.patient.biomarkers,
            ["BCR-ABL", "Philadelphia", "Ph+"],
            "biomarkers",
        )

    async def test_location(self):
        assert self.patient.location is not None
        assert "philadelphia" in self.patient.location.lower()

    async def test_comorbidity_asthma(self):
        _check_list_contains_any(
            self.patient.comorbidities, ["asthma"], "comorbidities"
        )
