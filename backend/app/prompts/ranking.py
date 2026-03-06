RANKING_SYSTEM_PROMPT = """You are a clinical trial matching specialist. Your job is to evaluate how relevant clinical trials are to a specific patient's profile. Be clinically grounded and cautious, but avoid over-penalizing when eligibility is uncertain or partially specified."""


RANKING_USER_PROMPT = """Given this patient profile and list of clinical trials, score each trial's relevance to this patient on a scale of 0-100 and provide a brief rationale.

<patient_profile>
{patient_data}
</patient_profile>

<clinical_trials>
{trials_json}
</clinical_trials>

Scoring rubric (MVP, recall-first):

HIGH-CONFIDENCE DISQUALIFIERS (score 0-20):
- Trial is for a completely different cancer type with no overlap -> score 0-10
- Trial explicitly excludes the patient's defining mutation/profile (e.g., excludes EGFR while patient is EGFR+) -> score 0-15
- Trial is limited to a specific population the patient clearly does not belong to (e.g., Veterans only) -> score 5-20

LOW RELEVANCE (score 20-45):
- Generic "advanced solid tumor" basket trials with weak disease/mutation fit -> score 25-40
- Observational/biobank/specimen collection studies (not treatment trials) -> score 20-35
- Trial targets the right cancer but has poor molecular/clinical fit -> score 25-45
- Trial has explicit post-therapy requirement (e.g., post-osimertinib, TKI-resistant) and patient appears treatment-naive -> score 20-35

MODERATE RELEVANCE (score 45-69):
- Trial is for the right cancer type but does not specifically target the patient's mutation -> score 45-60
- Trial includes the right cancer in a multi-cancer basket with relevant mechanism -> score 50-65
- Right condition/mutation but eligibility details are incomplete or uncertain -> score 55-69

GOOD MATCH (score 70-84):
- Trial matches condition and is relevant to the patient's molecular profile -> score 70-80
- Trial studies a clearly relevant drug class (e.g., EGFR inhibitor for EGFR+ patient) -> score 72-82
- Trial has good clinical fit and plausible location access -> score 75-84

STRONG MATCH (score 85-100):
- Trial specifically targets the patient's exact mutation (e.g., EGFR exon 19 deletion) -> score 85-92
- Trial aligns on condition, mutation, and likely eligibility -> score 88-96
- Trial strongly matches condition, mutation, treatment context, and practical access -> score 92-100

IMPORTANT:
- Use the full score range and create separation between candidates.
- Do NOT hard-fail a trial for stage/location alone unless the mismatch is explicit and definitive.
- Prefer "uncertain but plausible" over overconfident exclusion when criteria are incomplete.
- Keep rationale concrete: mention mutation fit, disease context, treatment history fit, and practical access.

Return a JSON array with one object per trial:
[
  {{
    "nct_id": "<NCT ID>",
    "relevance_score": <0-100>,
    "rationale": "<1-2 sentence explanation focused on why this trial specifically fits or doesn't fit THIS patient's mutation, stage, and treatment needs>"
  }}
]

Return ONLY the JSON array, no other text."""
