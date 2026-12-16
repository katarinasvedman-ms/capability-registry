# Agent Boundary setup

Use Python 3.13, PowerShell and pip 25.1+ from the repository root.

## Core and Copilot SDK

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements.lock -e ".[copilot]" --group dev
.\.venv\Scripts\python.exe -m tools.validate_catalog --offline --bindings catalog\bindings.json
.\.venv\Scripts\python.exe -m tools.validate_catalog --offline --catalog catalog\catalog-synthetic-1k.json --report .artifacts\lint-synthetic.json --quiet
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
```

The offline path checks retained fixtures and synthetic examples using injected
transports, not live Azure resources. Tests requiring optional MAF dependencies
skip in this environment.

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

1. Keep committed catalogs, bindings and project tiers as reusable examples.
   Store deployment-specific copies outside source control, for example
   `.artifacts\deployment\bindings.json` and
   `.artifacts\deployment\project-tiers.json` (both ignored by Git).
   Supply explicit paths rather than changing the tracked defaults. Do not
   deploy the placeholder bindings.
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

For reference services, set the existing `catalog_path` and `bindings_path`
fields in private `GOV_CONFIG` to your matching catalog and binding files.
Local files are never loaded implicitly. To check a private binding/tier pair
against the retained catalog without contacting Azure:

```powershell
.\.venv\Scripts\python.exe -m tools.validate_catalog --offline --catalog catalog\catalog.json --bindings .artifacts\deployment\bindings.json --project-tiers .artifacts\deployment\project-tiers.json
```

Changing an endpoint does not change numeric Toolbox/member version pins or
pinned tool/skill names. Preserve those unless deliberately promoting a
different deployment; the project must still match its declared trust tier.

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
Selection inference uses Responses with strict structured output; remove any
legacy non-null `seed` setting, which Responses does not support. No Chat
Completions fallback is performed.
