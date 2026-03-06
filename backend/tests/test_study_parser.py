"""
Unit tests for study response parsing.
These are fast — no API calls. Tests defensive parsing of ClinicalTrials.gov JSON.

    pytest tests/test_study_parser.py -v
"""

import pytest
from app.services.trials import parse_study


class TestParseStudy:
    """Test parsing of ClinicalTrials.gov study JSON into TrialMatch."""

    def test_parses_complete_study(self, mock_ctgov_study):
        trial = parse_study(mock_ctgov_study)
        assert trial.nct_id == "NCT12345678"
        assert trial.title == "Study of Osimertinib Plus Chemo in EGFR-Mutated NSCLC"
        assert trial.status == "RECRUITING"
        assert trial.phase == "PHASE2"
        assert trial.enrollment == 150
        assert trial.sponsor == "Test Pharma Inc."
        assert trial.start_date == "2024-01-15"
        assert trial.primary_completion_date == "2026-06-01"
        assert trial.min_age == "18 Years"
        assert trial.max_age == "75 Years"
        assert trial.sex == "ALL"

    def test_parses_conditions(self, mock_ctgov_study):
        trial = parse_study(mock_ctgov_study)
        assert "Non-Small Cell Lung Cancer" in trial.conditions
        assert "EGFR-mutated NSCLC" in trial.conditions

    def test_parses_interventions_with_type(self, mock_ctgov_study):
        trial = parse_study(mock_ctgov_study)
        assert len(trial.interventions) == 3
        assert any("Osimertinib" in i for i in trial.interventions)
        assert any("DRUG" in i for i in trial.interventions)

    def test_parses_locations(self, mock_ctgov_study):
        trial = parse_study(mock_ctgov_study)
        assert len(trial.locations) == 1
        assert trial.locations[0]["city"] == "San Francisco"
        assert trial.locations[0]["state"] == "California"

    def test_generates_url(self, mock_ctgov_study):
        trial = parse_study(mock_ctgov_study)
        assert trial.url == "https://clinicaltrials.gov/study/NCT12345678"

    def test_parses_brief_summary(self, mock_ctgov_study):
        trial = parse_study(mock_ctgov_study)
        assert "osimertinib" in trial.brief_summary.lower()

    def test_parses_eligibility_criteria(self, mock_ctgov_study):
        trial = parse_study(mock_ctgov_study)
        assert "EGFR mutation" in trial.eligibility_criteria

    def test_handles_missing_fields_gracefully(self, mock_ctgov_study_missing_fields):
        """Study with minimal fields should parse without crashing."""
        trial = parse_study(mock_ctgov_study_missing_fields)
        assert trial.nct_id == "NCT00000001"
        assert trial.title == "Minimal Study Record"
        assert trial.status == "RECRUITING"
        assert trial.phase is None
        assert trial.enrollment is None
        assert trial.sponsor is None
        assert trial.conditions == []
        assert trial.interventions == []
        assert trial.locations == []
        assert trial.brief_summary == ""

    def test_handles_empty_protocol_section(self):
        trial = parse_study({"protocolSection": {}, "hasResults": False})
        assert trial.nct_id == ""
        assert trial.title == "No title"
        assert trial.status == "UNKNOWN"

    def test_handles_completely_empty_study(self):
        trial = parse_study({})
        assert trial.nct_id == ""
        assert trial.status == "UNKNOWN"

    def test_locations_capped_at_five(self):
        """Should only return first 5 locations even if more exist."""
        locations = [
            {"facility": f"Hospital {i}", "city": f"City {i}", "state": "CA", "country": "US"}
            for i in range(10)
        ]
        study = {
            "protocolSection": {
                "identificationModule": {"nctId": "NCT00000002", "briefTitle": "Test"},
                "statusModule": {"overallStatus": "RECRUITING"},
                "contactsLocationsModule": {"locations": locations},
            }
        }
        trial = parse_study(study)
        assert len(trial.locations) == 5

    def test_multi_phase_joined(self):
        study = {
            "protocolSection": {
                "identificationModule": {"nctId": "NCT00000003", "briefTitle": "Test"},
                "statusModule": {"overallStatus": "RECRUITING"},
                "designModule": {"phases": ["PHASE1", "PHASE2"]},
            }
        }
        trial = parse_study(study)
        assert trial.phase == "PHASE1, PHASE2"
