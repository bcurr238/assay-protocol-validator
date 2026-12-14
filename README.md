# Assay Protocol Validator

A Python command-line tool for validating YAML assay protocol files before they are used in lab automation workflows.

> Work in progress: this project is being built incrementally as a public-GitHub-safe portfolio project focused on assay development tooling, lab automation validation, and LIMS-style workflow concepts.

## What It Does

Assay protocols often describe samples, reagents, plate layouts, and workflow steps in structured files. A small typo, such as an invalid well name or an unknown reagent reference, can cause confusing failures later in an automation workflow.

This validator catches those issues early and returns clear human-readable output or machine-readable JSON.

Current capabilities:

- Parse YAML protocol files
- Validate protocol structure with Pydantic
- Validate assay-specific rules across samples, reagents, wells, and steps
- Report errors and warnings separately
- Return stable issue codes for downstream tools
- Print human-readable CLI output
- Print JSON output for automation and integrations
- Include example valid and invalid protocols
- Include pytest coverage
- Run automated tests with GitHub Actions CI

## Example Protocol

```yaml
assay_name: cytokine_elisa
plate_type: 96_well
samples:
  - id: sample_001
    well: A1
    volume_ul: 50
    donor_id: donor_123
reagents:
  - name: capture_antibody
    volume_ul: 1000
steps:
  - type: dispense
    reagent: capture_antibody
    destination: all_wells
    volume_ul: 100
  - type: incubate
    duration_min: 60
  - type: read_plate
    wavelength_nm: 450
```

## Installation

From the project root:

```bash
python3 -m pip install -e ".[dev,api]"
```

This installs the package in editable mode, so local code changes are immediately reflected when you run the CLI.

## Usage

Validate a protocol:

```bash
assay-validator examples/valid_elisa.yaml
```

Validate an invalid protocol:

```bash
assay-validator examples/invalid_well.yaml
```

Print a machine-readable JSON report:

```bash
assay-validator examples/invalid_well.yaml --json
```

You can also run the CLI as a Python module:

```bash
python3 -m assay_protocol_validator.cli examples/valid_elisa.yaml
```

## Example Output

Human-readable output:

```text
Protocol: cytokine_elisa_invalid_well
Status: INVALID

Errors:
  - samples.sample_001.well: Well 'Z99' is not valid for plate type '96_well'.
```

JSON output:

```json
{
  "protocol_name": "cytokine_elisa_invalid_well",
  "status": "invalid",
  "errors": [
    {
      "code": "INVALID_WELL",
      "message": "samples.sample_001.well: Well 'Z99' is not valid for plate type '96_well'."
    }
  ],
  "warnings": []
}
```

## Validation Rules

Errors:

- Unsupported plate types
- Invalid well names
- Missing required fields
- Negative or zero sample and reagent volumes
- Negative or zero dispense volumes
- Duplicate sample wells
- Unknown reagents referenced by dispense steps
- Insufficient reagent volume for `all_wells` dispenses
- Missing step-specific fields

Warnings:

- Incubation durations outside the recommended range of 1 to 240 minutes
- Plate read wavelengths outside the common absorbance range of 300 to 800 nm

For a dispense step with `destination: all_wells`, the validator counts the wells defined in `samples`. The step's `volume_ul` is the amount dispensed per well. For example, dispensing 100 µL per well to two defined wells requires 200 µL. Repeated `all_wells` dispenses using the same reagent draw from its starting volume. If a step requires more than the remaining volume, the validator reports `INSUFFICIENT_REAGENT_VOLUME`.

## Issue Codes

Validation issues include stable codes so other tools do not need to parse English error messages.

Examples:

- `INVALID_WELL`
- `DUPLICATE_SAMPLE_WELL`
- `UNKNOWN_REAGENT`
- `INSUFFICIENT_REAGENT_VOLUME`
- `SCHEMA_VALIDATION_ERROR`
- `UNUSUAL_INCUBATION_DURATION`
- `UNUSUAL_READ_WAVELENGTH`
- `PROTOCOL_PARSE_ERROR`

This is useful for CI pipelines, LIMS-style systems, scheduling tools, web apps, or future AI-assisted protocol review workflows.

## Project Structure

```text
assay-protocol-validator/
  README.md
  pyproject.toml
  src/
    assay_protocol_validator/
      __init__.py
      cli.py
      models.py
      parser.py
      validator.py
  examples/
    valid_elisa.yaml
    invalid_missing_metadata.yaml
    invalid_well.yaml
  tests/
    test_cli.py
    test_parser.py
    test_validator.py
```

## Design Notes

This project uses a `src/` layout because it mirrors how many professional Python packages are structured. It helps tests import the installed package instead of accidentally importing loose files from the project root.

Pydantic is used in `models.py` for schema and field-level validation, such as required fields, supported step types, and positive volumes.

The `validator.py` module handles cross-field rules, such as duplicate sample wells or a dispense step referencing a reagent that does not exist. These checks need access to the full protocol, so they live outside the individual Pydantic models.

The CLI is built with Python's standard `argparse` module for now. That keeps the project beginner-friendly while still supporting a professional command-line interface.

## Running Tests

```bash
python3 -m pytest
```

The tests cover:

- YAML parsing
- Missing files
- Valid protocol behavior
- Invalid well names
- Duplicate sample wells
- Unknown reagent references
- Warning behavior for unusual incubation times
- JSON CLI output

## Development Workflow

This project is built in small milestone branches:

```bash
git checkout main
git pull
git checkout -b milestone-04-github-actions-ci
```

Each milestone should:

- Add one clear capability
- Include focused tests
- Update the README when behavior changes
- Be reviewed through a pull request before merging into `main`

Completed milestones:

- Milestone 1: YAML protocol validator CLI
- Milestone 2: JSON output
- Milestone 3: issue codes in validation reports
- Milestone 4: GitHub Actions CI
- Milestone 5: cumulative reagent volume validation
- Milestone 6: labeled synthetic evaluation fixtures
- Milestone 7: AI-assisted CLI proposals and evaluation

Current milestone:

- Milestone 8: FastAPI validation endpoint and Docker packaging

## Roadmap

Future ideas:

- Support additional plate formats, such as 384-well plates
- Add configurable validation policies
- Validate sample manifests from CSV files
- Export validation reports to JSON files
- Add AI-assisted protocol review summaries

## Phase 2 AI-assisted CLI

Run these commands from the repository root after installing the package with
`python3 -m pip install -e ".[dev]"`.

```bash
assay-validator fix examples/evaluation/pcr_setup_unknown_reagent.yaml
assay-validator fix examples/evaluation/pcr_setup_cumulative_shortage.yaml
assay-validator examples/valid_normalization_assay.yaml --json
python3 -m pytest
python3 -m assay_protocol_validator.evaluation
```

The `fix` command defaults to a scripted fake model. It validates the loaded
YAML first and skips the model when there are no errors, including when warnings
are present. Otherwise it sends structured issues, declared reagent names, and
unknown references to the model. The response must request human input or propose
one replacement of an unknown dispense reagent reference with a declared name.

The application checks the response format, target, and previous value before
applying the edit to a deep copy. It calls `validate_protocol_data()` on that copy
once and displays the proposed edit and candidate report. The original YAML file
is preserved. A passing candidate receives `accepted`; review the proposal before
manually applying it. A candidate with remaining errors receives `failed`.
Unsupported proposals receive `rejected`. Adapter failures receive `model_error`. Shortages request operator confirmation
of the actual available volume.

`fix` supports `--json`. Exit code 0 means `accepted` or `leave_unchanged`; code 1
means human input is needed, a proposal was rejected or failed, an adapter failed, or parsing failed.
The existing `assay-validator <protocol.yaml> --json` command remains available.
To validate a file literally named `fix`, use `./fix` as its path.

The evaluation runner reads `expected_assistant` labels from the manifest and
reports accepted corrections out of eligible corrections, correct unchanged and
human-input decisions, rejected or failed proposals, and expectation mismatches.
Acceptance in evaluation requires a valid candidate, the intended edit, and exact
preservation of unrelated fields. Cases without assistant labels are counted as
skipped. Reason wording is explanatory and is not scored. The runner exits with
code 1 if an expectation does not match.

These default results evaluate the fake model and application flow.

### Initial evaluation results

The developer's live run on November 17, 2026 used `gpt-6.1-terra` and matched
all three selected assistant expectations. The offline fake-model evaluation
also matched those expectations.

| Metric | Fake model | OpenAI live run |
| --- | --- | --- |
| Accepted corrections / eligible cases | 1 / 1 | 1 / 1 |
| Correct unchanged decisions / expected | 1 / 1 | 1 / 1 |
| Correct human-input decisions / expected | 1 / 1 | 1 / 1 |
| Rejected or failed proposals | 0 | 0 |
| Model errors | 0 | 0 |
| Expectation mismatches | 0 | 0 |

Seven fixtures have deterministic validation labels only and are skipped by the
assistant evaluation. This small initial evaluation demonstrates the selected
decision paths. Automated tests additionally exercise rejected proposals and
corrections that remain invalid. Live results can vary between runs.

### Optional OpenAI adapter

Install the optional SDK in your Python environment and set `OPENAI_API_KEY` in
the terminal environment before running live commands. The application reads the
variable directly. It does not load `.env` files.

```bash
python3 -m pip install -e ".[dev,openai]"
assay-validator fix examples/evaluation/pcr_setup_unknown_reagent.yaml --provider openai
assay-validator fix examples/evaluation/pcr_setup_cumulative_shortage.yaml --provider openai
python3 -m assay_protocol_validator.evaluation --provider openai
```

The default live model is `gpt-6.1-terra`. Set `OPENAI_MODEL` or pass `--model`
with `--provider openai` to select another model supporting Responses and
Structured Outputs. CLI selection takes precedence over the environment.

The adapter sends the validation report, declared reagent names, and unknown
references. It requests a Pydantic-structured decision using the Responses API,
then passes that decision through the same edit checks and revalidation as the
fake model. Evaluation labels are never sent to the model. Valid inputs skip
API calls and credential checks.

Each invalid case makes at most one API call, with a 30-second SDK timeout,
a 4096-token output limit, and automatic retries disabled. Refusals, incomplete
responses, missing credentials, and API failures produce a `model_error` outcome.
Malformed structured decisions are rejected. Responses use `store=False`.

Live runs require API access and incur provider usage charges. Evaluation output
identifies the provider and model and counts model errors separately. Run fake
and live evaluations separately to compare their results. Automated tests use
simulated API responses and require no API key.

API references are available in the [Structured Outputs guide](https://developers.openai.com/api/docs/guides/structured-outputs)
and [model documentation](https://developers.openai.com/api/docs/models/gpt-6.1-terra).

## Validation API

From the project root, activate your virtual environment and install the API and
test dependencies. Uvicorn serves the FastAPI application over HTTP.

```bash
source .venv/bin/activate
python3 -m pip install -e ".[dev,api]"
python3 -m uvicorn assay_protocol_validator.api:app --reload
```

Open `http://127.0.0.1:8000/docs` for interactive API documentation. In another
terminal, submit a protocol as a JSON object:

```bash
curl -i http://127.0.0.1:8000/validate \
  -H 'Content-Type: application/json' \
  --data '{
    "assay_name": "api_demo",
    "plate_type": "96_well",
    "samples": [{"id": "sample_001", "well": "A1", "volume_ul": 10, "donor_id": "synthetic_001"}],
    "reagents": [{"name": "demo_mix", "volume_ul": 20}],
    "steps": [{"type": "dispense", "reagent": "demo_mix", "destination": "all_wells", "volume_ul": 5}]
  }'
```

A valid protocol returns HTTP 200 with `protocol_name`, `status`, `errors`, and
`warnings`. Warnings alone preserve HTTP 200. An invalid protocol object returns
HTTP 422 with the same report structure. For example, changing the step's reagent
to `unknown_mix` returns an `UNKNOWN_REAGENT` error. Malformed JSON and request
bodies that are not JSON objects receive FastAPI's HTTP 422 `detail` response.
The endpoint runs `validate_protocol_data()` locally and requires no API key.

### AI-assisted suggestions

Send the same JSON protocol object to `POST /suggest` to request at most one
reagent-reference correction. For local use with OpenAI, install the adapter
with `python3 -m pip install -e ".[api,openai]"` and set `OPENAI_API_KEY`
before starting Uvicorn. A valid protocol skips the model call.

HTTP 200 returns an `outcome`, a `reason`, the `original_report`, and nullable
`edit`, `candidate_report`, and `revalidation` fields. A candidate gets
`revalidation: "pass"` when the deterministic validator accepts it and
`revalidation: "fail"` when the candidate still has validation errors.
`revalidation` is `null` when there was no candidate to check. Review the
proposal and report before changing the source protocol.

Run the HTTP interface tests with:

```bash
python3 -m pytest tests/test_api.py -v
```

### Run with Docker

Install and start a Docker-compatible runtime, then run these commands from the
repository root:

```bash
docker build -t assay-protocol-validator .
docker run --rm -p 127.0.0.1:8000:8000 assay-protocol-validator
```

Use the same curl request and documentation URL above. Stop a local Uvicorn
server before starting the container if it already occupies port 8000. Press
Ctrl+C to stop the container; `--rm` removes the stopped container.

The Dockerfile starts from Python 3.13 slim, sets `/app` as its working directory,
and enables immediate Python log output. It copies the package metadata and
source, then installs the package with its API and OpenAI dependencies. The
server runs as user 10001. `EXPOSE 8000` documents the container port, while `-p` maps it to the
host. Uvicorn listens on `0.0.0.0` inside the container so that mapping can reach
it. The example binds the host port to `127.0.0.1` for local development.
Docker checks `GET /health`, which returns `{"status":"ok"}` when the API is
serving requests.

To try `/suggest` in the container, add `-e OPENAI_API_KEY` to `docker run`
after exporting the key in your shell.

## Deploy to Amazon ECR

Use AWS CLI v2 and Docker. Confirm the AWS account and its permitted ECR region
first. This exercise used US East (Ohio), `us-east-2`, the region assigned to the
AWS project. An organization-level region restriction can override the IAM
user's policy. [AWS project regions](https://docs.aws.amazon.com/accounts/latest/reference/project-regions.html)

### Set up the lab identity and start an MFA session

Create the `assay-ecr-lab` IAM user for programmatic access. In AWS CloudShell,
run `aws sts get-caller-identity` to verify you're in the lab account with an
identity that can manage its IAM users. Generate the authenticator enrollment
QR code and save the device ARN the command prints.

```bash
(
  umask 077
  aws iam create-virtual-mfa-device \
    --virtual-mfa-device-name assay-ecr-lab-mfa \
    --bootstrap-method QRCodePNG \
    --outfile assay-ecr-lab-mfa.png \
    --query 'VirtualMFADevice.SerialNumber' \
    --output text
)
```

Use **CloudShell → Actions → Download file** to download the PNG and scan it
privately. Run the following block in CloudShell. Paste the full device ARN,
then enter two consecutive six-digit codes as the authenticator rotates.
[AWS CLI MFA enrollment](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_mfa_enable_cliapi.html)

```bash
(
  read -r -p 'MFA device ARN: ' mfa_arn || exit 1
  read -r -s -p 'Current six-digit code: ' code1 || exit 1
  printf '\n'
  read -r -s -p 'Next six-digit code: ' code2 || exit 1
  printf '\n'
  aws iam enable-mfa-device \
    --user-name assay-ecr-lab \
    --serial-number "$mfa_arn" \
    --authentication-code1 "$code1" \
    --authentication-code2 "$code2"
)

aws iam list-mfa-devices --user-name assay-ecr-lab \
  --query 'MFADevices[].SerialNumber' --output text
```

Confirm the device ARN appears in the list, then remove the enrollment PNG
from CloudShell and your local downloads.

An IAM administrator attaches the `AssayEcrLab` inline policy to the lab user.
Scope the push permissions plus `ecr:CreateRepository`,
`ecr:DescribeRepositories`, and `ecr:DescribeImages` to
`arn:aws:ecr:us-east-2:YOUR_ACCOUNT_ID:repository/assay-protocol-validator`.
Grant `ecr:GetAuthorizationToken` separately with `Resource` set to `*` and a
`StringEquals` condition on `aws:RequestedRegion` for `us-east-2`. In both
statements require MFA with
`"Bool": {"aws:MultiFactorAuthPresent": "true"}` in `Condition`.
[ECR push permissions](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-push-iam.html)

Create an access key for the lab user and enter it locally with `aws configure`.
Use the full MFA device ARN ending in `:mfa/assay-ecr-lab-mfa` and enter one fresh
authenticator code when prompted. Re-run `mfa-login` when the session expires.

```bash
aws configure --profile assay-iam
aws configure mfa-login \
  --profile assay-iam \
  --serial-number 'YOUR_MFA_DEVICE_ARN' \
  --update-profile assay-ecr

region=us-east-2
repository=assay-protocol-validator
aws sts get-caller-identity --profile assay-ecr --region "$region"
```

Check that `Account` matches your lab account and `Arn` ends in
`:user/assay-ecr-lab`. [AWS CLI MFA login](https://docs.aws.amazon.com/cli/latest/reference/configure/mfa-login.html)

### Create the private repository

Run this once with the temporary `assay-ecr` profile. Copy the repository URI
it prints. If the repository already exists, retrieve the URI with
`aws ecr describe-repositories --profile assay-ecr --region "$region" --repository-names "$repository" --query 'repositories[0].repositoryUri' --output text`.

```bash
aws ecr create-repository \
  --profile assay-ecr \
  --region "$region" \
  --repository-name "$repository" \
  --query 'repository.repositoryUri' \
  --output text
```

### Build, log in, and push

From the repo root in the same terminal, paste the repository URI and choose the
commit to publish. The lab used `6773035`, the tested head of PR #7. `git archive`
sends the committed files to Docker, so local edits stay out of the build.

```bash
repository_uri='PASTE_REPOSITORY_URI_HERE'
commit=6773035
tag=$(git rev-parse --short "$commit")
image="$repository_uri:$tag"

git archive "$commit" | docker build --tag "$image" -
```

The AWS CLI uses the MFA session to request an ECR token. Pass it directly to
Docker and confirm `Login Succeeded` before pushing the image.

```bash
registry=${repository_uri%%/*}
aws ecr get-login-password --profile assay-ecr --region "$region" \
  | docker login --username AWS --password-stdin "$registry"
```

```bash
docker push "$image"
```

### Verify the published digest

Query ECR for the commit tag and compare the returned `sha256:` digest with the
digest from `docker push`.

```bash
aws ecr describe-images \
  --profile assay-ecr \
  --region "$region" \
  --repository-name "$repository" \
  --image-ids "imageTag=$tag" \
  --query 'imageDetails[0].imageDigest' \
  --output text
```

For tag `6773035`, both commands reported
`sha256:c84b1c2753138a68195ffde4007aef6a40eb65e606d4d2dc7a5583aa126708a7`.
For a later build, compare the digests from that push and its ECR lookup.
