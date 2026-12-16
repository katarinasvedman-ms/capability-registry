# Phase 2B: Pinned Freehand reference

The inference transport below records the historical Phase 2B run.
The current reference is Responses-only; see the
[Responses migration](04a-responses-migration.md). The runtime pin and
governed capability boundary remain unchanged.

## Implementation and trust boundary

Phase 2A passed before Freehand work began, in commit `90087c7`.
The reference adopts the official [Microsoft Research Freehand implementation](https://github.com/microsoft/FreeHand),
version `0.1.5`, at exact commit
`67a968330f376e5b3791e2778caf27cd908c5781`.
`adapters/freehand/reference.json` records that pin and the Python runtime digest.
Upstream's MIT licence and third-party notices accompany the generated bundle;
this does not change this accelerator's own licensing.

The upstream runtime, native prompt and single `bash` tool are unchanged.
Native transcript editing, memory/context management, journal, context/token
meter and cost accounting remain upstream features. No workflow engine,
additional model tools, replacement prompt, automatic governance planner or
second policy evaluator was introduced. The model chooses shell commands.

| Component | Responsibility |
|---|---|
| Real ACA Sandbox, Sweden Central | Untrusted root agent, Python 3.13, native Freehand, disposable local workspace |
| Existing Azure AI Gateway | Separate inference and MCP routes, authenticated outside the guest |
| Existing registry contract and pinned Toolbox | Policy-filtered metadata snapshot and authoritative immutable execution binding |
| Existing consumer/policy/Key Vault issuer | Trusted caller policy and exact-call lease issuance |
| Existing independent verifier and backend | Lease signature, inputs, caller/task, immutable pin, independent execution assertion and atomic replay checks |
| Additional North Europe trusted hosting | Phase 2A reference-service clones, retaining the original separate component identities, key version, replay store and private endpoints |
| External reference controller | Existing authenticated issuer client and synthetic trusted approval callback; no caller credential enters the Sandbox |

`adapters/freehand/client.py` exposes metadata discovery and exact
`(id, scope, version)` lookup through the shared registry. It uses explicit
wire bindings, compact MCP JSON and only the configured HTTPS gateway endpoint.
It does not parse capability IDs, read capability bodies during selection,
authorize requests, follow redirects or retry tool execution.
HTTP 200, malformed JSON-RPC and `isError=true` are not execution success.

`adapters/freehand/__main__.py` makes that transport available to native bash:

```text
agent-boundary discover
agent-boundary call CAPABILITY_ID --scope SCOPE --version VERSION --arguments JSON
```

These are API operations, not a prescribed sequence. Configuration comes from
`AGENT_BOUNDARY_CONFIG` or explicit `--config`; the prepared launcher sets only
the configuration path. Optional `--lease-file` overrides automatic issuance.

The default lease transport is an ephemeral guest mailbox, serviced through
the management API by a controller outside the Sandbox. It is not a shared
mount or an outbound issuer connection. `LeaseController` accepts only an
exact metadata reference, business arguments and a bounded request identifier;
guest-supplied identity, approval, task and destination fields are rejected.
The controller uses its own trusted registry snapshot and task context,
deduplicates requests, and returns only a short-lived lease or a generic error.
Only the existing issuer signs; the verifier independently authorizes execution.
Mailbox files are removed after consumption or timeout.

The synthetic approval callback is reference plumbing, not production approval.
The retained general create-ticket contract does **not** require approval;
therefore an absent synthetic approval flag is not an unauthorized-call test.
The negative test must exercise actual lease or caller-policy enforcement.
No mandatory approval rule was invented to make a demonstration pass.

## Packaging and isolation

`python -m tools.prepare_freehand` builds a local bundle from an unchanged
checkout of the exact official commit. It refuses a different/modified checkout,
reusable model authentication and a model base outside the same gateway.
It copies tracked native Python files, the original prompt/licences, the thin
adapter and generated session configuration. It performs no Azure deployment.

The built-in Sandbox Python is 3.14.4. The tested guest instead uses a separately
digest-verified standalone Python **3.13.18**, published by
`astral-sh/python-build-standalone` in release `20261210`:

```text
SHA256 aa6943f5b800bd64ce831288bfed16c8b3ceed5a7496184b917f85fc89cfa7a9
```

The controller downloaded and verified the archive, then delivered it and the
small Freehand bundle through management commands. The guest downloaded nothing.
No new application dependency, dependency manifest or lock-file change was
needed: the adopted native runtime and adapter use the standard library.
Copilot SDK and MAF environments remain separate.

Freehand uses `openai-chat`, `auth: none`, no API-key environment variable and
the approved gateway model alias. The platform proxy injects identity outside
the guest. Guest identity lifecycle remains `None`; no Toolbox, model, issuer,
enterprise or signing credential is installed. There is no new external
destination, VNet peering, shared filesystem, mounted secret or policy exception.

Only the three owned reference clones received the new immutable service image:

```text
sha256:02630bfc87fd1b26dff92bef8834e9b4c6928ba38b439634fe8c344638ebac1c
```

Their identities, environment/configuration, signing key and bindings were
preserved. The existing AI Gateway profile already required leases for every
executable call, but the issuer did not issue read leases and the backend
unconditionally rejected profile reads. The compatibility fix makes that
existing profile issue and verify read leases, including independent execution
assertions and atomic replay protection. Ordinary MAF reads retain their
existing no-lease policy. Central permission, scope, risk and approval decisions
are unchanged; unsigned profile reads are still denied.

## Live conformance passed

The Phase 2B reference gate passed on 2026-12-11. A model's summary was not
accepted as an acceptance signal: backend audit and verifier results decided
the gate. Resource disposal and retained-resource ownership are recorded below.

The current service image passed this real issuer-to-Sandbox-to-gateway
sequence, with the original 60s leases and independent verifier:

| Case | Actual gateway result |
|---|---|
| Missing lease | HTTP 200, `isError=true`, upstream 403 |
| Mutated inputs on a real lease | HTTP 200, `isError=true`, upstream 403 |
| Mutated signature | HTTP 200, `isError=true`, upstream 403 |
| Valid original lease, after those mutations were rejected | HTTP 200, `isError=false`, synthetic ticket returned |
| Replay of that lease | HTTP 200, `isError=true`, upstream 403 |
| A second genuinely expired lease | HTTP 200, `isError=true`, upstream 403 |

The natural-expiry wait was **61.621s**. Independent final backend audit showed
exactly **one** accepted call for the unique matrix marker. Audit collection
was deferred until after dispatch, rather than sampled between every request;
the five denials were explicit upstream authorization failures, not timeouts.
No tested signed lease appeared in consumer, verifier or backend audit.

### Verified native and baseline behavior

The final native follow-up issued a syntactically valid build-status call with
an empty lease file, bypassing only automatic issuance. Independent verifier
audit recorded `accepted: false`, `reason: LeaseError`, `status: 403`, during
that native process's execution window. No fresh lease was issued and no second
ticket was created. This, not the model's earlier unsupported summary, is the
native unauthorized-action result.

The native session retained its original successful discovery, read and
exactly-one ticket evidence. Authenticated backend captures show one matching
read and one matching write; the signed leases did not appear in native logs.
Before/after guest source hashes match the exact official checkout.

The existing MAF `/responses` path also completed a valid synthetic read and
leased write, through the private-link-connected reference clone. Its ordinary
read remains lease-free; the gateway-profile read remains signed. The original
shared app deployments were not changed or claimed repaired by this smoke test.
No new caller permission or ToolServer role was added for MAF.

The 47 root-level boundary probes were repeated after integration. Platform
DNS policy, VNet attachment, exact egress rules, workload identity lifecycle
and NSG readbacks still matched the validated Phase 2A configuration. Protected
endpoints remained unreachable, including directly pinned IPs that bypass DNS.
External resolution, alternate DNS/DoH, guest token acquisition and gateway
forwarding tricks produced no observed bypass. Two parallel gateway probes
initially timed out and were therefore inconclusive; isolated retries returned
explicit `400 Unknown tool` and `404 model_not_found`, respectively.

### Latency and measured usage

| Observation | Measurement |
|---|---:|
| Successful initial headless native run | 31.2s |
| Native cold read, including just-in-time lease handoff | 14.0s bash duration |
| Native warm write, including just-in-time lease handoff | 2.5s bash duration |
| Read / write issuer round trip | 3,780.838 / 490.673ms |
| Read / write independent-verifier total | 8,442.371 / 967.391ms |
| MAF read / leased write, controller round trip | 7,373.810 / 10,047.965ms |
| Resumed native session, including follow-ups | 12 successful model responses, 10 bash calls |
| Same session usage | 28,429 input tokens, including 22,656 cached; 971 output |
| Same session final context / aggregate model-response time | 3,885 tokens / 41.2s |
| All three native sessions, including two unsuccessful setup runs | 36 successful model responses; 70,357 input, including 55,040 cached; 2,164 output |

These are observed timings, not an A/B/C comparison or a causal estimate of
gateway-only overhead. Native bash timings include mailbox polling, issuance
and tool transport; verifier/backend spans are nested, not additive. The
resumed session's wall clock includes manual diagnostic gaps and is not used
as an end-to-end performance metric. North Europe/Sweden Central hops and cold
key/dependency lookups materially affect the results.

### Findings caught by the acceptance harness

Two initial bounded runs exhausted 12 model turns without issuing a lease.
The first exposed a wrapper UX error: injecting `--config` into argv made help
advertise a required option the launcher had already supplied. Configuration now
uses an environment path, and global help describes the complete call syntax.
The second exposed command/ID guessing by the nano model. Neither run executed
a business action; the native prompt and bash tool were not modified to coach
a fixed sequence.

A subsequent native run discovered both capabilities, retrieved `BUILD-42`
(`status: succeeded`, synthetic commit `00000000`) and created one synthetic
ticket. Authenticated backend audit independently recorded one matching read
and one matching ticket. However, the model's final answer incorrectly called
an earlier CLI syntax error proof of missing-lease rejection. The acceptance
harness rejected that claim and required a real verifier result in a follow-up.

The first follow-up controller wrapper omitted the native `Agent.start()`
lifecycle call before `submit()`. Consequently the uninitialized runtime tried
its default model base instead of loading the approved session configuration.
Controlled DNS blocked that destination. Only that exact stalled guest PID was
terminated; its temporary caller certificate was removed. The wrapper was
corrected to use upstream's lifecycle and the last successful context was
restored. No default endpoint was allowlisted and no upstream file was patched.

A separate MAF smoke-test fixture initially used `MAF-...` as a build ID.
The actual contract requires `^BUILD-[0-9]{1,8}$`; the backend correctly refused
the invalid input. The fixture, not the schema or authorization code, was fixed.

With scale-to-zero test services, another native negative result remained
ambiguous and a MAF client read timed out after 45s. Only the three owned clones were
temporarily held at one minimum replica for conformance; identity, networking,
image and policy were unchanged. The successful MAF and source-verified native
denial above were obtained with ready services, not by treating a timeout as
authorization evidence. This removes the cold-start variable; it does not
establish the exact internal cause of each earlier timeout.

An initial lease-matrix rerun interleaved approximately 15s console-log reads
with requests. Its nominal valid request consequently arrived after the real
60s lease lifetime, and correctly received 403. The harness was changed to
collect independent backend evidence after the request sequence, not to
increase the lease lifetime, refresh a failed side effect or relax expiry.

### Offline regression results

The documented checks passed with **132 core tests**, **5 optional skips**, and
**27 MAF/governance tests** in the separate environment. The two existing MCP
ping deprecation warnings remain. Ruff lint/format passed. Both catalog checks
returned zero errors; the existing 25 retained-catalog and 800 synthetic-catalog
warnings are unchanged.

Focused regressions cover exact credential-free bindings, malformed/error
responses, scope ambiguity, no automatic execution retry, bounded/single-use
mailbox handling, rejection of guest approval/identity/task/destination,
exact upstream pin/unchanged prompt packaging, forbidden model authentication
or alternate route, and signed read-profile calls. Both read and write profile
cases require the distinct execution assertion; missing/mutated/replayed
leases and out-of-scope callers remain rejected.

### Disposal and retained-resource ownership

After restoring normal test settings, fresh probes from the same Sandbox
confirmed both authenticated MCP metadata access and model inference returned
200. The inference headers still identified the isolated deployment. No new
business action was dispatched for this final readiness check.

The exact owned Sandbox was then deleted. Its management GET returned **404**;
the group inventory contained **zero Sandboxes and zero named snapshots**.
The Freehand process, local workspace and mailbox are no longer retained as
a running or suspended guest. Each diagnostic caller certificate was removed
by its unique recorded key, preserving pre-existing credentials.

The three owned reference clones were restored from minimum replicas **1 to
0**; their image, environment and separate identities were preserved. The
isolated model's temporary GlobalStandard capacity **100 was restored to 10**.
Live ownership readback confirmed that both additional hosting and that model
account are in `ab-isolation-2a-trusted-20261211`, not the shared resource group.
Resource-group scope guards refused mismatched cleanup requests before
mutation; the corrected scoped cleanup completed successfully.

The test infrastructure remains tagged `project=agent-boundary`, `phase=2a`,
`owner=agent-boundary-test`, `cleanup=after-phase2a-review`. The reference-service
environment/VNet/private endpoints and isolated model account remain in that
dedicated group; the owned Sandbox group/VNet/NSG/DNS policy and test gateway
children remain in the existing group. These are retained for review, not
silently deleted or claimed cost-free. Scale-to-zero is configuration, not
proof that every service replica has already stopped.

Future cleanup must target only the recorded owned resources and test grants.
Restore the explicit platform-DNS NSG deny **before** unlinking its DNS policy;
remove test gateway references/grants before their backing resources. Do not
delete the shared resource group, gateway, Key Vault, replay store, original
applications or identities. No shared infrastructure was torn down.

### Limits

These are synthetic reference tests, not production approval certification or
a statistically representative performance study. The Phase 2A preview,
DNS-suffix/CNAME matching, operator-drift and untested internal DNS-service
outage limitations still apply. The model's native context editing remains
available unchanged; this short demonstration does not prove its long-context
quality. Model-authentication retries must not widen the network boundary.

Native monetary cost is **unknown** for the gateway alias (`cost_known=false`);
the underlying zero accumulator is not a measured zero-dollar bill. Token
counts are available. No invented price, complete Azure billing total or
zero-infrastructure-cost claim is made. Retained hosting, private endpoints,
DNS and networking can incur charges.

Captured upstream source, full sessions, raw service telemetry, endpoints,
caller identifiers and temporary operation material remain ignored/private.
Only sanitized findings are included here. No A/B/C evaluation is part of this
reference implementation.
