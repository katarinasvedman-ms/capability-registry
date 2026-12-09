# Architecture and governance

```text
contract + review -> catalog -> policy filter -> selection -> runtime adapter
                                                               |
                                                      trusted approval
                                                               |
                                                     MAF lease middleware
                                                               |
                                     gateway/verifier -> pinned tool -> backend
```

## Separate responsibilities

The contract describes a capability. The registry core lists eligible entries,
resolves immutable pins and records outcomes. Selectors consume metadata,
never skill or tool bodies. A model can choose only from the policy-filtered
shortlist and cannot create approval or access.

The Copilot SDK adapter materializes selected skills in temporary directories.
The MAF adapter handles final tool invocation. Application policy and caller
context belong outside the shared registry core.

## Exact-call leases

MAF middleware evaluates deterministic policy before signing a short-lived
lease. A lease binds capability identity/version, registry pin, canonical
inputs, caller, task and approver. Mutating any bound field invalidates it.
Key Vault performs signing; private signing keys do not belong in application
configuration.

Gateway and backend independently validate the lease. Atomic inserts into
separate Azure Table partitions consume the nonce at each boundary; a
duplicate insert rejects replay. Use durable storage rather than an in-memory
nonce set in deployed services.

Read-only general capabilities need not require a lease. Privileged reads and
side-effecting operations follow the policy in `governance/policy/default.yaml`.
Missing approval fails closed where the policy requires it.

## Gateway paths

The reference `/mcp` gateway validates the caller, evaluates the exact call,
verifies/consumes its lease and forwards through a pinned Toolbox binding.
It passes a gateway-identity assertion for independent backend enforcement.

For Azure AI Gateway, configure each upstream ToolServer to point at the
verifier's `/provider/mcp/general` or `/provider/mcp/privileged` endpoint.
Only configured trusted upstream identities may call these endpoints.
The original caller is recovered from the signed lease, not from the
upstream transport identity.

The verifier strips `_capability_lease` from business arguments and validates
the exact lease. The consumer's `/execution-assertions` endpoint independently
verifies it before signing a distinct, at-most-30-second execution assertion.
The backend requires that assertion and its matching lease; a transport
identity or lease alone is insufficient on this path.

Use `/provider/leases` and `/provider/responses` for the provider integration;
`/leases` and `/responses` demonstrate the reference path. These consumer
endpoints use a deterministic sample client. Their synthetic `approved` flag
must be replaced with a trusted approval decision for production use.

The A2A example follows the same contract and lease checks through `/handoff`
and `/a2a`. Existing external handoff implementations can use the adapter
boundary without adopting these sample HTTP endpoints.

## Deployment boundaries

Keep consumer, verifier and backend as separate applications and identities.
Configure callers, permissions, scopes, upstream identities and trust tiers
from trusted deployment configuration. Do not accept those grants from model
output or request text.

Application checks are not network isolation. Configure your own ingress,
private networking, identity grants, secret handling and monitoring.
The repository does not provision infrastructure or establish production
readiness for a deployment.
