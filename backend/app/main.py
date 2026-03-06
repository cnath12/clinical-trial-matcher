from collections import defaultdict, deque
from contextlib import asynccontextmanager
import logging
import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.models.schemas import AnalyzeRequest, AnalyzeResponse
from app.services.extraction import extract_patient_data
from app.services.trials import search_trials
from app.services.ranking import rank_trials


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Validate settings on startup
    settings = get_settings()
    if not settings.anthropic_api_key:
        print("WARNING: ANTHROPIC_API_KEY is not set")
    yield


app = FastAPI(
    title="Clinical Trial Matcher",
    description="AI-powered clinical trial matching from patient-doctor transcripts",
    version="1.0.0",
    lifespan=lifespan,
)

settings = get_settings()
request_logger = logging.getLogger("clinical-trial-matcher.request")
rate_limit_buckets: dict[str, deque[float]] = defaultdict(deque)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_controls(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    path = request.url.path
    client_ip = request.client.host if request.client else "unknown"

    if settings.api_auth_enabled and path.startswith("/api/"):
        api_key = request.headers.get("x-api-key", "")
        if not api_key or api_key not in settings.api_keys:
            return JSONResponse(
                status_code=401,
                content={"detail": "Unauthorized"},
                headers={"X-Request-ID": request_id},
            )

    if settings.rate_limit_enabled and path.startswith("/api/"):
        now = time.monotonic()
        bucket = rate_limit_buckets[client_ip]
        cutoff = now - settings.rate_limit_window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= settings.rate_limit_requests:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded"},
                headers={"X-Request-ID": request_id},
            )
        bucket.append(now)

    started = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - started) * 1000
    response.headers["X-Request-ID"] = request_id
    request_logger.info(
        "request_id=%s method=%s path=%s status=%s duration_ms=%.1f ip=%s",
        request_id,
        request.method,
        path,
        response.status_code,
        duration_ms,
        client_ip,
    )
    return response


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_transcript(request: AnalyzeRequest):
    """Full pipeline: extract patient data -> search trials -> rank results."""

    if not request.transcript or len(request.transcript.strip()) < 50:
        raise HTTPException(
            status_code=400, detail="Transcript must be at least 50 characters"
        )

    try:
        # Step 1: Extract patient data from transcript
        patient_data = await extract_patient_data(request.transcript)
        request_logger.info(
            "pipeline_extract condition=%s stage=%s biomarkers_count=%d prior_treatments_count=%d ecog=%s location=%s",
            patient_data.primary_condition,
            patient_data.stage,
            len(patient_data.biomarkers or []),
            len(patient_data.prior_treatments or []),
            patient_data.ecog_status,
            patient_data.location,
        )
    except Exception as e:
        raise HTTPException(
            status_code=422, detail=f"Failed to extract patient data: {str(e)}"
        )

    if not patient_data.primary_condition and not patient_data.conditions:
        raise HTTPException(
            status_code=422,
            detail="Could not identify a primary condition from transcript.",
        )

    try:
        # Step 2: Search ClinicalTrials.gov
        trials, query_params, total_found = await search_trials(patient_data)
        request_logger.info(
            "pipeline_search retrieved=%d total_found=%d cond=%s term=%s",
            len(trials),
            total_found,
            query_params.get("query.cond"),
            query_params.get("query.term"),
        )
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to search ClinicalTrials.gov: {str(e)}",
        )

    try:
        # Step 3: Rank results by relevance
        if trials:
            trials = await rank_trials(patient_data, trials)
    except Exception:
        # Ranking is non-critical — return unranked results
        pass

    return AnalyzeResponse(
        patient_data=patient_data,
        trials=trials,
        query_params_used=query_params,
        total_found=total_found,
    )
