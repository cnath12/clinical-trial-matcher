"""
Quick test script for Clinical Trial Matcher backend.
Run from the backend/ directory with your venv activated:

    python test_pipeline.py

Requires ANTHROPIC_API_KEY in .env or environment.
"""

import asyncio
import json
import time
import sys

# Add app to path
sys.path.insert(0, ".")

from app.services.extraction import extract_patient_data
from app.services.trials import search_trials, build_query_params
from app.services.ranking import rank_trials


SAMPLE_TRANSCRIPT = """Dr. Martinez: Good morning, Mrs. Chen. How are you feeling today?

Patient: Honestly, doctor, I've been having more trouble breathing lately, especially when I climb stairs. And the cough hasn't gone away — it's been almost two months now.

Dr. Martinez: I see. And you're 54 years old, correct?

Patient: Yes, I turned 54 last month.

Dr. Martinez: Okay. So I have your imaging results back from last week. The CT scan showed a 3.2 centimeter mass in the upper lobe of your right lung. We also did the PET scan, and it showed some increased metabolic activity in that area, as well as in a couple of the mediastinal lymph nodes.

Patient: Oh my God. Is it cancer?

Dr. Martinez: Based on the biopsy results that came back yesterday, I'm afraid it is. The pathology report shows non-small cell lung cancer, specifically adenocarcinoma. We also ran molecular testing. The results show you are positive for an EGFR exon 19 deletion mutation. Your PD-L1 expression came back at 60 percent.

Patient: What does all that mean?

Dr. Martinez: The EGFR mutation means there are targeted therapies specifically designed for this mutation. The PD-L1 level also suggests immunotherapy could be effective. Based on the imaging and the lymph node involvement, we're classifying this as Stage IIIA.

Patient: What about my other health issues? I've been managing my type 2 diabetes with metformin, and I take lisinopril for my blood pressure.

Dr. Martinez: Your diabetes is well-controlled with an A1C of 6.8. The hypertension is also well-managed. Neither should impact treatment options. Any known drug allergies?

Patient: Just penicillin — I get a rash.

Dr. Martinez: For treatment, I'd like to discuss osimertinib, a third-generation EGFR tyrosine kinase inhibitor. We might also consider combining it with carboplatin and pemetrexed. You might also be a good candidate for clinical trials. We live here in San Francisco — UCSF, Stanford, and several other centers have active trials.

Patient: I'd be very open to that. Whatever gives me the best chance."""


async def run_test(skip_ranking=False):
    print("=" * 70)
    print("CLINICAL TRIAL MATCHER — PIPELINE TEST")
    print("=" * 70)

    # --- Step 1: Extraction ---
    print("\n[1/3] Extracting patient data from transcript...")
    t0 = time.time()
    patient = await extract_patient_data(SAMPLE_TRANSCRIPT)
    t1 = time.time()
    print(f"      Done in {t1 - t0:.1f}s\n")

    print("  Patient Profile:")
    print(f"    Age: {patient.age}, Sex: {patient.sex}, ECOG: {patient.ecog_status}")
    print(f"    Primary: {patient.primary_condition}")
    print(f"    Stage: {patient.stage}")
    print(f"    Biomarkers: {patient.biomarkers}")
    print(f"    Proposed Tx: {patient.proposed_interventions}")
    print(f"    Location: {patient.location}")
    print(f"    Comorbidities: {patient.comorbidities}")
    print(f"    Allergies: {patient.allergies}")
    print(f"    Summary: {patient.summary}")

    # Show query params
    params = build_query_params(patient)
    print(f"\n  API Query Params:")
    for k, v in params.items():
        if k not in ("format", "countTotal"):
            print(f"    {k}: {v}")

    # --- Step 2: Search ---
    print(f"\n[2/3] Searching ClinicalTrials.gov...")
    t2 = time.time()
    trials, final_params, total = await search_trials(patient)
    t3 = time.time()
    print(f"      Found {total} total, retrieved {len(trials)} trials in {t3 - t2:.1f}s")

    if not trials:
        print("\n  No trials found. Check your query params.")
        return

    # --- Step 3: Ranking ---
    if not skip_ranking:
        print(f"\n[3/3] Ranking {len(trials)} trials with Claude...")
        t4 = time.time()
        trials = await rank_trials(patient, trials)
        t5 = time.time()
        print(f"      Done in {t5 - t4:.1f}s")
    else:
        print("\n[3/3] Skipping ranking (--fast mode)")
        t5 = t3

    # --- Results ---
    print("\n" + "=" * 70)
    print(f"RESULTS — Top trials (total pipeline: {t5 - t0:.1f}s)")
    print("=" * 70)

    for i, t in enumerate(trials[:10]):
        score = t.relevance_score if t.relevance_score is not None else "N/A"
        phase = t.phase or "N/A"
        loc = ""
        if t.locations and t.locations[0].get("city"):
            loc = f" | {t.locations[0]['city']}, {t.locations[0].get('state', '')}"

        print(f"\n  #{i+1}  [{score:>3}]  {t.nct_id}  ({t.status}, {phase}){loc}")
        print(f"        {t.title[:90]}{'...' if len(t.title) > 90 else ''}")
        if t.relevance_rationale:
            print(f"        → {t.relevance_rationale[:100]}{'...' if len(str(t.relevance_rationale)) > 100 else ''}")
        if t.interventions:
            print(f"        Interventions: {', '.join(t.interventions[:3])}")

    # Quick validation checks
    print("\n" + "-" * 70)
    print("VALIDATION CHECKS:")

    # Check extraction quality
    checks = []
    if patient.primary_condition and "lung" in patient.primary_condition.lower():
        checks.append("✓ Primary condition contains 'lung'")
    else:
        checks.append("✗ Primary condition missing or wrong")

    if any("EGFR" in b for b in patient.biomarkers):
        checks.append("✓ EGFR biomarker extracted")
    else:
        checks.append("✗ EGFR biomarker missing")

    if patient.proposed_interventions and "osimertinib" in [p.lower() for p in patient.proposed_interventions]:
        checks.append("✓ Osimertinib in proposed interventions")
    else:
        checks.append("✗ Osimertinib missing from proposed interventions")

    bad_interventions = [p for p in (patient.proposed_interventions or [])
                         if p.lower() in ("clinical trials", "brain mri", "cbc", "comprehensive metabolic panel")]
    if not bad_interventions:
        checks.append("✓ No diagnostic procedures in proposed interventions")
    else:
        checks.append(f"✗ Bad interventions found: {bad_interventions}")

    if "query.term" in params and "EGFR" in params.get("query.term", ""):
        checks.append("✓ EGFR in API query.term")
    else:
        checks.append("✗ EGFR not in API query — biomarker search missing")

    # Check ranking quality (if ranked)
    if not skip_ranking and trials[0].relevance_score is not None:
        top_score = trials[0].relevance_score
        if top_score >= 65:
            checks.append(f"✓ Top trial scored {top_score} (strong match)")
        else:
            checks.append(f"? Top trial scored {top_score} (expected 65+)")

        # Check for wrong-mutation trials in top 5
        wrong_mutation_top5 = [t for t in trials[:5]
                               if any(x in t.title.upper() for x in ["KRAS", "BRAF", "ALK", "ROS1"])]
        if not wrong_mutation_top5:
            checks.append("✓ No wrong-mutation trials in top 5")
        else:
            checks.append(f"✗ Wrong-mutation trial in top 5: {wrong_mutation_top5[0].nct_id}")

    for c in checks:
        print(f"  {c}")
    print("-" * 70)


if __name__ == "__main__":
    fast = "--fast" in sys.argv
    asyncio.run(run_test(skip_ranking=fast))
