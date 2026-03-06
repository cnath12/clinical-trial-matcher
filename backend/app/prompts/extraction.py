EXTRACTION_SYSTEM_PROMPT = """You are a clinical data extraction specialist. Your job is to analyze patient-doctor conversation transcripts and extract structured medical information that will be used to search for relevant clinical trials on ClinicalTrials.gov.

Be precise and conservative — only extract information that is clearly stated or strongly implied in the transcript. Do not infer or guess."""


EXTRACTION_USER_PROMPT = """Analyze this patient-doctor conversation transcript and extract structured medical data.

<transcript>
{transcript}
</transcript>

Extract the following information and return it as a JSON object. Only include fields where you have reasonable confidence from the transcript. Use null for unknown fields.

{{
  "age": <integer or null — patient's age in years>,
  "sex": <"FEMALE" | "MALE" | null — patient's biological sex>,

  "conditions": [<list of all medical conditions/diagnoses mentioned for this patient>],
  "primary_condition": "<the main condition being discussed/treated — use the most specific standard medical terminology possible, e.g. 'Non-Small Cell Lung Cancer Adenocarcinoma' rather than just 'lung cancer'>",
  "stage": "<disease stage if mentioned, e.g. 'Stage IIIA', 'Stage IV', 'metastatic', etc. or null>",
  "biomarkers": [<genetic markers, mutations, receptor status — be very specific, e.g. "EGFR exon 19 deletion", "PD-L1 expression 60%", "HER2-positive", "ALK rearrangement", "KRAS G12C">],

  "current_medications": [<drugs/treatments the patient is currently taking for any condition>],
  "prior_treatments": [<cancer treatments or other treatments the patient has previously tried and stopped>],
  "proposed_interventions": [<ONLY actual therapeutic drugs, biologics, or treatment procedures being discussed as potential treatments. Examples: "osimertinib", "carboplatin", "pembrolizumab", "radiation therapy">],
  "intervention_types": [<categorize ONLY the proposed_interventions from: "DRUG", "BIOLOGICAL", "DEVICE", "PROCEDURE", "RADIATION", "BEHAVIORAL", "DIETARY_SUPPLEMENT", "GENETIC", "OTHER">],

  "location": "<city, state, or region if mentioned, or null>",
  "comorbidities": [<other health conditions the patient has besides the primary condition>],
  "allergies": [<known allergies>],
  "ecog_status": <ECOG performance status 0-4 if mentioned, or null>,

  "age_group": "<'child' if under 18, 'adult' if 18-64, 'older' if 65+, or null if age unknown>",

  "summary": "<2-3 sentence clinical summary of this patient's situation>"
}}

CRITICAL RULES for proposed_interventions:
- ONLY include actual therapeutic drugs, biologics, or treatment procedures (e.g., "osimertinib", "carboplatin", "radiation therapy")
- DO NOT include any of the following as proposed_interventions:
  * Diagnostic tests or imaging (MRI, CT scan, PET scan, bloodwork, CBC, metabolic panel, biopsy)
  * General concepts like "clinical trials", "experimental options", "newer treatments"
  * Referrals, consultations, or care coordination
  * Lab work or monitoring procedures
- If a specific drug class is mentioned without a drug name (e.g., "EGFR inhibitor", "immunotherapy"), include the class name

Other guidelines:
- Use the most specific standard medical terminology for conditions
- For biomarkers, always include the specific variant/result (e.g., "EGFR exon 19 deletion" not just "EGFR mutation")
- The primary_condition should be the most specific diagnosis mentioned
- If the patient's location is mentioned even casually, capture it
- comorbidities should NOT include the primary condition being treated

Return ONLY the JSON object, no other text."""
