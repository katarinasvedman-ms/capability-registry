# Setup

Use Python 3.13, PowerShell and pip 25.1+ from the repository root.

## Core and Copilot SDK

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements.lock -e ".[copilot]" --group dev
.\.venv\Scripts\python.exe -m tools.validate_catalog --offline --bindings catalog\bindings.json
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
```

The offline path uses synthetic examples and injected transports, not live
Azure resources. Tests requiring optional MAF dependencies skip in this
environment.

## MAF and governance

Keep the two runtime dependency sets in separate environments:

```powershell
python -m venv .venv-maf
.\.venv-maf\Scripts\python.exe -m pip install -c requirements-maf.lock -e ".[maf,governance]" --group dev
.\.venv-maf\Scripts\python.exe -m pytest -q tests\test_governance_lease.py tests\test_governance_gateway.py tests\test_gateway_profile.py tests\test_gateway_scope.py
```

These checks use local signing keys, synthetic identities and mock HTTP
transports. They do not authenticate to Azure or make business changes.

## Configure your own deployment

There is no automatic cloud provisioning command. Supply your own Foundry
projects and pinned Toolbox versions, Entra applications/managed identities,
Key Vault signing key, Azure Table replay ledger and application hosting.

1. Replace `catalog/catalog.json`, `catalog/bindings.json` and
   `catalog/project-tiers.json`, or supply explicit paths. Do not deploy the
   placeholder bindings.
2. Assign actual owners and reviewers. Obtain real reviews and set
   `approval_scope` to `production` only when those reviews are complete.
3. Configure the reference services using the shape in
   `examples/runtime.example.json`. Provide the JSON as `GOV_CONFIG`, and
   choose `SERVICE=consumer`, `gateway` or `mock`.
4. Configure each service identity's minimum required resource access,
   gateway audiences, caller permissions and trust tiers. Supply a trusted
   approval integration before allowing real side effects.

The service entry point is:

```powershell
.\.venv-maf\Scripts\python.exe -m tools.serve_governance
```

It listens on port 8088. Readiness is available at `/readiness`; readiness
does not validate your deployment's authorization or network boundaries.

Validate a configured catalog without contacting Azure:

```powershell
.\.venv\Scripts\python.exe -m tools.validate_catalog --offline --ready --catalog C:\config\catalog.json --bindings C:\config\bindings.json --project-tiers C:\config\project-tiers.json
```

Add `--live` instead of `--offline` only when you explicitly intend to resolve
the configured pins using your Azure CLI identity. Live validation does not
publish versions or invoke business tools. Treat its output as private
operational data; the default output path is ignored.

The optional decision model is configured under `selection` in `GOV_CONFIG`.
Supply `project_endpoint`, `deployment`, `model`, `model_version`,
`minimum_request_interval_seconds`, `max_requests`, `temperature`,
`max_output_tokens` and `timeout_seconds`. Without explicit model settings,
the consumer permits static/BM25 selection but rejects model mode.

Selection inference now uses the trusted Foundry project's Responses API,
not Chat Completions or a sandbox gateway route. Set `project_endpoint` to
the HTTPS project base, for example
`https://example.services.ai.azure.com/api/projects/example` (no trailing slash);
the client appends `/openai/v1/responses`. Configure a deployment that supports
Responses, strict JSON Schema output through `text.format`, `store=false`,
`max_output_tokens` and the configured `temperature`. Keep `model` and
`model_version` aligned with that deployment; its alias, model name or
model-version name must match the returned model identity.

Remove any legacy non-null `seed`: it is rejected before authentication or a
request. Omitted or null `seed` is not sent. Chat-only settings such as
`messages`, `response_format` and `max_tokens` are not selector configuration
fields; use the documented settings above. Unsupported deployment parameters
or HTTP errors fail the request; they are not silently removed or retried.
Incomplete, refused or malformed output fails closed. There is no Chat
Completions fallback. Static/BM25 selection and policy filtering are unchanged.
This migration requires operator verification of deployment support, not an
automatic cloud configuration change.
