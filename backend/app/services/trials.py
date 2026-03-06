import httpx
from typing import Optional
from app.config import get_settings
from app.models.schemas import PatientData, TrialMatch


_HISTOLOGICAL_SUBTYPES = {
    "adenocarcinoma",
    "squamous cell carcinoma",
    "squamous",
    "large cell carcinoma",
    "large cell",
    "sarcomatoid",
    "invasive ductal carcinoma",
    "ductal",
    "lobular",
    "invasive lobular carcinoma",
}

_VALID_BIOMARKER_KEYWORDS = {
    "EGFR",
    "KRAS",
    "ALK",
    "ROS1",
    "BRAF",
    "RET",
    "NTRK",
    "MET",
    "HER2",
    "ERBB2",
    "PIK3CA",
    "FGFR",
    "BRCA",
    "T790M",
    "C797S",
    "L858R",
    "G12C",
    "G12D",
    "G12V",
    "V600E",
    "V600K",
    "EML4",
}

_BIOMARKER_ALIASES = {
    "EX19DEL": "EGFR",
    "EGFRM": "EGFR",
}


def _has_marker(patient: PatientData, marker: str) -> bool:
    marker_lower = marker.lower()
    return any(marker_lower in (b or "").lower() for b in (patient.biomarkers or []))


def _normalize_condition(condition: str) -> str:
    """Strip histological subtype suffixes for better CT.gov condition matching."""
    result = condition.strip()
    for subtype in sorted(_HISTOLOGICAL_SUBTYPES, key=len, reverse=True):
        if result.lower().endswith(subtype):
            result = result[: len(result) - len(subtype)].strip().rstrip(",").strip()
    return result or condition


def _extract_biomarker_keywords(patient: PatientData) -> list[str]:
    """Extract ordered, deduplicated molecular keywords for query.term."""
    keywords: list[str] = []
    for biomarker in patient.biomarkers or []:
        cleaned = (
            biomarker.replace("-", " ")
            .replace("+", " ")
            .replace("/", " ")
            .replace(",", " ")
            .replace("(", " ")
            .replace(")", " ")
        )
        for token in cleaned.split():
            upper = token.upper().strip()
            canonical = _BIOMARKER_ALIASES.get(upper, upper)
            if canonical in _VALID_BIOMARKER_KEYWORDS:
                keywords.append(canonical)
    # deduplicate while preserving order
    return list(dict.fromkeys(keywords))


def build_query_params(patient: PatientData) -> dict:
    """Build ClinicalTrials.gov API query params from extracted patient data."""

    params = {
        "format": "json",
        "pageSize": 20,
        "countTotal": "true",
    }

    # Primary condition search — combine condition with key biomarkers for specificity
    cond_parts = []
    if patient.primary_condition:
        cond_parts.append(patient.primary_condition)
    elif patient.conditions:
        cond_parts.append(patient.conditions[0])

    biomarker_keywords = _extract_biomarker_keywords(patient)

    if cond_parts:
        params["query.cond"] = _normalize_condition(cond_parts[0])

    # Use query.term to add biomarker specificity
    if biomarker_keywords:
        params["query.term"] = " OR ".join(biomarker_keywords)
        params["sort"] = "@relevance"
    else:
        params["sort"] = "LastUpdatePostDate:desc"

    # Intervention search
    # Prefer specific agents and suppress very broad classes.
    EXCLUDED_TERMS = {
        "clinical trials",
        "experimental options",
        "newer treatments",
        "brain mri", "mri", "ct scan", "pet scan", "bloodwork",
        "cbc", "comprehensive metabolic panel", "biopsy", "lab work",
    }
    STANDARD_AGENTS = {
        "carboplatin", "cisplatin", "pemetrexed", "docetaxel", "paclitaxel",
        "gemcitabine", "etoposide", "vinorelbine", "bevacizumab",
        "dexamethasone", "prednisone",
    }
    HIGH_SIGNAL_AGENTS = {
        "pembrolizumab", "nivolumab", "atezolizumab", "durvalumab",
        "trastuzumab", "pertuzumab", "osimertinib",
    }
    CHECKPOINT_INHIBITORS = {
        "pembrolizumab", "nivolumab", "atezolizumab", "durvalumab",
    }
    GENERIC_CLASSES = {
        "immunotherapy", "chemotherapy", "targeted therapy",
        "bispecific antibodies", "antibody-drug conjugates",
        "next-generation egfr inhibitors", "met inhibitors",
        "egfr tyrosine kinase inhibitor",
    }
    novel_terms: list[str] = []
    standard_terms: list[str] = []
    high_signal_terms: list[str] = []

    if patient.proposed_interventions:
        for intv in patient.proposed_interventions:
            lower = intv.lower().strip()
            if lower in EXCLUDED_TERMS or lower in GENERIC_CLASSES:
                continue
            if lower in STANDARD_AGENTS:
                standard_terms.append(intv)
            elif lower in HIGH_SIGNAL_AGENTS:
                high_signal_terms.append(intv)
            else:
                novel_terms.append(intv)

    intervention_terms = novel_terms or high_signal_terms or standard_terms
    lower_terms = {t.lower().strip() for t in intervention_terms}
    checkpoint_only_anchor = bool(lower_terms) and lower_terms.issubset(CHECKPOINT_INHIBITORS)
    egfr_context = _has_marker(patient, "egfr") or _has_marker(patient, "t790m")
    if intervention_terms and not (checkpoint_only_anchor and egfr_context):
        params["query.intr"] = " OR ".join(intervention_terms[:3])  # Limit to top 3

    # Only show recruiting studies
    params["filter.overallStatus"] = (
        "RECRUITING,NOT_YET_RECRUITING,ENROLLING_BY_INVITATION"
    )

    # Build aggFilters
    agg_parts = []

    # Age group
    if patient.age_group:
        agg_parts.append(f"ages:{patient.age_group}")
    elif patient.age:
        if patient.age < 18:
            agg_parts.append("ages:child")
        elif patient.age >= 65:
            agg_parts.append("ages:older")
        else:
            agg_parts.append("ages:adult")

    # Sex
    if patient.sex and patient.sex.upper() != "ALL":
        sex_map = {"FEMALE": "f", "MALE": "m"}
        sex_val = sex_map.get(patient.sex.upper())
        if sex_val:
            agg_parts.append(f"sex:{sex_val}")

    # Study type — prefer interventional for treatment-seeking patients
    if patient.intervention_types:
        agg_parts.append("studyType:int")

    if agg_parts:
        params["aggFilters"] = ",".join(agg_parts)

    # Location search
    if patient.location:
        params["query.locn"] = patient.location

    return params


def build_broadened_params(patient: PatientData, attempt: int) -> Optional[dict]:
    """Progressively broaden search if initial query returns too few results.

    attempt 1: Remove intervention filter, keep biomarker + condition
    attempt 2: Remove location + sex filters, keep condition + biomarker
    attempt 3: Remove biomarker, aggFilters; condition only
    """

    if attempt > 3:
        return None

    params = build_query_params(patient)

    if attempt >= 1:
        params.pop("query.intr", None)

    if attempt >= 2:
        params.pop("query.locn", None)
        # Simplify aggFilters to just age + study type
        agg_parts = []
        if patient.age_group:
            agg_parts.append(f"ages:{patient.age_group}")
        elif patient.age:
            if patient.age < 18:
                agg_parts.append("ages:child")
            elif patient.age >= 65:
                agg_parts.append("ages:older")
            else:
                agg_parts.append("ages:adult")
        if patient.intervention_types:
            agg_parts.append("studyType:int")
        if agg_parts:
            params["aggFilters"] = ",".join(agg_parts)
        elif "aggFilters" in params:
            del params["aggFilters"]

    if attempt >= 3:
        params.pop("query.term", None)
        params.pop("aggFilters", None)
        # Use broader condition if available
        if patient.conditions and len(patient.conditions) > 1:
            params["query.cond"] = _normalize_condition(patient.conditions[0])

    return params


def parse_study(study: dict) -> TrialMatch:
    """Parse a ClinicalTrials.gov study JSON into our TrialMatch model."""

    protocol = study.get("protocolSection", {})

    # Identification
    id_module = protocol.get("identificationModule", {})
    nct_id = id_module.get("nctId", "")
    title = id_module.get("briefTitle", "No title")

    # Status
    status_module = protocol.get("statusModule", {})
    status = status_module.get("overallStatus", "UNKNOWN")
    start_date = status_module.get("startDateStruct", {}).get("date")
    primary_completion = status_module.get("primaryCompletionDateStruct", {}).get(
        "date"
    )

    # Design
    design_module = protocol.get("designModule", {})
    phases = design_module.get("phases", [])
    phase_str = ", ".join(phases) if phases else None
    enrollment = design_module.get("enrollmentInfo", {}).get("count")

    # Conditions
    conditions_module = protocol.get("conditionsModule", {})
    conditions = conditions_module.get("conditions", [])

    # Interventions
    arms_module = protocol.get("armsInterventionsModule", {})
    interventions_raw = arms_module.get("interventions", [])
    interventions = []
    for intv in interventions_raw:
        intv_type = intv.get("type", "")
        intv_name = intv.get("name", "")
        interventions.append(f"{intv_type}: {intv_name}" if intv_type else intv_name)

    # Description
    desc_module = protocol.get("descriptionModule", {})
    brief_summary = desc_module.get("briefSummary", "")

    # Eligibility
    elig_module = protocol.get("eligibilityModule", {})
    eligibility_criteria = elig_module.get("eligibilityCriteria", "")
    min_age = elig_module.get("minimumAge")
    max_age = elig_module.get("maximumAge")
    sex = elig_module.get("sex")

    # Sponsor
    sponsor_module = protocol.get("sponsorCollaboratorsModule", {})
    sponsor = sponsor_module.get("leadSponsor", {}).get("name")

    # Locations (first 5)
    contacts_module = protocol.get("contactsLocationsModule", {})
    locations_raw = contacts_module.get("locations", [])[:5]
    locations = []
    for loc in locations_raw:
        locations.append(
            {
                "facility": loc.get("facility"),
                "city": loc.get("city"),
                "state": loc.get("state"),
                "country": loc.get("country"),
            }
        )

    return TrialMatch(
        nct_id=nct_id,
        title=title,
        status=status,
        phase=phase_str,
        conditions=conditions,
        interventions=interventions,
        brief_summary=brief_summary,
        eligibility_criteria=eligibility_criteria,
        sponsor=sponsor,
        enrollment=enrollment,
        start_date=start_date,
        primary_completion_date=primary_completion,
        locations=locations,
        url=f"https://clinicaltrials.gov/study/{nct_id}",
        min_age=min_age,
        max_age=max_age,
        sex=sex,
    )


async def search_trials(
    patient: PatientData,
) -> tuple[list[TrialMatch], dict, int]:
    """Search ClinicalTrials.gov for matching trials with progressive broadening."""

    settings = get_settings()
    base_url = f"{settings.ctgov_base_url}/studies"

    params = build_query_params(patient)
    trials = []
    total_count = 0
    final_params = params.copy()

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Try initial query
        resp = await client.get(base_url, params=params)
        resp.raise_for_status()
        data = resp.json()

        total_count = data.get("totalCount", len(data.get("studies", [])))
        studies = data.get("studies", [])

        # If too few results, broaden progressively
        attempt = 1
        min_results = settings.ctg_min_results
        while len(studies) < min_results and attempt <= 3:
            broader_params = build_broadened_params(patient, attempt)
            if not broader_params:
                break

            resp = await client.get(base_url, params=broader_params)
            resp.raise_for_status()
            data = resp.json()

            new_studies = data.get("studies", [])
            if len(new_studies) > len(studies):
                studies = new_studies
                total_count = data.get("totalCount", len(new_studies))
                final_params = broader_params.copy()

            attempt += 1

        trials = [parse_study(s) for s in studies]

    return trials, final_params, total_count
