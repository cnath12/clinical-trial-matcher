"""
Unit tests for Pydantic model validation.

    pytest tests/test_schemas.py -v
"""

import pytest
from pydantic import ValidationError
from app.models.schemas import PatientData, TrialMatch, AnalyzeRequest, AnalyzeResponse


class TestPatientData:

    def test_minimal_valid(self):
        p = PatientData()
        assert p.age is None
        assert p.conditions == []
        assert p.biomarkers == []

    def test_full_valid(self):
        p = PatientData(
            age=54,
            sex="FEMALE",
            conditions=["NSCLC"],
            primary_condition="NSCLC",
            stage="Stage IIIA",
            biomarkers=["EGFR exon 19 deletion"],
            current_medications=["metformin"],
            proposed_interventions=["osimertinib"],
            intervention_types=["DRUG"],
            location="San Francisco",
            comorbidities=["Diabetes"],
            allergies=["penicillin"],
            ecog_status=1,
            age_group="adult",
            summary="Patient with NSCLC.",
        )
        assert p.age == 54
        assert len(p.biomarkers) == 1

    def test_defaults_to_empty_lists(self):
        p = PatientData(primary_condition="cancer")
        assert p.conditions == []
        assert p.biomarkers == []
        assert p.proposed_interventions == []
        assert p.comorbidities == []

    def test_none_fields_allowed(self):
        p = PatientData(
            age=None, sex=None, stage=None, ecog_status=None
        )
        assert p.age is None


class TestTrialMatch:

    def test_minimal_valid(self):
        t = TrialMatch(nct_id="NCT12345678", title="Test", status="RECRUITING")
        assert t.nct_id == "NCT12345678"
        assert t.conditions == []
        assert t.relevance_score is None

    def test_with_relevance(self):
        t = TrialMatch(
            nct_id="NCT12345678",
            title="Test",
            status="RECRUITING",
            relevance_score=85.0,
            relevance_rationale="Strong match",
        )
        assert t.relevance_score == 85.0


class TestAnalyzeRequest:

    def test_valid(self):
        r = AnalyzeRequest(transcript="This is a valid transcript with enough characters.")
        assert r.transcript

    def test_missing_transcript_raises(self):
        with pytest.raises(ValidationError):
            AnalyzeRequest()


class TestAnalyzeResponse:

    def test_valid_response(self):
        r = AnalyzeResponse(
            patient_data=PatientData(primary_condition="cancer"),
            trials=[],
            query_params_used={"query.cond": "cancer"},
            total_found=0,
        )
        assert r.total_found == 0
        assert r.trials == []
