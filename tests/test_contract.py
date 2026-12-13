"""SPEC-004 REQ-API-001 — the implementation matches specs/openapi.yaml."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from natural_type.backends import RecordingBackend
from natural_type.engine import JobManager
from natural_type.profile import TypingProfile
from natural_type.server import create_app

SPEC = yaml.safe_load((Path(__file__).parents[1] / "specs" / "openapi.yaml").read_text("utf-8"))
METHODS = {"get", "post", "put", "patch", "delete"}


def operations(doc: dict) -> dict[tuple[str, str], set[str]]:
    return {
        (path, method): set(op["responses"])
        for path, item in doc["paths"].items()
        for method, op in item.items()
        if method in METHODS
    }


@pytest.fixture(scope="module")
def generated() -> dict:
    return create_app(JobManager(RecordingBackend, time_scale=0), "t").openapi()


@pytest.mark.req("REQ-API-001")
def test_paths_methods_and_status_codes_match(generated):
    assert operations(generated) == operations(SPEC)


@pytest.mark.req("REQ-API-001")
def test_operation_ids_match(generated):
    def ids(doc):
        return {
            (p, m): op.get("operationId")
            for p, item in doc["paths"].items()
            for m, op in item.items()
            if m in METHODS
        }

    assert ids(generated) == ids(SPEC)


@pytest.mark.req("REQ-API-001")
def test_profile_schema_fields_match():
    spec_fields = set(SPEC["components"]["schemas"]["TypingProfile"]["properties"])
    assert spec_fields == set(TypingProfile.model_fields)
    spec_weights = set(SPEC["components"]["schemas"]["ErrorWeights"]["properties"])
    assert spec_weights == set(TypingProfile.model_fields["error_weights"].annotation.model_fields)


@pytest.mark.req("REQ-API-001")
def test_job_schema_fields_match(generated):
    spec_job = SPEC["components"]["schemas"]["Job"]
    gen_job = generated["components"]["schemas"]["JobOut"]
    assert set(spec_job["properties"]) == set(gen_job["properties"])
    assert set(spec_job["required"]) <= set(gen_job["required"])
    assert set(spec_job["properties"]["state"]["enum"]) == set(
        generated["components"]["schemas"]["JobState"]["enum"]
    )


@pytest.mark.req("REQ-API-001")
def test_request_schema_fields_match(generated):
    spec_preview = SPEC["components"]["schemas"]["PreviewRequest"]
    gen_preview = generated["components"]["schemas"]["PreviewRequest"]
    assert set(spec_preview["properties"]) == set(gen_preview["properties"])
    assert set(spec_preview["required"]) == set(gen_preview["required"])
    assert spec_preview["properties"]["preset"]["enum"] == gen_preview["properties"]["preset"]["enum"]
    spec_job_extra = set(SPEC["components"]["schemas"]["JobRequest"]["allOf"][1]["properties"])
    gen_job = set(generated["components"]["schemas"]["JobRequest"]["properties"])
    assert gen_job == set(spec_preview["properties"]) | spec_job_extra
