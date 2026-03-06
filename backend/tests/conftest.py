"""
Shared fixtures for all test modules.
"""

from pathlib import Path

import pytest
from dotenv import load_dotenv
from app.models.schemas import PatientData, TrialMatch

# Ensure pytest picks up backend/.env for skipif checks and API-backed tests.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")


# ---------------------------------------------------------------------------
# Sample transcripts with KNOWN expected extractions
# ---------------------------------------------------------------------------

TRANSCRIPT_LUNG_EGFR = """Dr. Martinez: Good morning, Mrs. Chen. You're 54 years old, correct?

Patient: Yes, I turned 54 last month.

Dr. Martinez: The pathology report shows non-small cell lung cancer, specifically adenocarcinoma. The results show you are positive for an EGFR exon 19 deletion mutation. Your PD-L1 expression came back at 60 percent. Based on the imaging and the lymph node involvement, we're classifying this as Stage IIIA. Your ECOG performance status I'd rate at a 1.

Patient: What about my other health issues? I've been managing my type 2 diabetes with metformin, and I take lisinopril for my blood pressure.

Dr. Martinez: Any known drug allergies?

Patient: Just penicillin — I get a rash.

Dr. Martinez: For treatment, I'd like to discuss osimertinib. We might also consider combining it with carboplatin and pemetrexed. We should also get a brain MRI and baseline bloodwork including a comprehensive metabolic panel and CBC.

Patient: We live here in San Francisco, so hopefully there's something nearby."""


TRANSCRIPT_BREAST_HER2 = """Dr. Thompson: Ms. Rodriguez, I have your results. You're 38 years old and we've confirmed invasive ductal carcinoma of the left breast. The tumor is 2.8 cm. Your HER2 testing came back positive — 3+ by immunohistochemistry. Estrogen and progesterone receptors are both negative. We're staging this as Stage IIB with one positive axillary lymph node.

Patient: What treatment do you recommend?

Dr. Thompson: The standard approach would be neoadjuvant chemotherapy with trastuzumab and pertuzumab — the dual HER2-targeted regimen — along with docetaxel and carboplatin. We call this the TCHP regimen. After surgery, you'd continue trastuzumab for a year. There are also some exciting clinical trials for HER2-positive breast cancer right now.

Patient: I live in Boston. Are there trials at Dana-Farber?

Dr. Thompson: Absolutely, Dana-Farber has several active trials for HER2-positive breast cancer."""


TRANSCRIPT_VAGUE = """Doctor: So tell me what's been going on.

Patient: I've been feeling really tired and I've lost about 15 pounds without trying over the past few months. I also have this persistent cough.

Doctor: Have you had any imaging done?

Patient: No, this is my first visit about this.

Doctor: Let's start with some bloodwork and a chest X-ray and go from there. We'll figure out what's going on."""


TRANSCRIPT_PEDIATRIC = """Dr. Wilson: So your son Jake is 7 years old. Based on the bone marrow biopsy, he has B-cell acute lymphoblastic leukemia. The cytogenetics show a Philadelphia chromosome — BCR-ABL positive. His white count at diagnosis was 85,000.

Parent: What does that mean for treatment?

Dr. Wilson: Philadelphia-positive ALL is a high-risk subtype. We'll start with induction chemotherapy — the standard regimen includes vincristine, dexamethasone, and PEG-asparaginase. We'll also add imatinib, a tyrosine kinase inhibitor that targets the BCR-ABL protein. We're at Children's Hospital of Philadelphia, which has several trials for Ph+ ALL.

Parent: He's also been managing his asthma with an albuterol inhaler."""


# ---------------------------------------------------------------------------
# Expected extraction results for each transcript
# ---------------------------------------------------------------------------

@pytest.fixture
def expected_lung_egfr():
    """What we expect the LLM to extract from the lung EGFR transcript."""
    return {
        # MUST be present and correct
        "required": {
            "age": 54,
            "sex": "FEMALE",
            "ecog_status": 1,
            "age_group": "adult",
        },
        # Must contain these substrings (case-insensitive)
        "primary_condition_contains": ["lung", "adenocarcinoma"],
        "primary_condition_not_contains": ["small cell lung cancer"],  # should be NON-small cell
        "biomarkers_must_include": ["EGFR"],
        "biomarkers_must_include_any": ["PD-L1", "PDL1"],
        "stage_contains": "III",
        "location_contains": "san francisco",
        # Proposed interventions: drugs only, no diagnostics
        "proposed_must_include": ["osimertinib"],
        "proposed_should_include_any": ["carboplatin", "pemetrexed"],
        "proposed_must_not_include": [
            "brain mri", "mri", "cbc", "comprehensive metabolic panel",
            "bloodwork", "clinical trials", "baseline bloodwork",
        ],
        # Comorbidities
        "comorbidities_must_include_any": ["diabetes", "hypertension"],
        "allergies_must_include": ["penicillin"],
        # Current meds
        "current_meds_must_include": ["metformin", "lisinopril"],
    }


@pytest.fixture
def expected_breast_her2():
    return {
        "required": {
            "age": 38,
            "sex": "FEMALE",
            "age_group": "adult",
        },
        "primary_condition_contains": ["breast"],
        "biomarkers_must_include": ["HER2"],
        "stage_contains": "II",
        "location_contains": "boston",
        "proposed_must_include": ["trastuzumab"],
        "proposed_should_include_any": ["pertuzumab", "docetaxel", "carboplatin"],
    }


@pytest.fixture
def expected_pediatric():
    return {
        "required": {
            "age": 7,
            "sex": "MALE",
            "age_group": "child",
        },
        "primary_condition_contains": ["leukemia"],
        "biomarkers_must_include_any": ["BCR-ABL", "Philadelphia"],
        "proposed_must_include_any": ["imatinib", "vincristine"],
        "location_contains": "philadelphia",
    }


# ---------------------------------------------------------------------------
# Mock patient data for unit tests (no API calls needed)
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_patient_lung_egfr():
    return PatientData(
        age=54,
        sex="FEMALE",
        conditions=["Non-Small Cell Lung Cancer Adenocarcinoma", "Type 2 Diabetes"],
        primary_condition="Non-Small Cell Lung Cancer Adenocarcinoma",
        stage="Stage IIIA",
        biomarkers=["EGFR exon 19 deletion", "PD-L1 expression 60%"],
        current_medications=["metformin", "lisinopril"],
        prior_treatments=[],
        proposed_interventions=["osimertinib", "carboplatin", "pemetrexed"],
        intervention_types=["DRUG"],
        location="San Francisco",
        comorbidities=["Type 2 Diabetes", "Hypertension"],
        allergies=["penicillin"],
        ecog_status=1,
        age_group="adult",
        summary="54-year-old female with Stage IIIA NSCLC adenocarcinoma.",
    )


@pytest.fixture
def mock_patient_minimal():
    """Patient with very little information extracted."""
    return PatientData(
        age=None,
        sex=None,
        conditions=["lung cancer"],
        primary_condition="lung cancer",
        stage=None,
        biomarkers=[],
        current_medications=[],
        prior_treatments=[],
        proposed_interventions=[],
        intervention_types=[],
        location=None,
        comorbidities=[],
        allergies=[],
        ecog_status=None,
        age_group=None,
        summary="Patient with lung cancer, details unclear.",
    )


@pytest.fixture
def mock_patient_pediatric():
    return PatientData(
        age=7,
        sex="MALE",
        conditions=["B-cell Acute Lymphoblastic Leukemia"],
        primary_condition="B-cell Acute Lymphoblastic Leukemia",
        stage=None,
        biomarkers=["BCR-ABL positive (Philadelphia chromosome)"],
        current_medications=["albuterol"],
        prior_treatments=[],
        proposed_interventions=["imatinib", "vincristine", "dexamethasone"],
        intervention_types=["DRUG"],
        location="Philadelphia",
        comorbidities=["asthma"],
        allergies=[],
        ecog_status=None,
        age_group="child",
        summary="7-year-old male with Ph+ B-ALL.",
    )


# ---------------------------------------------------------------------------
# Mock ClinicalTrials.gov API response
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_ctgov_study():
    """A realistic ClinicalTrials.gov API study response."""
    return {
        "protocolSection": {
            "identificationModule": {
                "nctId": "NCT12345678",
                "briefTitle": "Study of Osimertinib Plus Chemo in EGFR-Mutated NSCLC",
                "organization": {"fullName": "Test Sponsor", "class": "INDUSTRY"},
            },
            "statusModule": {
                "overallStatus": "RECRUITING",
                "startDateStruct": {"date": "2024-01-15", "type": "ACTUAL"},
                "primaryCompletionDateStruct": {"date": "2026-06-01", "type": "ESTIMATED"},
            },
            "designModule": {
                "studyType": "INTERVENTIONAL",
                "phases": ["PHASE2"],
                "enrollmentInfo": {"count": 150, "type": "ESTIMATED"},
                "designInfo": {
                    "allocation": "RANDOMIZED",
                    "interventionModel": "PARALLEL",
                    "primaryPurpose": "TREATMENT",
                },
            },
            "conditionsModule": {
                "conditions": ["Non-Small Cell Lung Cancer", "EGFR-mutated NSCLC"],
                "keywords": ["EGFR", "osimertinib", "NSCLC"],
            },
            "armsInterventionsModule": {
                "interventions": [
                    {"type": "DRUG", "name": "Osimertinib", "description": "80mg daily"},
                    {"type": "DRUG", "name": "Carboplatin", "description": "AUC 5"},
                    {"type": "DRUG", "name": "Pemetrexed", "description": "500mg/m2"},
                ],
            },
            "descriptionModule": {
                "briefSummary": "This study evaluates osimertinib combined with platinum-based chemotherapy in patients with EGFR-mutated NSCLC.",
            },
            "eligibilityModule": {
                "eligibilityCriteria": "Inclusion: EGFR mutation, Stage III-IV NSCLC\nExclusion: Prior EGFR TKI therapy",
                "sex": "ALL",
                "minimumAge": "18 Years",
                "maximumAge": "75 Years",
                "stdAges": ["ADULT", "OLDER_ADULT"],
                "healthyVolunteers": False,
            },
            "contactsLocationsModule": {
                "locations": [
                    {
                        "facility": "UCSF Medical Center",
                        "city": "San Francisco",
                        "state": "California",
                        "country": "United States",
                    }
                ],
            },
            "sponsorCollaboratorsModule": {
                "leadSponsor": {"name": "Test Pharma Inc.", "class": "INDUSTRY"},
            },
        },
        "hasResults": False,
    }


@pytest.fixture
def mock_ctgov_study_kras():
    """A KRAS-targeted study — should NOT match an EGFR patient."""
    return {
        "protocolSection": {
            "identificationModule": {
                "nctId": "NCT99999999",
                "briefTitle": "Study of KRAS G12C Inhibitor in KRAS-Mutated NSCLC",
            },
            "statusModule": {
                "overallStatus": "RECRUITING",
                "startDateStruct": {"date": "2024-03-01"},
            },
            "designModule": {
                "phases": ["PHASE2"],
                "enrollmentInfo": {"count": 200},
            },
            "conditionsModule": {
                "conditions": ["KRAS-Mutated Non-Small Cell Lung Cancer"],
            },
            "armsInterventionsModule": {
                "interventions": [
                    {"type": "DRUG", "name": "Sotorasib", "description": "KRAS G12C inhibitor"},
                ],
            },
            "descriptionModule": {
                "briefSummary": "Study of sotorasib in KRAS G12C mutated NSCLC patients.",
            },
            "eligibilityModule": {
                "eligibilityCriteria": "Inclusion: KRAS G12C mutation confirmed",
                "sex": "ALL",
                "minimumAge": "18 Years",
            },
            "contactsLocationsModule": {"locations": []},
            "sponsorCollaboratorsModule": {
                "leadSponsor": {"name": "Amgen", "class": "INDUSTRY"},
            },
        },
        "hasResults": False,
    }


@pytest.fixture
def mock_ctgov_study_missing_fields():
    """Study with many optional fields missing — tests defensive parsing."""
    return {
        "protocolSection": {
            "identificationModule": {
                "nctId": "NCT00000001",
                "briefTitle": "Minimal Study Record",
            },
            "statusModule": {
                "overallStatus": "RECRUITING",
            },
        },
        "hasResults": False,
    }
