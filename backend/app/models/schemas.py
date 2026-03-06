from pydantic import BaseModel, Field
from typing import Optional


class PatientData(BaseModel):
    """Structured patient data extracted from transcript."""

    # Demographics
    age: Optional[int] = Field(None, description="Patient age in years")
    sex: Optional[str] = Field(None, description="Patient sex: FEMALE, MALE, or ALL")

    # Clinical
    conditions: list[str] = Field(default_factory=list, description="Primary and secondary diagnoses")
    primary_condition: Optional[str] = Field(None, description="Main condition being discussed")
    stage: Optional[str] = Field(None, description="Disease stage if applicable")
    biomarkers: list[str] = Field(default_factory=list, description="Genetic markers, mutations, receptor status")

    # Treatment
    current_medications: list[str] = Field(default_factory=list, description="Current drugs/treatments")
    prior_treatments: list[str] = Field(default_factory=list, description="Previously tried treatments")
    proposed_interventions: list[str] = Field(default_factory=list, description="Treatments being considered")
    intervention_types: list[str] = Field(default_factory=list, description="DRUG, BIOLOGICAL, DEVICE, etc.")

    # Context
    location: Optional[str] = Field(None, description="Patient location if mentioned")
    comorbidities: list[str] = Field(default_factory=list, description="Other health conditions")
    allergies: list[str] = Field(default_factory=list, description="Known allergies")
    ecog_status: Optional[int] = Field(None, description="ECOG performance status 0-4")

    # Derived for API
    age_group: Optional[str] = Field(None, description="child, adult, or older")

    # Summary
    summary: Optional[str] = Field(None, description="Brief clinical summary for display")


class TrialMatch(BaseModel):
    """A clinical trial result with relevance info."""

    nct_id: str
    title: str
    status: str
    phase: Optional[str] = None
    conditions: list[str] = Field(default_factory=list)
    interventions: list[str] = Field(default_factory=list)
    brief_summary: Optional[str] = None
    eligibility_criteria: Optional[str] = None
    sponsor: Optional[str] = None
    enrollment: Optional[int] = None
    start_date: Optional[str] = None
    primary_completion_date: Optional[str] = None
    locations: list[dict] = Field(default_factory=list)
    url: str = ""
    min_age: Optional[str] = None
    max_age: Optional[str] = None
    sex: Optional[str] = None

    # Ranking
    relevance_score: Optional[float] = None
    relevance_rationale: Optional[str] = None


class AnalyzeRequest(BaseModel):
    transcript: str


class AnalyzeResponse(BaseModel):
    patient_data: PatientData
    trials: list[TrialMatch]
    query_params_used: dict = Field(default_factory=dict)
    total_found: int = 0
