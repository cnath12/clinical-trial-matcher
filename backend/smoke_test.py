#!/usr/bin/env python3
"""
Simple local smoke test for the Clinical Trial Matcher API.

Usage:
  cd backend
  source venv/bin/activate
  python smoke_test.py
"""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path


def load_transcript(path: Path) -> str:
    text = path.read_text(encoding="utf-8")

    # Supports frontend sample format: export const sampleTranscript = `...`;
    match = re.search(r"`([\s\S]*)`\s*;\s*$", text)
    if match:
        return match.group(1).strip()

    # Fallback: treat file as plain transcript text
    return text.strip()


def run_smoke_test(api_url: str, transcript: str) -> None:
    payload = json.dumps({"transcript": transcript}).encode("utf-8")
    req = urllib.request.Request(
        api_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=300) as response:
            elapsed = time.time() - start
            data = json.loads(response.read().decode("utf-8"))
            trials = data.get("trials", [])
            patient = data.get("patient_data", {})

            print(f"OK ({response.status}) in {elapsed:.1f}s")
            print(f"Primary condition: {patient.get('primary_condition')}")
            print(f"Patient age: {patient.get('age')}")
            print(f"Trials returned: {len(trials)} / total found: {data.get('total_found')}")
            if trials:
                top = trials[0]
                print(
                    "Top match: "
                    f"{top.get('nct_id')} "
                    f"(score={top.get('relevance_score')})"
                )
            return
    except urllib.error.HTTPError as exc:
        elapsed = time.time() - start
        body = exc.read().decode("utf-8", errors="replace")
        print(f"FAILED ({exc.code}) in {elapsed:.1f}s")
        print(body)
        raise SystemExit(1) from exc
    except urllib.error.URLError as exc:
        elapsed = time.time() - start
        print(f"FAILED (network) in {elapsed:.1f}s")
        print(exc)
        raise SystemExit(1) from exc


def main() -> None:
    parser = argparse.ArgumentParser(description="Smoke test /api/analyze locally.")
    parser.add_argument(
        "--api-url",
        default="http://127.0.0.1:8000/api/analyze",
        help="Analyze endpoint URL",
    )
    parser.add_argument(
        "--transcript-file",
        default="../frontend/src/data/sampleTranscript.js",
        help="Path to sample transcript file (JS export or plain text)",
    )
    args = parser.parse_args()

    transcript_path = Path(args.transcript_file)
    if not transcript_path.exists():
        print(f"Transcript file not found: {transcript_path}")
        raise SystemExit(1)

    transcript = load_transcript(transcript_path)
    if len(transcript) < 50:
        print("Transcript too short (must be at least 50 chars).")
        raise SystemExit(1)

    run_smoke_test(args.api_url, transcript)


if __name__ == "__main__":
    main()
