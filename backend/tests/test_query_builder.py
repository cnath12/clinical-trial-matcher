"""
Unit tests for the ClinicalTrials.gov query builder.
These are fast — no API calls. Run on every commit.

    pytest tests/test_query_builder.py -v
"""

import pytest
from app.services.trials import build_query_params, build_broadened_params, _normalize_condition


class TestNormalizeCondition:
    def test_strips_adenocarcinoma_suffix(self):
        value = _normalize_condition("Non-Small Cell Lung Cancer Adenocarcinoma")
        assert value == "Non-Small Cell Lung Cancer"

    def test_preserves_non_matching_condition(self):
        assert _normalize_condition("Melanoma") == "Melanoma"

    def test_preserves_abbreviation(self):
        assert _normalize_condition("NSCLC") == "NSCLC"


class TestBuildQueryParams:
    """Test that extracted patient data maps correctly to API parameters."""

    def test_condition_from_primary(self, mock_patient_lung_egfr):
        params = build_query_params(mock_patient_lung_egfr)
        assert "query.cond" in params
        assert "lung" in params["query.cond"].lower()
        assert "adenocarcinoma" not in params["query.cond"].lower()

    def test_condition_falls_back_to_conditions_list(self, mock_patient_minimal):
        mock_patient_minimal.primary_condition = None
        mock_patient_minimal.conditions = ["breast cancer"]
        params = build_query_params(mock_patient_minimal)
        assert params.get("query.cond") == "breast cancer"

    def test_biomarker_in_query_term(self, mock_patient_lung_egfr):
        params = build_query_params(mock_patient_lung_egfr)
        assert "query.term" in params
        assert "EGFR" in params["query.term"]
        assert params["query.term"] == "EGFR"

    def test_pdl1_excluded_from_query_term(self, mock_patient_lung_egfr):
        """PD-L1 is too broad for condition search — should be excluded."""
        params = build_query_params(mock_patient_lung_egfr)
        query_term = params.get("query.term", "")
        assert "PD-L1" not in query_term
        assert "PDL1" not in query_term

    def test_noise_tokens_excluded_from_query_term(self):
        from app.models.schemas import PatientData

        patient = PatientData(
            primary_condition="Non-Small Cell Lung Cancer",
            biomarkers=[
                "EGFR exon 19 deletion",
                "T790M resistance mutation",
                "PD-L1 expression 45%",
            ],
        )
        params = build_query_params(patient)
        query_term = params.get("query.term", "")
        assert query_term == "EGFR OR T790M"
        assert "RESISTANCE" not in query_term
        assert "POST-OSIMERTINIB" not in query_term

    def test_no_biomarkers_no_query_term(self, mock_patient_minimal):
        params = build_query_params(mock_patient_minimal)
        assert "query.term" not in params

    def test_sort_uses_relevance_when_query_term_present(self, mock_patient_lung_egfr):
        params = build_query_params(mock_patient_lung_egfr)
        assert params["sort"] == "@relevance"

    def test_sort_uses_recency_without_query_term(self, mock_patient_minimal):
        params = build_query_params(mock_patient_minimal)
        assert params["sort"] == "LastUpdatePostDate:desc"

    def test_intervention_search_includes_drugs(self, mock_patient_lung_egfr):
        params = build_query_params(mock_patient_lung_egfr)
        assert "query.intr" in params
        intr = params["query.intr"].lower()
        assert "osimertinib" in intr

    def test_diagnostic_procedures_filtered_from_interventions(self):
        """Brain MRI, CBC, etc. must never appear in query.intr."""
        from app.models.schemas import PatientData

        patient = PatientData(
            primary_condition="lung cancer",
            proposed_interventions=[
                "osimertinib",
                "brain MRI",
                "CBC",
                "comprehensive metabolic panel",
                "clinical trials",
            ],
            intervention_types=["DRUG"],
        )
        params = build_query_params(patient)
        intr = params.get("query.intr", "").lower()
        assert "osimertinib" in intr
        assert "mri" not in intr
        assert "cbc" not in intr
        assert "metabolic" not in intr
        assert "clinical trials" not in intr

    def test_intervention_capped_at_three(self):
        from app.models.schemas import PatientData

        patient = PatientData(
            primary_condition="cancer",
            proposed_interventions=["drug1", "drug2", "drug3", "drug4", "drug5"],
            intervention_types=["DRUG"],
        )
        params = build_query_params(patient)
        # Should have at most 3 terms joined by OR
        or_count = params.get("query.intr", "").count(" OR ")
        assert or_count <= 2  # 3 terms = 2 ORs

    def test_only_recruiting_statuses(self, mock_patient_lung_egfr):
        params = build_query_params(mock_patient_lung_egfr)
        statuses = params["filter.overallStatus"]
        assert "RECRUITING" in statuses
        assert "NOT_YET_RECRUITING" in statuses
        assert "COMPLETED" not in statuses
        assert "TERMINATED" not in statuses

    def test_age_group_adult(self, mock_patient_lung_egfr):
        params = build_query_params(mock_patient_lung_egfr)
        assert "aggFilters" in params
        assert "ages:adult" in params["aggFilters"]

    def test_age_group_child(self, mock_patient_pediatric):
        params = build_query_params(mock_patient_pediatric)
        assert "ages:child" in params["aggFilters"]

    def test_age_group_older_adult(self):
        from app.models.schemas import PatientData

        patient = PatientData(
            age=72, primary_condition="cancer", age_group="older"
        )
        params = build_query_params(patient)
        assert "ages:older" in params["aggFilters"]

    def test_age_group_inferred_from_age(self):
        from app.models.schemas import PatientData

        patient = PatientData(age=70, primary_condition="cancer", age_group=None)
        params = build_query_params(patient)
        assert "ages:older" in params["aggFilters"]

    def test_sex_filter_female(self, mock_patient_lung_egfr):
        params = build_query_params(mock_patient_lung_egfr)
        assert "sex:f" in params["aggFilters"]

    def test_sex_filter_male(self, mock_patient_pediatric):
        params = build_query_params(mock_patient_pediatric)
        assert "sex:m" in params["aggFilters"]

    def test_no_sex_filter_when_none(self, mock_patient_minimal):
        params = build_query_params(mock_patient_minimal)
        agg = params.get("aggFilters", "")
        assert "sex:" not in agg

    def test_study_type_interventional(self, mock_patient_lung_egfr):
        params = build_query_params(mock_patient_lung_egfr)
        assert "studyType:int" in params["aggFilters"]

    def test_location_search(self, mock_patient_lung_egfr):
        params = build_query_params(mock_patient_lung_egfr)
        assert params.get("query.locn") == "San Francisco"

    def test_no_location_when_none(self, mock_patient_minimal):
        params = build_query_params(mock_patient_minimal)
        assert "query.locn" not in params

    def test_page_size_reasonable(self, mock_patient_lung_egfr):
        params = build_query_params(mock_patient_lung_egfr)
        assert int(params["pageSize"]) <= 50

    def test_json_format(self, mock_patient_lung_egfr):
        params = build_query_params(mock_patient_lung_egfr)
        assert params["format"] == "json"


class TestBuildBroadenedParams:
    """Test progressive query broadening."""

    def test_attempt_1_removes_intervention(self, mock_patient_lung_egfr):
        params = build_broadened_params(mock_patient_lung_egfr, 1)
        assert "query.intr" not in params
        # But condition and biomarker should remain
        assert "query.cond" in params
        assert "query.term" in params

    def test_attempt_2_removes_location_and_sex(self, mock_patient_lung_egfr):
        params = build_broadened_params(mock_patient_lung_egfr, 2)
        assert "query.locn" not in params
        # aggFilters should be simplified
        agg = params.get("aggFilters", "")
        assert "sex:" not in agg or "ages:" in agg

    def test_attempt_3_condition_only(self, mock_patient_lung_egfr):
        params = build_broadened_params(mock_patient_lung_egfr, 3)
        assert "query.cond" in params
        assert "query.intr" not in params
        assert "query.term" not in params
        assert "aggFilters" not in params

    def test_attempt_4_returns_none(self, mock_patient_lung_egfr):
        result = build_broadened_params(mock_patient_lung_egfr, 4)
        assert result is None

    def test_broadening_always_keeps_condition(self, mock_patient_lung_egfr):
        for attempt in range(1, 4):
            params = build_broadened_params(mock_patient_lung_egfr, attempt)
            assert "query.cond" in params
