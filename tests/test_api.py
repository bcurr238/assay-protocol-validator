"""Exercise validation and suggestions through the HTTP interface."""

from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from assay_protocol_validator.api import app, get_assistant
from assay_protocol_validator.assistant import AssistantModel
from assay_protocol_validator.parser import load_yaml_file
from assay_protocol_validator.validator import validate_protocol_data


client = TestClient(app)


@pytest.fixture
def mocked_assistant(monkeypatch):
    assistant = Mock(spec=AssistantModel)
    monkeypatch.setitem(app.dependency_overrides, get_assistant, lambda: assistant)
    return assistant


def test_health_returns_200():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("body", [[], "hello"])
def test_non_object_body_returns_fastapi_422(body):
    response = client.post("/validate", json=body)

    assert response.status_code == 422
    assert set(response.json()) == {"detail"}
    assert response.json()["detail"][0]["loc"] == ["body"]


@pytest.mark.parametrize("assay_name", [42, False, None, {"unexpected": ["value", 2]}])
def test_invalid_assay_name_preserves_validation_report(assay_name):
    protocol = load_yaml_file("examples/evaluation/viability_plate_baseline.yaml")
    protocol["assay_name"] = assay_name

    response = client.post("/validate", json=protocol)

    assert response.status_code == 422
    assert response.json() == validate_protocol_data(protocol).to_dict()


def test_unknown_reagent_returns_422():
    protocol = load_yaml_file("examples/evaluation/pcr_setup_unknown_reagent.yaml")

    response = client.post("/validate", json=protocol)

    assert response.status_code == 422
    report = response.json()
    assert report["status"] == "invalid"
    assert report["errors"][0]["code"] == "UNKNOWN_REAGENT"
    assert report == validate_protocol_data(protocol).to_dict()


def test_missing_metadata_returns_422():
    protocol = load_yaml_file("examples/evaluation/dsdna_missing_sample_metadata.yaml")

    response = client.post("/validate", json=protocol)

    assert response.status_code == 422
    report = response.json()
    assert report["status"] == "invalid"
    assert report["errors"][0]["code"] == "SCHEMA_VALIDATION_ERROR"
    assert report == validate_protocol_data(protocol).to_dict()


def test_warning_only_protocol_returns_200():
    protocol = load_yaml_file("examples/evaluation/viability_long_incubation.yaml")

    response = client.post("/validate", json=protocol)

    assert response.status_code == 200
    report = response.json()
    assert report["status"] == "valid"
    assert report["errors"] == []
    assert report["warnings"][0]["code"] == "UNUSUAL_INCUBATION_DURATION"
    assert report == validate_protocol_data(protocol).to_dict()


def test_valid_protocol_returns_200():
    protocol = load_yaml_file("examples/evaluation/viability_plate_baseline.yaml")

    response = client.post("/validate", json=protocol)

    assert response.status_code == 200
    report = response.json()
    assert report["status"] == "valid"
    assert report["errors"] == []
    assert report["warnings"] == []
    assert report == validate_protocol_data(protocol).to_dict()


@pytest.mark.parametrize(
    ("available_ul", "outcome", "revalidation", "candidate_status", "candidate_errors"),
    [
        (20, "accepted", "pass", "valid", []),
        (8, "failed", "fail", "invalid", ["INSUFFICIENT_REAGENT_VOLUME"]),
    ],
)
def test_suggest_revalidates_a_modeled_edit(
    mocked_assistant, available_ul, outcome, revalidation, candidate_status, candidate_errors
):
    protocol = load_yaml_file("examples/evaluation/pcr_setup_unknown_reagent.yaml")
    protocol["reagents"][0]["volume_ul"] = available_ul
    edit = {
        "step_index": 1,
        "field": "reagent",
        "before": "demo_setup_mxi",
        "after": "demo_setup_mix",
    }
    mocked_assistant.propose.return_value = {"outcome": "propose_edit", "edit": edit}

    response = client.post("/suggest", json=protocol)

    assert response.status_code == 200
    result = response.json()
    assert result["outcome"] == outcome
    assert result["revalidation"] == revalidation
    assert result["edit"] == edit
    assert result["original_report"] == validate_protocol_data(protocol).to_dict()
    assert result["candidate_report"]["status"] == candidate_status
    assert [issue["code"] for issue in result["candidate_report"]["errors"]] == candidate_errors
    mocked_assistant.propose.assert_called_once()


def test_suggest_rejects_malformed_model_output(mocked_assistant):
    protocol = load_yaml_file("examples/evaluation/pcr_setup_unknown_reagent.yaml")
    mocked_assistant.propose.return_value = {"outcome": "propose_edit", "edit": {}}

    response = client.post("/suggest", json=protocol)

    assert response.status_code == 200
    assert response.json()["outcome"] == "rejected"
    assert response.json()["edit"] is None
    assert response.json()["candidate_report"] is None
    assert response.json()["revalidation"] is None


def test_suggest_skips_the_model_for_a_valid_protocol(mocked_assistant):
    protocol = load_yaml_file("examples/evaluation/viability_plate_baseline.yaml")

    response = client.post("/suggest", json=protocol)

    assert response.status_code == 200
    assert response.json()["outcome"] == "leave_unchanged"
    assert response.json()["revalidation"] is None
    mocked_assistant.propose.assert_not_called()


def test_suggest_requests_human_input(mocked_assistant):
    protocol = load_yaml_file("examples/evaluation/pcr_setup_unknown_reagent.yaml")
    mocked_assistant.propose.return_value = {
        "outcome": "request_human_input",
        "reason": "Confirm the intended reagent.",
    }

    response = client.post("/suggest", json=protocol)

    assert response.status_code == 200
    result = response.json()
    assert result["outcome"] == "request_human_input"
    assert result["reason"] == "Confirm the intended reagent."
    assert result["candidate_report"] is None
    assert result["revalidation"] is None
    mocked_assistant.propose.assert_called_once()
