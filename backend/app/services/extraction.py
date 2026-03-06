import json
import asyncio
import anthropic
from app.config import get_settings
from app.models.schemas import PatientData
from app.prompts.extraction import EXTRACTION_SYSTEM_PROMPT, EXTRACTION_USER_PROMPT


async def extract_patient_data(transcript: str) -> PatientData:
    """Extract structured patient data from a transcript using Claude."""

    settings = get_settings()
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    model_name = settings.anthropic_extraction_model or settings.anthropic_model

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
                    max_tokens=2000,
                    system=EXTRACTION_SYSTEM_PROMPT,
                    messages=[
                        {
                            "role": "user",
                            "content": EXTRACTION_USER_PROMPT.format(transcript=transcript),
                        }
                    ],
                ),
                timeout=settings.anthropic_extraction_timeout_seconds,
            )
            break
        except retryable_errors as exc:
            last_error = exc
            if attempt >= settings.anthropic_max_retries:
                raise
            await asyncio.sleep(1.0 if attempt == 0 else 3.0)
    else:
        raise RuntimeError(f"Extraction failed after retries: {last_error}")

    response_text = message.content[0].text.strip()

    # Clean potential markdown code fences
    if response_text.startswith("```"):
        response_text = response_text.split("\n", 1)[1]
    if response_text.endswith("```"):
        response_text = response_text.rsplit("```", 1)[0]
    response_text = response_text.strip()

    try:
        data = json.loads(response_text)
    except json.JSONDecodeError:
        # Try to find JSON in the response
        start = response_text.find("{")
        end = response_text.rfind("}") + 1
        if start != -1 and end > start:
            data = json.loads(response_text[start:end])
        else:
            raise ValueError(
                f"Failed to parse extraction response as JSON: {response_text[:200]}"
            )

    # Some model responses use null for list-typed fields; normalize to [].
    list_fields = [
        "conditions",
        "biomarkers",
        "current_medications",
        "prior_treatments",
        "proposed_interventions",
        "intervention_types",
        "comorbidities",
        "allergies",
    ]
    for field in list_fields:
        if data.get(field) is None:
            data[field] = []

    return PatientData(**data)
