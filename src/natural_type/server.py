"""HTTP API and web UI (SPEC-004, SPEC-005). Contract: specs/openapi.yaml."""

from __future__ import annotations

import secrets
from datetime import datetime
from importlib import resources
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from natural_type import __version__
from natural_type.engine import (
    InvalidTransitionError,
    Job,
    JobConflictError,
    JobManager,
    JobState,
    NoJobError,
)
from natural_type.planner import plan_text
from natural_type.profile import DEFAULT_PRESET, PRESETS, TypingProfile, resolve_profile

MAX_TEXT = 100_000
API = "/api/v1"

PresetName = Literal["slow", "average", "fast", "flawless"]
assert set(PresetName.__args__) == set(PRESETS)  # type: ignore[attr-defined]


# -- schemas -----------------------------------------------------------------


class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=MAX_TEXT)
    preset: PresetName = DEFAULT_PRESET
    overrides: dict[str, Any] = Field(default_factory=dict)
    seed: int | None = None


class JobRequest(PreviewRequest):
    start_delay: float = Field(3.0, ge=0, le=60)


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    version: str


class Profiles(BaseModel):
    default: str
    presets: dict[str, TypingProfile]


class Preview(BaseModel):
    estimated_duration_seconds: float
    keystrokes: int
    backspaces: int
    errors: int
    total_chars: int
    profile: TypingProfile


class JobOut(BaseModel):
    id: str
    state: JobState
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    start_delay: float
    actions_done: int
    actions_total: int
    typed_chars: int
    total_chars: int
    estimated_duration_seconds: float
    errors_planned: int
    error: str | None


class ErrorOut(BaseModel):
    detail: str


_401 = {401: {"model": ErrorOut, "description": "Missing or invalid bearer token."}}
_404 = {404: {"model": ErrorOut, "description": "No job has been submitted yet."}}
_409 = {409: {"model": ErrorOut, "description": "Conflict."}}


def _job_out(job: Job) -> JobOut:
    return JobOut(**vars(job.snapshot()))


def _profile_from(req: PreviewRequest) -> TypingProfile:
    try:
        return resolve_profile(req.preset, req.overrides)
    except ValidationError as exc:
        # Report like any other request validation error (422), under "overrides".
        errors = [{**e, "loc": ("body", "overrides", *e["loc"])} for e in exc.errors()]
        raise RequestValidationError(jsonable_encoder(errors)) from exc


# -- app ---------------------------------------------------------------------


def create_app(manager: JobManager, token: str | None) -> FastAPI:
    """Build the app. With ``token=None`` (the default) no authentication is required."""
    app = FastAPI(
        title="Natural Type Emulator API",
        version=__version__,
        docs_url=f"{API}/docs",
        openapi_url=f"{API}/openapi.json",
        redoc_url=None,
    )
    bearer = HTTPBearer(auto_error=False)

    def authorize(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> None:
        if token is None:
            return
        supplied = credentials.credentials if credentials else ""
        if not secrets.compare_digest(supplied.encode(), token.encode()):
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                "missing or invalid token",
                headers={"WWW-Authenticate": "Bearer"},
            )

    auth = [Depends(authorize)]

    @app.get("/", include_in_schema=False, response_class=HTMLResponse)
    def ui() -> str:
        return resources.files("natural_type").joinpath("static/index.html").read_text("utf-8")

    @app.get(f"{API}/health", response_model=Health, operation_id="health")
    def health() -> Health:
        return Health(version=__version__)

    @app.get(
        f"{API}/profiles",
        response_model=Profiles,
        dependencies=auth,
        responses=_401,
        operation_id="listProfiles",
    )
    def profiles() -> Profiles:
        return Profiles(default=DEFAULT_PRESET, presets=PRESETS)

    @app.post(
        f"{API}/preview",
        response_model=Preview,
        dependencies=auth,
        responses=_401,
        operation_id="previewPlan",
    )
    def preview(req: PreviewRequest) -> Preview:
        profile = _profile_from(req)
        plan = plan_text(req.text, profile, req.seed)
        return Preview(
            estimated_duration_seconds=round(plan.duration, 3),
            keystrokes=plan.keystrokes,
            backspaces=plan.backspaces,
            errors=len(plan.errors),
            total_chars=len(plan.text),
            profile=profile,
        )

    @app.post(
        f"{API}/jobs",
        response_model=JobOut,
        status_code=status.HTTP_201_CREATED,
        dependencies=auth,
        responses={**_401, **_409},
        operation_id="createJob",
    )
    def create_job(req: JobRequest) -> JobOut:
        profile = _profile_from(req)
        plan = plan_text(req.text, profile, req.seed)
        try:
            job = manager.submit(plan, req.start_delay)
        except JobConflictError as exc:
            raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
        return _job_out(job)

    def _current() -> Job:
        try:
            return manager.current()
        except NoJobError as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc

    @app.get(
        f"{API}/jobs/current",
        response_model=JobOut,
        dependencies=auth,
        responses={**_401, **_404},
        operation_id="getCurrentJob",
    )
    def current_job() -> JobOut:
        return _job_out(_current())

    def _control(action: str) -> JobOut:
        job = _current()
        try:
            getattr(job, action)()
        except InvalidTransitionError as exc:
            raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
        return _job_out(job)

    control_responses = {**_401, **_404, **_409}

    @app.post(
        f"{API}/jobs/current/pause",
        response_model=JobOut,
        dependencies=auth,
        responses=control_responses,
        operation_id="pauseJob",
    )
    def pause_job() -> JobOut:
        return _control("pause")

    @app.post(
        f"{API}/jobs/current/resume",
        response_model=JobOut,
        dependencies=auth,
        responses=control_responses,
        operation_id="resumeJob",
    )
    def resume_job() -> JobOut:
        return _control("resume")

    @app.post(
        f"{API}/jobs/current/cancel",
        response_model=JobOut,
        dependencies=auth,
        responses=control_responses,
        operation_id="cancelJob",
    )
    def cancel_job() -> JobOut:
        return _control("cancel")

    return app
