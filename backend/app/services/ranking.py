import json
import asyncio
import re
import anthropic
from app.config import get_settings
from app.models.schemas import PatientData, TrialMatch
from app.prompts.ranking import RANKING_SYSTEM_PROMPT, RANKING_USER_PROMPT


# Canonical marker space for deterministic guardrails.
ONCOLOGY_DRIVER_MUTATIONS = {
    "egfr",
    "kras",
    "alk",
    "ros1",
    "braf",
    "ret",
    "ntrk",
    "met",
    "erbb2",
    "pik3ca",
    "fgfr",
    "brca",
}

_MARKER_ALIASES = {
    "her2": "erbb2",
}


def _canonical_marker(token: str) -> str:
    return _MARKER_ALIASES.get(token, token)


def _extract_patient_markers(patient: PatientData) -> set[str]:
    """Extract canonicalized biomarker keywords from patient biomarkers."""
    markers: set[str] = set()
    for biomarker in patient.biomarkers or []:
        cleaned = biomarker.lower().replace("+", " ")
        tokens = re.findall(r"[a-z0-9]+", cleaned)
        for token in tokens:
            canonical = _canonical_marker(token)
            if canonical in ONCOLOGY_DRIVER_MUTATIONS:
                markers.add(canonical)
    return markers


def _apply_guardrail_penalties(patient: PatientData, trial: TrialMatch) -> None:
    """Apply minimal deterministic guardrails for hard mutation mismatches.

    Rules:
    1) Trial explicitly excludes a marker the patient carries -> cap at 15.
    2) Trial targets a different driver mutation and does not mention patient
       marker(s) -> cap at 20.
    """
    if trial.relevance_score is None:
        return

    patient_markers = _extract_patient_markers(patient)
    if not patient_markers:
        return

    text_blob = " ".join(
        [
            trial.title or "",
            trial.brief_summary or "",
            trial.eligibility_criteria or "",
            " ".join(trial.conditions or []),
            " ".join(trial.interventions or []),
        ]
    ).lower()
    blob_tokens = {
        _canonical_marker(token)
        for token in re.findall(r"[a-z0-9]+", text_blob.replace("+", " "))
    }

    # Rule 1: explicit exclusion of patient marker(s).
    exclusion_phrases = ("exclude", "excluding", "exclusion")
    has_exclusion_language = any(phrase in text_blob for phrase in exclusion_phrases)
    # Require marker mention in the same exclusion clause/chunk to avoid
    # false positives from generic "Exclusion Criteria" headers.
    exclusion_chunks = re.split(r"[\n.;]", text_blob)
    for chunk in exclusion_chunks:
        if not any(phrase in chunk for phrase in exclusion_phrases):
            continue
        chunk_tokens = {
            _canonical_marker(token)
            for token in re.findall(r"[a-z0-9]+", chunk.replace("+", " "))
        }
        if patient_markers & chunk_tokens:
            trial.relevance_score = min(trial.relevance_score, 15)
            return

    # Rule 2: wrong-mutation targeting without patient marker mention.
    # Avoid triggering on exclusion-only phrasing that does not describe
    # active mutation targeting.
    targeting_markers = (
        "required",
        "must have",
        "mutation",
        "mutated",
        "alteration",
        "rearrangement",
        "fusion",
        "inhibitor",
        "targeted",
        "targeting",
    )
    has_targeting_intent = any(marker in text_blob for marker in targeting_markers)
    if has_exclusion_language and not has_targeting_intent:
        return

    trial_targets = blob_tokens & ONCOLOGY_DRIVER_MUTATIONS
    patient_markers_in_trial = patient_markers & trial_targets
    wrong_targets = trial_targets - patient_markers
    if wrong_targets and not patient_markers_in_trial:
        trial.relevance_score = min(trial.relevance_score, 20)


async def rank_trials(
    patient: PatientData, trials: list[TrialMatch]
) -> list[TrialMatch]:
    """Use Claude to rank trials by relevance to the patient profile."""

    if not trials:
        return trials

    settings = get_settings()
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    model_name = settings.anthropic_ranking_model or settings.anthropic_model

    # Prepare concise trial data for ranking (limit tokens)
    trials_for_ranking = []
    for t in trials[:20]:
        trials_for_ranking.append(
            {
                "nct_id": t.nct_id,
                "title": t.title,
                "phase": t.phase,
                "conditions": t.conditions,
                "interventions": t.interventions,
                "brief_summary": (t.brief_summary[:500] if t.brief_summary else ""),
                "eligibility_criteria": (
                    t.eligibility_criteria[:1200] if t.eligibility_criteria else ""
                ),
                "min_age": t.min_age,
                "max_age": t.max_age,
                "sex": t.sex,
                "enrollment": t.enrollment,
                "locations": t.locations[:2],
            }
        )

    patient_summary = {
        "age": patient.age,
        "sex": patient.sex,
        "primary_condition": patient.primary_condition,
        "conditions": patient.conditions,
        "stage": patient.stage,
        "biomarkers": patient.biomarkers,
        "current_medications": patient.current_medications,
        "prior_treatments": patient.prior_treatments,
        "proposed_interventions": patient.proposed_interventions,
        "comorbidities": patient.comorbidities,
        "location": patient.location,
        "ecog_status": patient.ecog_status,
    }

    retryable_errors = (
        asyncio.TimeoutError,
        anthropic.APITimeoutError,
        anthropic.APIConnectionError,
        anthropic.RateLimitError,
    )
    last_error = None
    for attempt in range(settings.anthropic_max_retries + 1):
        try:
            message = await asyncio.wait_for(
                client.messages.create(
                    model=model_name,
                    max_tokens=3000,
                    system=RANKING_SYSTEM_PROMPT,
                    messages=[
                        {
                            "role": "user",
                            "content": RANKING_USER_PROMPT.format(
                                patient_data=json.dumps(patient_summary, indent=2),
                                trials_json=json.dumps(trials_for_ranking, indent=2),
                            ),
                        }
                    ],
                ),
                timeout=settings.anthropic_ranking_timeout_seconds,
            )
            break
        except retryable_errors as exc:
            last_error = exc
            if attempt >= settings.anthropic_max_retries:
                return trials
            await asyncio.sleep(1.0 if attempt == 0 else 3.0)
    else:
        return trials

    response_text = message.content[0].text.strip()

    # Parse rankings
    if response_text.startswith("```"):
        response_text = response_text.split("\n", 1)[1]
    if response_text.endswith("```"):
        response_text = response_text.rsplit("```", 1)[0]
    response_text = response_text.strip()

    try:
        rankings = json.loads(response_text)
    except json.JSONDecodeError:
        start = response_text.find("[")
        end = response_text.rfind("]") + 1
        if start != -1 and end > start:
            rankings = json.loads(response_text[start:end])
        else:
            # If ranking fails, return trials as-is
            return trials

    # Apply rankings to trials
    ranking_map = {r["nct_id"]: r for r in rankings}

    for trial in trials:
        ranking = ranking_map.get(trial.nct_id)
        if ranking:
            trial.relevance_score = ranking.get("relevance_score", 50)
            trial.relevance_rationale = ranking.get("rationale", "")
            _apply_guardrail_penalties(patient, trial)

    # Sort by relevance score (highest first)
    trials.sort(key=lambda t: t.relevance_score or 0, reverse=True)

    return trials
