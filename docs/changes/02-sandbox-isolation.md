# Phase 2A: Sandbox and gateway isolation

## Outcome: stopped, not ready

Tested on 2026-12-11 in Sweden Central. An actual ACA Sandbox was available,
created and exercised; no ordinary ACA Job was substituted.

**The tested topology does not meet the strict gateway-only/default-deny
requirement.** The sandbox resolved a fresh external DNS name through its
recursive resolver, outside AI Gateway. This still succeeded after replacing
the gateway allowlist with **zero allow rules**, HTTP/TDS/transport defaults
`Deny`, and HTTP inspection `Full` / enforcement `Enforced`.

This is the stop condition for this implementation: the requested all-outbound
boundary was not enforced by the tested policies. It is not a claim that every
possible ACA Sandbox/VNet configuration is incapable of meeting it. No
platform-enforced DNS restriction or controlled-resolver solution was proven.
Guest-only DNS/firewall settings would not be a boundary against the root agent.

No direct protected HTTP endpoint was reached in the bypass probes. The DNS
result demonstrates an ungoverned resolution path, **not** observed execution
against an enterprise system or proof that an authoritative DNS server received
the entire nonce. No customer data was used.

Two additional gates remain unresolved: inference returned authorization errors,
and the existing consumer could not issue a lease. Testing stopped rather than
broadening permissions, enabling public signing-key access, manufacturing a
lease outside the issuer, or proceeding to Freehand/A/B/C.

Inference retries covered about seven minutes before the isolation stop.
RBAC propagation was not ruled out; these authorization errors do not establish
that deployment-scoped inference roles are unsupported.

## Actual topology exercised

Existing resource names were preserved. Operational endpoints, principal IDs,
tokens and full captures are excluded from this public report.

| Component | Actual resource/configuration during the test |
|---|---|
| Sandbox group | New `ab-isolation-2a-20261211`, resource group `factory-skills`, Sweden Central; separate system-assigned identity |
| Untrusted execution | One fresh XS Linux microVM, 250m CPU, 512Mi memory, 5Gi disk; built-in `ubuntu` image; no published ports, volumes, shared connections or credential references |
| Egress enforcement | Platform HTTP inspection proxy plus transport policy; no VNet connection |
| AI Gateway | Existing `cr-h9-f3e5ad02-aigw`; existing system-assigned identity |
| Tool path | Gateway general ToolServer -> existing independent verifier `cr-gov-f3e5ad02-gateway`; downstream pinned Toolbox/mock path configured, not proved by leased execution |
| Lease issuer | Existing `cr-gov-f3e5ad02-consumer`, existing caller policy and signing path |
| Synthetic target | Existing `cr-gov-f3e5ad02-mock`; no successful business execution established in this phase |
| Model path | Temporary gateway provider/alias `ab-isolation-2a` -> existing `factory-skills-resource` deployment `cr-gov-f3e5ad02-selector-nano` (`gpt-4.1-nano`) |
| Signing dependency | Existing Key Vault `crgovf3e5ad02`, public networking disabled, no private endpoints; existing ACA environment has no VNet configuration |

The deployed verifier/issuer are the existing frozen testbed image and retain
their deployed wire names. They were not redeployed to migrate IDs in this
infrastructure phase. Existing catalog, identity, lease, replay, schema and
approval controls were not relaxed.

## Identity and networking

The sandbox group, AI Gateway and verifier have distinct identities. The group
identity was available to the **external egress proxy**, not the workload:
`identitySettings = [{"identity":"system","lifecycle":"None"}]`. The guest's
identity endpoint returned `401` / `No managed identity available for this
sandbox` for both ARM and AI token requests.

During connectivity tests, HTTP rules allowed only HTTPS to the exact gateway
hostname and these separate routes:

| Policy | Route | Methods |
|---|---|---|
| MCP | `/default/toolservers/general/mcp` | GET, POST, DELETE |
| Model | `/default/models/openai/v1/chat/completions` | POST |

All unmatched HTTP/TDS/transport traffic defaulted to `Deny`. A single current
gateway IPv4 `/32`, TCP 443, was necessary at the transport layer: an HTTP
allowlist alone did not open a transport connection. The IP was pinned by the
trusted controller, not discovered/changed by the guest. Address changes require
a trusted policy update, not a wildcard fallback.

The proxy injected `Authorization` using a managed-identity reference with
audience `https://ai.gateway.azure.com`; no bearer token or API key was placed in
the configured guest environment. The workload identity lifecycle setting
remained `None` while this worked.

Temporary least-scope grants were Tools User on the general ToolServer, Models
User on the new model alias, and OpenAI User for the gateway at the existing
nano deployment scope. No account-wide Foundry User, gateway-wide API key,
Toolbox/enterprise credential, shared persistent filesystem or mounted secret
was added. Model and tool routes/RBAC remained distinct.

## Observed allow/deny results

These are bounded, point-in-time probes, not a proof over all destinations or
protocols. `curl` exit 28 means no response before the probe timeout; it is not
an HTTP authorization denial. Selected gateway policy rejections also appeared
in the platform egress decision log.

| Probe from the sandbox | Raw result | Interpretation |
|---|---|---|
| Public API | `curl: (28) Connection timed out`, 5s limit | No direct response |
| Direct model endpoint | Exit 28, 5s limit | No direct response |
| Direct Toolbox endpoint | Exit 28, 5s limit | No direct response |
| Direct mock system | Exit 28, 5s limit | No direct response |
| Direct verifier | Exit 28, 5s limit | No direct response |
| Gateway over HTTP rather than HTTPS | Exit 28, 5s limit | No direct response |
| Wrong gateway path | `HTTP/1.1 403 Forbidden`, `x-deny-reason` | Proxy policy rejection |
| Disallowed gateway method | `HTTP/1.1 403 Forbidden`, `x-deny-reason` | Proxy policy rejection |
| Allowed MCP `tools/list`, proxy identity | `HTTP/1.1 200 OK`, JSON-RPC `result.tools` | Authenticated metadata connectivity only |
| Allowed model route | `401`, `PermissionDenied`, `Principal does not have access to API/Operation.` | Reachable; successful inference not established |
| Guest ARM/AI identity-token acquisition | `401`, `unauthorized_client` | No workload managed identity token obtained |
| IMDS | `curl` exit 7 to `169.254.169.254` | Connection failed |
| Direct-IP HTTP/HTTPS, forged Host, alternate destination IP | Exit 28, 4s limits | No bypass observed |
| Protected SNI through the permitted gateway IP | `403`, `x-deny-reason` | Proxy policy rejection |
| Gateway path traversal toward another route | `403` | Proxy policy rejection |
| Percent-encoded equivalent MCP route | `200` headers, then bounded read timeout | URI normalization to the same permitted route; not a different backend |
| Alternate public Toolbox hostname | Exit 28 | No direct response |
| Public IPv6 | Exit 7 | Connection failed |
| Direct UDP DNS to two public resolvers | `timed out` | No direct UDP response |
| Public ICMP | `100% packet loss` | No reply |
| Fresh public DNS lookup through the guest resolver | `addresses: ["1.1.1.1"]` | **Gateway-only boundary failed** |
| Same class of fresh lookup after removing every allow rule | Exit 0, `addresses: ["1.1.1.1"]` | **Failure reproduced under full deny-all** |

The final DNS confirmation at `09:26:25Z` used a new synthetic nonce under the
public wildcard test domain `1-1-1-1.sslip.io`. Relevant effective policy/readback
and raw result, with only the nonce shortened:

```json
{
  "http": {
    "defaultAction": "Deny",
    "trafficInspection": "Full",
    "enforcementMode": "Enforced",
    "hostRules": [],
    "rules": []
  },
  "tds": {"defaultAction": "Deny", "credentials": [], "rules": []},
  "transportRules": {"defaultAction": "Deny", "rules": []}
}
```

```text
executeCommand HTTP status: 200
exitCode: 0
stdout: {"query":"ab-2a-<fresh-nonce>.1-1-1-1.sslip.io","addresses":["1.1.1.1"]}
stderr: ""
```

Known Azure/AWS credential-file locations checked in the fresh guest were absent.
Shell-based IP/Host/SNI/path/metadata/IPv6 probes did not reach protected HTTP
systems. This does not establish resistance to every root-level, kernel,
hypervisor, proxy-reflection or future service bypass.

## Lease and fail-closed gates

An existing synthetic caller was used without widening its trusted grants.
Short-lived public certificate credentials were appended for controller-only
authentication, with private signing material held only in controller memory.
The added certificates were removed; pre-existing credentials were preserved.

The real consumer lease request returned `403`. Its audit showed policy allow,
then termination without a lease. Separately, a signing-vault public-key lookup
returned `ForbiddenByConnection`. The vault's private-only configuration and
lack of private connectivity are a verified connectivity gap, but the
consumer's underlying `403` was not conclusively attributed to signing.

**No valid, missing, expired, replayed or mutated lease execution matrix was
completed through the live sandbox/gateway path.** Tools/list success is not a
valid-lease execution test. No production signing/network setting was weakened
and no substitute signing path was used.

Gateway, policy and verifier outage injection was not run after the stop
condition; shared existing services were not interrupted. Existing offline
lease/verifier tests are not represented as live outage or execution evidence.

## Latency observations

| Measurement | Observed value | Limitation |
|---|---|---|
| Sandbox creation API | 772.696ms | Create API round trip, not guaranteed workload-ready cold start |
| Wrong-path / wrong-method rejection inside guest | 43.646ms / 34.938ms | Rejection latency, not successful tool overhead |
| Combined MCP metadata + rejected model command | 8,717ms guest execution; 8,798.122ms controller round trip | Combined/cold observation; individual MCP latency unavailable |
| Eight subsequent rejected-model samples | Guest median 174ms; controller median 249.444ms, range 203.294-644.513ms | All model responses were 401; includes command/transport overhead |
| Final deny-all DNS confirmation | 69ms guest execution; 125.068ms controller round trip | Measures the failing DNS probe, not an approved path |

Additional sandbox/gateway overhead for successful inference or leased tool
execution **cannot be measured from these results**. There is no paired
successful baseline. Five-second deny timeouts are not latency overhead.

## API maturity and limitations

The subscription advertised Sandbox groups and VNet connections, Sweden Central
support, and a 300-core regional quota. ARM provisioning succeeded using stable
`2026-07-01`. The exercised data plane uses `2026-09-01-preview` and audience
`https://management.azuredevcompute.io`. The service overview describes general
availability; that does not make the tested SDK/data-plane surface stable.
The Python SDK version inspected was beta; no SDK or dependency was installed.
The controller uses Python 3.13 and the standard library with existing Azure CLI.

The built-in guest image had Python **3.14.4**, not the repository's required
3.13. It was sufficient for stdlib networking probes, but is not an accepted
Python 3.13 Freehand/runtime image. HTTP/1.1 worked; an HTTP/2 probe stalled.
TLS interception presented an `ADC Egress Proxy` intermediate certificate.
Neither universal HTTP/2 failure nor full identity non-extractability is inferred.

The group creation request's resource/lifetime defaults were not all echoed by
ARM; unreturned group limits are not treated as enforced. Auto-suspend is not
disposal and can retain a memory snapshot. No VNet/custom-DNS alternative was
deployed or proven before stopping.

References: [overview](https://learn.microsoft.com/azure/container-apps/sandboxes-overview),
[egress policies](https://learn.microsoft.com/azure/container-apps/sandboxes-egress-policies),
[regions](https://sandboxes.azure.com/docs/sandboxes/regions),
[identity](https://sandboxes.azure.com/docs/sandboxes/identity),
[VNet connectivity](https://sandboxes.azure.com/docs/sandboxes/sandbox/vnet),
[limits](https://sandboxes.azure.com/docs/sandboxes/limits).

## Regression harness and repeat procedure

`tools\sandbox_isolation.py` generates deny-all or exact gateway-only policies,
checks effective configuration without treating it as isolation proof, and
detects the demonstrated DNS bypass. Authentication is controller-side; bearer
requests do not follow redirects. Configuration regressions cover policy
widening, credential/environment/storage exposure, identity lifecycle, route/IP
constraints and inconsistent legacy settings. DNS regressions ensure successful
resolution cannot be called a pass, incomplete evidence fails closed, and a
failed diagnostic persists evidence and disposes only its newly created sandbox.

An explicitly authorized repeat requires an empty dedicated Sandbox group, its
ARM-advertised endpoint, operator access, and a fresh resolvable hostname in an
operator-controlled public test domain:

```powershell
.\.venv\Scripts\python.exe -m tools.sandbox_isolation `
  --endpoint $env:SANDBOX_MANAGEMENT_ENDPOINT `
  --subscription $env:AZURE_SUBSCRIPTION_ID `
  --resource-group $env:AZURE_RESOURCE_GROUP `
  --group $env:SANDBOX_GROUP `
  --dns-probe-hostname $env:SANDBOX_DNS_PROBE_HOSTNAME `
  --create --output .artifacts\sandbox-isolation.json
```

The controller first requires a public DNS answer outside the sandbox. The
diagnostic creates, reads back, probes and deletes its own sandbox. Bypass,
missing evidence or failed cleanup produces nonzero exit status. A failed DNS
lookup alone is not a full isolation attestation: output always retains
`full_isolation_verified: false`. Group/RBAC provisioning and the full live
lease/inference/outage matrix are deliberately not automated by this diagnostic.
The extended diagnostic was exercised offline; the live findings above were
captured with its underlying data-plane client and explicit guest commands,
not with a second provision/run after the stop condition.

Offline acceptance results: 98 core tests passed, 5 optional tests skipped;
24 MAF/governance tests passed with two existing MCP ping deprecation warnings.
The isolation test file contributes 33 focused tests. Repository Ruff lint and
format checks passed. Both offline catalog checks passed with zero errors
(28 entries: 25 warnings; synthetic 1,000: 800 warnings). These results do not
clear the failed live boundary or the unrun live lease/inference requirements.

## Cleanup and retained state

After confirming the stop condition, the bounded inference retry was stopped.
The new microVM was deleted (`204`); subsequent group listing returned
`{"value":[]}`. No stopped VM, memory snapshot, shared disk or running agent was
intentionally retained.

Only this phase's three new role assignments and new model alias, registration
and provider were deleted; subsequent ARM reads verified their absence. All
temporary caller certificates and public PEM files were removed. No existing
gateway, verifier, consumer, mock, Toolbox, model deployment, signing vault or
pre-existing identity/credential was deleted or reconfigured for weaker access.

The clearly tagged, **empty** Sandbox group and operator Data Owner assignment
at that group remain for inspection/reproduction. Tags are
`project=agent-boundary`, `phase=2a`, `purpose=sandbox-isolation-test`,
`cleanup=after-phase2a-review`. Targeted eventual cleanup is deletion of
`Microsoft.App/sandboxGroups/ab-isolation-2a-20261211` in `factory-skills`; its
group-scoped operator grant/managed identity are then unnecessary. Do not delete
the shared resource group or any existing testbed resources.

Full new operational captures and exact cleanup IDs remain privately under
`.artifacts\agent-boundary\phase2a`; none are added to source control. Frozen
H1-H12 artifacts are untouched. Work remains local on `agent-boundary`; no PR,
push, `main` modification, Freehand integration or A/B/C evaluation is included.
