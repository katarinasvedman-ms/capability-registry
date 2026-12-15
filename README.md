# Agent Boundary

A Python solution accelerator for discovering and safely consuming reusable
tools, skills, agents and workflows through a shared capability contract.

The registry answers three separate questions:

- **What is available?** Contract metadata describes capabilities, ownership,
  applicability, lifecycle and approval.
- **What may this caller select?** Deterministic policy filters precede static
  selection, BM25 ranking or an explicitly configured decision model.
- **May this exact call execute?** Signed, short-lived, single-use leases bind
  side-effecting calls to a capability, version, caller, task and inputs.

## Components

| Directory | Responsibility |
| --- | --- |
| `contracts` | JSON Schema for the common capability contract |
| `catalog` | Migrated contract fixtures, scoped synthetic catalog, reference examples and bindings |
| `selection` | Policy-first static selection, BM25 and optional model selection |
| `adapters` | Shared registry/transport, Copilot SDK skill provider, MAF invocation and Freehand shell bridge |
| `governance` | Approval policy, signed leases, execution assertions and replay protection |
| `consumer` | Reference MAF consumer and deterministic demonstration endpoints |
| `gateway` | Reference gateway and Azure AI Gateway verifier integration |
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

Replace the sample catalog and bindings with your own capabilities, explicit
owners, reviews, deployment endpoints and immutable version pins. Configure
trusted caller identities and their permissions separately from user input.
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

Two execution paths share the same lease contract:

1. A reference gateway forwards using the caller's Foundry authorization.
2. Azure AI Gateway authenticates the upstream hop; a verifier validates the
   original caller's lease and obtains a distinct execution assertion before
   invoking the backend.

Read [architecture](docs/governance-design.md), [the contract](docs/contract.md)
and [integration notes](docs/toolbox-conventions.md) before connecting real
systems. `examples/runtime.example.json` documents the reference applications'
configuration shape using placeholders.

## Freehand reference

The [pinned Freehand reference](docs/changes/03-freehand-reference.md) keeps the
official runtime's native shell and context/cost meter. Its thin adapter reuses
the registry and lease verifier; authorization and network isolation remain
outside the agent. `tools.prepare_freehand` builds a credential-free local
bundle, not a cloud deployment.

## Scope and limitations

This is an accelerator, not a packaged production service. It has no
one-command Azure deployment, production approval UI, tenant onboarding or
network-isolation configuration. The runtime examples use Azure Container
Apps-compatible HTTP services, Key Vault signing and Azure Table replay
protection; provision and secure those resources through your own infrastructure.

Static selection is the consumer default. Model mode is opt-in and cannot
widen the policy-filtered shortlist. Skills are materialized in temporary
session directories because multi-file SDK skills require files.

Never commit credentials, private telemetry or customer data. No licence file
is included; do not assume open-source reuse terms.
