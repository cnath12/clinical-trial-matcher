#!/usr/bin/env python3
"""
Benchmark extraction/ranking models for latency and ranking quality.

Usage:
  cd backend
  source venv/bin/activate
  python benchmark_models.py

Optional:
  python benchmark_models.py --runs 5
  python benchmark_models.py --sonnet claude-sonnet-4-20250514 --haiku claude-haiku-4-5-20251001
"""

from __future__ import annotations

import argparse
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

from dotenv import dotenv_values


def load_env() -> None:
    env_path = Path(".env")
    if env_path.exists():
        for k, v in dotenv_values(env_path).items():
            if v is not None:
                os.environ[k] = v


def clear_settings_cache() -> None:
    from app.config import get_settings

    get_settings.cache_clear()


def set_models(extraction_model: str, ranking_model: str) -> None:
    os.environ["ANTHROPIC_EXTRACTION_MODEL"] = extraction_model
    os.environ["ANTHROPIC_RANKING_MODEL"] = ranking_model
    clear_settings_cache()


def run_ranking_tests(model_id: str) -> tuple[int, str]:
    env = os.environ.copy()
    env["ANTHROPIC_RANKING_MODEL"] = model_id
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_ranking.py", "-q"],
        env=env,
        capture_output=True,
        text=True,
    )
    output = (proc.stdout or "") + "\n" + (proc.stderr or "")
    summary = "\n".join(output.strip().splitlines()[-8:])
    return proc.returncode, summary


async def run_pipeline_once(patient, ranking_model: str) -> tuple[float, float, float]:
    from app.services.extraction import extract_patient_data
    from app.services.trials import search_trials
    from app.services.ranking import rank_trials

    _ = extract_patient_data  # keep import for parity/readability
    t1 = time.time()
    trials, _, _ = await search_trials(patient)
    t2 = time.time()
    await rank_trials(patient, trials)
    t3 = time.time()

    return (t2 - t1, t3 - t2, t3 - t1)


def format_stats(values: list[float]) -> str:
    mean = statistics.mean(values)
    std = statistics.stdev(values) if len(values) > 1 else 0.0
    return f"{mean:.2f}s avg ± {std:.2f}s (runs: {[round(v, 2) for v in values]})"


async def benchmark_model(label: str, extraction_model: str, ranking_model: str, runs: int, transcript: str) -> dict:
    from app.services.extraction import extract_patient_data

    set_models(extraction_model, ranking_model)

    # Extract once per model config; only ranking model differs in A/B.
    t0 = time.time()
    patient = await extract_patient_data(transcript)
    t1 = time.time()
    extraction_time = t1 - t0

    search_times: list[float] = []
    rank_times: list[float] = []
    total_times: list[float] = []

    for _ in range(runs):
        set_models(extraction_model, ranking_model)
        search_s, rank_s, total_s = await run_pipeline_once(patient, ranking_model)
        search_times.append(search_s)
        rank_times.append(rank_s)
        total_times.append(total_s)

    rc, summary = run_ranking_tests(ranking_model)

    return {
        "label": label,
        "extraction_model": extraction_model,
        "ranking_model": ranking_model,
        "extract_once_time": extraction_time,
        "search_times": search_times,
        "rank_times": rank_times,
        "total_times": total_times,
        "ranking_test_rc": rc,
        "ranking_test_summary": summary,
    }


def print_result(result: dict) -> None:
    print(f"\n=== {result['label']} ===")
    print(f"Extraction model: {result['extraction_model']}")
    print(f"Ranking model:    {result['ranking_model']}")
    print(f"Extract: {result['extract_once_time']:.2f}s once (cached for benchmark runs)")
    print(f"Search:  {format_stats(result['search_times'])}")
    print(f"Rank:    {format_stats(result['rank_times'])}")
    print(f"Total:   {format_stats(result['total_times'])}")
    print(
        "Ranking tests: "
        + ("PASS" if result["ranking_test_rc"] == 0 else "FAIL")
    )
    print(result["ranking_test_summary"])


async def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark Sonnet vs Haiku for clinical trial ranking.")
    parser.add_argument("--runs", type=int, default=3, help="Number of pipeline runs per model")
    parser.add_argument("--sonnet", default="claude-sonnet-4-20250514", help="Model ID for Sonnet baseline")
    parser.add_argument("--haiku", default="claude-haiku-4-5-20251001", help="Model ID for Haiku candidate")
    args = parser.parse_args()

    load_env()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is required in environment or .env")
        raise SystemExit(1)

    from tests.conftest import TRANSCRIPT_LUNG_EGFR

    sonnet_result = await benchmark_model(
        label="SONNET BASELINE",
        extraction_model=args.sonnet,
        ranking_model=args.sonnet,
        runs=args.runs,
        transcript=TRANSCRIPT_LUNG_EGFR,
    )
    haiku_result = await benchmark_model(
        label="HAIKU CANDIDATE",
        extraction_model=args.sonnet,
        ranking_model=args.haiku,
        runs=args.runs,
        transcript=TRANSCRIPT_LUNG_EGFR,
    )

    print_result(sonnet_result)
    print_result(haiku_result)

    sonnet_total = statistics.mean(sonnet_result["total_times"])
    haiku_total = statistics.mean(haiku_result["total_times"])
    sonnet_rank = statistics.mean(sonnet_result["rank_times"])
    haiku_rank = statistics.mean(haiku_result["rank_times"])
    delta = sonnet_total - haiku_total
    pct = (delta / sonnet_total * 100.0) if sonnet_total else 0.0
    rank_delta = sonnet_rank - haiku_rank
    rank_pct = (rank_delta / sonnet_rank * 100.0) if sonnet_rank else 0.0

    print("\n=== SUMMARY ===")
    print(f"Ranking latency delta: {rank_delta:.2f}s faster ({rank_pct:.1f}%) with Haiku candidate")
    print(f"Total latency delta: {delta:.2f}s faster ({pct:.1f}%) with Haiku candidate")
    print(
        "Quality gate: "
        + ("PASS" if haiku_result["ranking_test_rc"] == 0 else "FAIL")
        + " (`tests/test_ranking.py`)"
    )
    if haiku_result["ranking_test_rc"] == 0 and delta > 0:
        print("Recommendation: GO with Haiku for ranking.")
    elif haiku_result["ranking_test_rc"] != 0:
        print("Recommendation: NO-GO. Keep Sonnet for ranking until quality passes.")
    else:
        print("Recommendation: NO-GO. Speed benefit is not meaningful.")


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
