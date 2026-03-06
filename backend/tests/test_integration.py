"""
Integration tests — tests the ClinicalTrials.gov API contract and FastAPI endpoints.

    pytest tests/test_integration.py -v -s

The CTG API tests don't need an API key.
The endpoint tests need ANTHROPIC_API_KEY for the full pipeline.
"""

import pytest
import httpx
from fastapi.testclient import TestClient
import os
from tests.conftest import TRANSCRIPT_LUNG_EGFR


# ===========================================================================
# ClinicalTrials.gov API contract tests (no API key needed)
# ===========================================================================


@pytest.mark.slow
class TestClinicalTrialsAPI:
    """Verify the ClinicalTrials.gov API v2 contract hasn't changed."""

    BASE_URL = "https://clinicaltrials.gov/api/v2"

    @pytest.mark.asyncio
    async def test_api_is_reachable(self):
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(f"{self.BASE_URL}/version")
            assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_studies_endpoint_returns_json(self):
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{self.BASE_URL}/studies",
                params={
                    "query.cond": "lung cancer",
                    "pageSize": 1,
                    "format": "json",
                },
            )
            assert resp.status_code == 200
            data = resp.json()
            assert "studies" in data

    @pytest.mark.asyncio
    async def test_study_has_expected_structure(self):
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{self.BASE_URL}/studies",
                params={
                    "query.cond": "breast cancer",
                    "filter.overallStatus": "RECRUITING",
                    "pageSize": 1,
                    "format": "json",
                },
            )
            data = resp.json()
            assert len(data["studies"]) > 0
            study = data["studies"][0]

            # Verify expected top-level sections
            assert "protocolSection" in study

            proto = study["protocolSection"]
            assert "identificationModule" in proto
            assert "nctId" in proto["identificationModule"]
            assert "statusModule" in proto
            assert "overallStatus" in proto["statusModule"]

    @pytest.mark.asyncio
    async def test_aggfilters_work(self):
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{self.BASE_URL}/studies",
                params={
                    "query.cond": "diabetes",
                    "aggFilters": "ages:adult,studyType:int",
                    "pageSize": 1,
                    "format": "json",
                },
            )
            assert resp.status_code == 200
            data = resp.json()
            assert "studies" in data

    @pytest.mark.asyncio
    async def test_count_total_returns_count(self):
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{self.BASE_URL}/studies",
                params={
                    "query.cond": "lung cancer",
                    "filter.overallStatus": "RECRUITING",
                    "countTotal": "true",
                    "pageSize": 1,
                    "format": "json",
                },
            )
            data = resp.json()
            assert "totalCount" in data
            assert isinstance(data["totalCount"], int)
            assert data["totalCount"] > 0

    @pytest.mark.asyncio
    async def test_query_term_with_biomarker(self):
        """Verify query.term works for biomarker-style searches."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{self.BASE_URL}/studies",
                params={
                    "query.cond": "Non-Small Cell Lung Cancer",
                    "query.term": "EGFR",
                    "filter.overallStatus": "RECRUITING",
                    "pageSize": 5,
                    "format": "json",
                },
            )
            assert resp.status_code == 200
            data = resp.json()
            assert len(data.get("studies", [])) > 0


# ===========================================================================
# FastAPI endpoint tests
# ===========================================================================


class TestHealthEndpoint:
    """Test the health check endpoint."""

    def test_health(self):
        from app.main import app

        client = TestClient(app)
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


class TestAnalyzeEndpoint:
    """Test the /api/analyze endpoint."""

    def test_rejects_short_transcript(self):
        from app.main import app

        client = TestClient(app)
        resp = client.post("/api/analyze", json={"transcript": "Too short"})
        assert resp.status_code == 400

    def test_rejects_empty_transcript(self):
        from app.main import app

        client = TestClient(app)
        resp = client.post("/api/analyze", json={"transcript": ""})
        assert resp.status_code == 400

    def test_rejects_missing_transcript(self):
        from app.main import app

        client = TestClient(app)
        resp = client.post("/api/analyze", json={})
        assert resp.status_code == 422  # Pydantic validation error

    @pytest.mark.skipif(
        not os.environ.get("ANTHROPIC_API_KEY", ""),
        reason="ANTHROPIC_API_KEY not set",
    )
    @pytest.mark.slow
    def test_full_pipeline_returns_expected_structure(self):
        from app.main import app

        client = TestClient(app)
        resp = client.post(
            "/api/analyze",
            json={"transcript": TRANSCRIPT_LUNG_EGFR},
            timeout=120,
        )
        assert resp.status_code == 200
        data = resp.json()

        # Verify response structure
        assert "patient_data" in data
        assert "trials" in data
        assert "query_params_used" in data
        assert "total_found" in data

        # Verify patient data extracted
        pd = data["patient_data"]
        assert pd["age"] == 54
        assert pd["sex"] == "FEMALE"
        assert pd["primary_condition"] is not None

        # Verify trials returned
        assert len(data["trials"]) > 0
        assert data["total_found"] > 0

        # Verify trial structure
        trial = data["trials"][0]
        assert "nct_id" in trial
        assert "title" in trial
        assert "status" in trial
        assert "url" in trial
