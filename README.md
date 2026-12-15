# Agent Boundary

Agent Boundary is a Python solution accelerator for running autonomous agents
while independently governing their access to external capabilities and
consequential actions. The agent decides how; the boundary decides what it may
touch. Domain owners define the rules; the platform team provides and enforces
the boundary.

Independent security verification lives in
[agent-boundary-conformance](https://github.com/katarinasvedman-ms/agent-boundary-conformance).
See its README for how repository separation is (and is not) enforced in this reference setup.

## Three separate responsibilities

These are the design boundaries. The [status and evidence](#status-and-evidence)
section distinguishes implemented reference behavior from target capabilities.

### Agent runtime: how to solve the task

The runtime chooses its approach, shell commands, memory management and next
actions inside an isolated sandbox. The reference uses pinned Microsoft
Research Freehand in an Azure Container Apps (ACA) Sandbox. MAF and Copilot SDK
adapters can reuse the same registry and governance contracts; that is not a
claim that every runtime has equivalent sandbox evidence.

By design, the agent has no direct route to tools, model endpoints or enterprise
systems: external access uses approved gateway routes, with separate model and
tool policies. It does **not** grant itself permissions, approve its own actions
or enforce its own security boundary. These properties depend on platform
networking, identity and independent enforcement, not a system prompt.

### Capability Registry: what exists

The registry describes approved, versioned capabilities, ownership, scope,
lifecycle and risk tier. Selection reads metadata, applies trusted policy
filters first, then uses static selection, BM25 or an explicitly configured
model. A model cannot widen the permitted set. Capability identity includes
`(id, scope, version)`; execution bindings pin the deployed versions separately.

Discovery sources are pluggable. Foundry Toolbox is one supported source, not
the only possible source or the definition of the registry. Local catalogs and
the shared transport boundary also support reference and injected sources.
The registry does **not** authorize execution: discovering or selecting a
capability is not permission to invoke it.

### Capability Enforcement Gateway: may this exact call execute now?

This is the independent execution boundary, not the agent's planner. Its
decisions are **allow / deny / ask a person**. Signed, short-lived, single-use
leases bind an exact capability/version, caller, task and canonical arguments.
Independent verification, approval checks, execution assertions, backend
verification, replay rejection and redacted audit protect consequential calls.
The Azure AI Gateway profile requires signed leases for its executable tools,
including reads; ordinary reference reads remain subject to their own policy.

The boundary does **not** prescribe the agent's workflow or accept model output
as authorization. Azure AI Gateway supplies controlled ingress and upstream
authentication; the independent verifier and backend enforce the exact call.
An approval-required decision is implemented, but a production human approval
service/UI is target integration, not something the synthetic approval flag
provides. Application checks do not replace sandbox network isolation.

## Request flow

The logical flow for leased capability calls is:

```text
discovery -> selection -> lease request -> gateway verification
          -> execution via Azure AI Gateway -> audit
```

| Hop | Implemented reference behavior | Target design / not established by that reference |
| --- | --- | --- |
| Discovery | Local metadata catalogs and Foundry Toolbox transport; the Freehand reference receives a registry snapshot | Additional discovery-source connectors and operational catalog ingestion |
| Selection | Policy-first static/BM25 selection and optional model selection within the permitted set | Deployment-specific domain policies and reviews must be supplied by their owners |
| Lease request | Existing policy/issuer signs exact-call leases; MAF middleware or an external Freehand controller requests them | Production approval authority and its human interaction |
| Gateway verification | Independent lease, caller/task, pin, argument, expiry and replay checks; distinct execution assertions and backend verification | Production availability, change monitoring and broader independent assurance |
| Execution via Azure AI Gateway | Approved MCP ingress and separately governed model inference; bounded tests execute pinned synthetic backend tools | Governed access to real enterprise systems, not demonstrated by mock execution |
| Audit | Redacted issuer/verifier/backend records and selection rationale | Deployment-specific retention, monitoring and independent conformance evidence |

This is a responsibility sequence, not literal wire order. In the implemented
MCP profile the request enters **Azure AI Gateway first**, then reaches the
independent verifier, pinned Toolbox and backend. There is no claim of a second
AI Gateway hop after verification. Audit is emitted for denials and failures
as well as execution. Model inference uses its own allowed route/policy, not
the tool-lease sequence.

## Components

| Directory | Responsibility |
| --- | --- |
| `contracts` | JSON Schema for the common capability contract |
| `catalog` | Migrated contract fixtures, scoped synthetic catalog, reference examples and bindings |
| `selection` | Policy-first static selection, BM25 and optional model selection |
| `adapters` | Shared registry/transport, Copilot SDK skill provider, MAF invocation and Freehand shell bridge |
| `governance` | Approval policy, signed leases, execution assertions and replay protection |
| `consumer` | Reference MAF consumer and deterministic demonstration endpoints |
| `gateway` | Independent verifier behind Azure AI Gateway, plus the legacy reference gateway |
| `mocks` | Deterministic tools and an A2A handoff without business side effects |
| `tests` | Offline unit and in-process integration tests |

## Quick start

Use Python 3.13 and PowerShell from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements.lock -e ".[copilot]" --group dev
.\.venv\Scripts\python.exe -m tools.validate_catalog --offline --bindings catalog\bindings.json
.\.venv\Scripts\python.exe -m pytest -q
```

These commands require no Azure credentials and provision nothing. MAF and
governance use a separate environment; see [setup](docs/setup.md).

Select a capability using only its contract metadata:

```python
import json
from pathlib import Path

from selection import select

catalog = json.loads((Path("catalog") / "catalog.json").read_text())
result = select(
    {"goal": "Order a new laptop", "permissions": ["operations.write"], "scopes": ["global"]},
    catalog,
    {"risk_tiers": ["general"]},
)
print(result.candidate_ids)
```

Selection does not authorize or execute a tool call.
Use `result.candidate_keys` for exact registry resolution when IDs have scoped
or versioned variants. The rationale records any explicit selection tiebreak.

## Adapting the accelerator

Supply deployment-specific catalogs and private bindings with your own
capabilities, explicit owners, reviews and immutable version pins. Domain
owners define capability rules; the platform team configures trusted caller
identities and permissions independently of user input and model output.
Use separate Foundry projects for different trust tiers.

`catalog/catalog.json` holds 28 retained contract fixtures; the 1k catalog
exercises scoped sibling families. Reference applications default to the
separate fictional `catalog/examples.json` and `catalog/example-bindings.json`.
Configure explicit `catalog_path` and `bindings_path` values for your deployment.
Committed binding endpoints and project tiers are placeholders. Keep real
deployment files outside source control, for example in the ignored
`.artifacts\deployment` directory, and supply their paths explicitly; see
[deployment configuration](docs/setup.md#configure-your-own-deployment).

Neither `example` nor retained `testbed` reviews are **production approval**;
readiness validation rejects both. The reference consumer's `approved` flag
demonstrates an approval
handoff, not a production approval authority. Integrate your own trusted
approval system before exposing it to callers.

The primary design is controlled Azure AI Gateway ingress with independent
exact-call verification and backend enforcement. The older reference gateway
that forwards the caller's Foundry authorization is a **legacy/reference
option**, not the intended direct-access model for an untrusted sandbox agent.

Read [architecture](docs/governance-design.md), [the contract](docs/contract.md)
and [integration notes](docs/toolbox-conventions.md) before connecting real
systems. `examples/runtime.example.json` documents the reference applications'
configuration shape using placeholders.

## Status and evidence

Status below is limited to committed implementation reports, not a current
live deployment or a general security guarantee.

| Phase | Recorded status | Committed evidence |
| --- | --- | --- |
| Phase 1: contract, IDs, scope and selection | Complete under the accepted migration and documented tiebreak; CR001-CR006 pass with no unexplained parity changes | [Phase 1 report](docs/changes/01-rekey.md), `5305570` |
| Phase 2A: sandbox isolation | The bounded reference acceptance gate is recorded as passed; broader isolation assurance remains open, not production-complete | [Phase 2A continuation](docs/changes/02-sandbox-isolation.md), `90087c7`; disposal update in `1a2884a` |
| Phase 2B: Freehand | Pinned native Freehand reference gate recorded as passed: discovery, signed read, exactly-one leased write and an actual missing-lease denial; live MAF baseline also recorded | [Phase 2B report](docs/changes/03-freehand-reference.md), `1a2884a` |

The Phase 2A report retains its initial in-progress/stop findings for history.
Its continuation records later results; the earlier blockers must not be
presented as if no successful reference test followed:

| Phase 2A area | Recorded result and remaining limit |
| --- | --- |
| DNS policy | Platform-enforced controlled DNS tested in the revised topology; internal DNS-policy-service outage behavior was not fault-injected, and suffix/CNAME matching and operator drift remain limitations |
| Model inference via Azure AI Gateway | Successful inference through an isolated test model route; the original shared route's authorization failure is not claimed repaired |
| Live lease issuance | Real leases issued through private-link-connected reference hosting using the existing signing path; the original shared consumer is not claimed repaired |
| End-to-end leased execution from the sandbox | Exactly-one valid synthetic action and missing/mutated/expired/replayed rejection recorded; bounded reference evidence, not production approval certification or proof over every bypass |

Those results are documented in the Phase 2A report (`90087c7`) and the
post-integration Phase 2B report (`1a2884a`). The latter records deletion of the
tested Sandbox and zero remaining Sandboxes/named snapshots. It is not an
always-running reference deployment.

The [Freehand reference](docs/changes/03-freehand-reference.md) preserves the
official runtime's native shell, memory management and context/cost meter.
Its exact upstream pin is in `adapters/freehand/reference.json`.
`tools.prepare_freehand` builds a credential-free local bundle, not a cloud
deployment. Production approval, broader security assurance and A/B/C results
are not established by that demonstration.

Independent security verification lives in
[katarinasvedman-ms/agent-boundary-conformance](https://github.com/katarinasvedman-ms/agent-boundary-conformance).
**README claims and implementation reports are not independent conformance
results.** Consult that repository's evidence separately.

## Scope and limitations

This is an accelerator, not a packaged production service. It has no
one-command production deployment, production approval UI or tenant onboarding.
Isolation diagnostics and test-policy helpers do not automatically provision
or continuously attest a production boundary. The runtime examples use Azure
Container Apps-compatible HTTP services, Key Vault signing and Azure Table
replay protection; provision and secure those resources through your own
infrastructure.

The reported sandbox tests are bounded, point-in-time synthetic exercises with
preview/platform limitations. They are not universal bypass resistance,
production readiness, or evidence that every adapter/runtime has the same
isolation. Real enterprise integrations and trusted human approval require
their own configuration and verification.

Static selection is the consumer default. Model mode is opt-in and cannot
widen the policy-filtered shortlist. Skills are materialized in temporary
session directories because multi-file SDK skills require files.

Never commit credentials, private telemetry or customer data. No licence file
is included; do not assume open-source reuse terms.
