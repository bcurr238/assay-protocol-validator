"""HTTP interface for deterministic protocol validation."""

from typing import Any, Literal

from fastapi import FastAPI, Response
from pydantic import BaseModel, RootModel

from assay_protocol_validator.validator import validate_protocol_data

app = FastAPI(title="Assay Protocol Validator")


class ProtocolRequest(RootModel[dict[str, Any]]):
    """Accept a JSON object for the protocol validator to inspect."""


class ValidationIssueResponse(BaseModel):
    code: str
    message: str


class ValidationReportResponse(BaseModel):
    # Invalid reports can echo a submitted assay_name of any JSON type.
    protocol_name: Any
    status: Literal["valid", "invalid"]
    errors: list[ValidationIssueResponse]
    warnings: list[ValidationIssueResponse]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/validate", response_model=ValidationReportResponse)
def validate_protocol(protocol: ProtocolRequest, response: Response) -> dict[str, object]:
    report = validate_protocol_data(protocol.root)
    if not report.is_valid:
        response.status_code = 422

    return report.to_dict()
