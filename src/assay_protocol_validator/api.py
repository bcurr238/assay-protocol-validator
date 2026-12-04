"""HTTP interface for protocol validation and AI-assisted suggestions."""

from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Response
from pydantic import BaseModel, JsonValue, RootModel

from assay_protocol_validator.assistant import (
    AssistantModel,
    FixOutcome,
    ReagentEdit,
    fix_protocol_data,
)
from assay_protocol_validator.openai_model import create_model
from assay_protocol_validator.validator import validate_protocol_data

app = FastAPI(title="Assay Protocol Validator")


class ProtocolRequest(RootModel[dict[str, JsonValue]]):
    """Accept a JSON object for the protocol validator to inspect."""


class SuggestRequest(ProtocolRequest):
    """Accept the same protocol object used by the validation endpoint."""


class ValidationIssueResponse(BaseModel):
    code: str
    message: str


class ValidationReportResponse(BaseModel):
    # Invalid reports can echo a submitted assay_name of any JSON type.
    protocol_name: JsonValue
    status: Literal["valid", "invalid"]
    errors: list[ValidationIssueResponse]
    warnings: list[ValidationIssueResponse]


class SuggestResponse(BaseModel):
    outcome: FixOutcome
    reason: str
    original_report: ValidationReportResponse
    edit: ReagentEdit | None
    candidate_report: ValidationReportResponse | None
    revalidation: Literal["pass", "fail"] | None


def get_assistant() -> AssistantModel:
    return create_model("openai")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/validate", response_model=ValidationReportResponse)
def validate_protocol(protocol: ProtocolRequest, response: Response) -> dict[str, object]:
    report = validate_protocol_data(protocol.root)
    if not report.is_valid:
        response.status_code = 422

    return report.to_dict()


@app.post("/suggest", response_model=SuggestResponse)
def suggest_protocol(
    protocol: SuggestRequest,
    assistant: Annotated[AssistantModel, Depends(get_assistant)],
) -> SuggestResponse:
    result = fix_protocol_data(protocol.root, assistant)
    revalidation = None
    if result.candidate_report is not None:
        revalidation = "pass" if result.candidate_report.is_valid else "fail"

    return SuggestResponse.model_validate({**result.to_dict(), "revalidation": revalidation})
