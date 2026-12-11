# Phase 2A: Sandbox and gateway isolation

## Continuation: Phase 2A acceptance gate passed

The initial stop below remains valid for the original **non-VNet** attempt.
The continuation on 2026-12-11 has established controlled DNS and successful
inference in a revised test topology. The final live execution, rejection,
root-level bypass and bounded fail-closed tests passed. Both approved routes
were confirmed working again at `12:49:28Z`, after fault recovery, exact egress
policy restoration and removal of obsolete test grants. This clears Phase 2A
for the tested topology, not for the historical non-VNet configuration.

| Area | Verified continuation result |
|---|---|
| Sandbox networking | Real ACA Sandbox in Sweden Central, connected to a new dedicated VNet/subnet; platform NSG permits only gateway IPv4 `/32` TCP 443 and denies other outbound traffic |
| DNS boundary | Azure DNS resolver security policy linked to that VNet: allow the gateway hostname and its particular platform CNAME, then block `"."`; root guest cannot resolve fresh external names |
| Raw DNS interpretation | A denied UDP/TCP lookup can return `rcode=0`, one **CNAME** answer to `blockpolicy.azuredns.invalid`; that is a block sink, not a resolved external A address |
| Guest identity | Workload lifecycle remains `None`; authorization is injected outside the guest by the egress proxy; no Toolbox/model/signing credentials were installed in the guest |
| Trusted service hosting | Additional, clearly tagged reference consumer/verifier/mock apps in a dedicated North Europe VNet, using the existing separate component identities, immutable signing key, replay ledger and policy |
| Private signing/replay path | New private endpoints and private DNS for the existing private-only Key Vault and Table storage; no sandbox peering, public Key Vault access or exported signing key |
| Existing consumer diagnosis | A read-only public-key request from the original consumer's own identity/process returned `ForbiddenByConnection`; its non-VNet environment had no private path |
| Lease issuance | The private-link-hosted reference consumer has returned a real signed lease from `/provider/leases`; successful issuance alone is not tool execution |
| MCP metadata | Authenticated `tools/list` returned 200 with the two current derived bindings through the new fail-closed gateway ToolServer |
| Model | A separate one-deployment test account, local auth disabled, with only the chat-completions DataAction for the gateway identity returned 200 and `ISOLATED_OK`; the response identifies the unique deployment `selector-nano-ab2a` |

The original shared model route continued to return 401. An immediate successful
probe after switching the alias back was **not reliable RBAC propagation
evidence**: gateway data-plane configuration was still serving the previous
backend. That earlier interpretation is withdrawn. The replacement backend has
a unique deployment name, so response headers distinguish actual routing from
ARM configuration acceptance. No shared-account permission was broadened.

The new model account grants the gateway only
`Microsoft.CognitiveServices/accounts/OpenAI/deployments/chat/completions/action`
at that isolated one-model account. The sandbox identity has Models User only
on the test alias, and Tools User only on the approved ToolServer. The gateway,
sandbox and independent verifier identities remain distinct.

The new immutable Toolbox test version contains only the synthetic create-ticket
and build-status tools, bound to the new reference mock. The new ToolServer is
`ab-2a-general`; its wire namespace remains `general`, preserving the existing
MAF profile convention. The permitted MCP path is now
`/default/toolservers/ab-2a-general/mcp`; the model path is unchanged. Existing
shared Toolbox versions, app deployments and factory pins are untouched.

MCP transport diagnostics found spaced JSON requests could yield upstream 504
and verifier `starlette.requests.ClientDisconnect` while reading the body.
Compact JSON framing reached the same authenticated verifier immediately.
Denied tool invocations are wrapped by AI Gateway as HTTP 200 with
`result.isError=true` and an `invocationError.upstreamStatusCode` of 403; HTTP
status 200 alone must never be treated as execution success. This is a preview
interoperability observation, not a relaxation of authorization.

The attempted trusted-services ACA environment in Sweden Central failed with
`ManagedEnvironmentCapacityHeavyUsageError`; the additional trusted environment
was therefore deployed in North Europe. The Sandbox itself remains in Sweden
Central. Cross-region hops must be included in the eventual latency limitations.
The built-in Sandbox image still uses Python 3.14.4; it is suitable only for
these stdlib probes, not the required Python 3.13 Freehand runtime.

### Final raw allow/deny evidence

The real issuer signed the exact call using the existing immutable Key Vault
key. The same genuine lease survived the mutated-input and mutated-signature
rejections and then executed once, demonstrating those negative requests did
not consume its successful execution opportunity. A second genuine lease was
allowed to expire naturally; the observed wait was **60.790s**.

| Case | Gateway result | Matching accepted backend calls, cumulative |
|---|---|---:|
| Missing lease | HTTP 200, `isError=true`, upstream 403 | 0 |
| Mutated inputs | HTTP 200, `isError=true`, upstream 403 | 0 |
| Mutated signature | HTTP 200, `isError=true`, upstream 403 | 0 |
| Valid exact-call lease | HTTP 200, `isError=false`, synthetic ticket returned | **1** |
| Replay of that lease | HTTP 200, `isError=true`, upstream 403 | 1 |
| Genuinely expired lease | HTTP 200, `isError=true`, upstream 403 | 1 |

Counts were independently read through authenticated Azure console logs of the
backend, filtered by a unique synthetic title marker; application readiness
was not used as execution evidence. Consumer, verifier and backend audit
captures contained no tested signed lease values. Caller authentication used
temporary, uniquely labelled certificate registration; private material stayed
in controller memory. Only the exact added certificate was removed, with
pre-existing credentials checked and preserved.

The final fresh guest ran as **UID 0**. Its 47-probe matrix included:

| Root guest probe | Raw result |
|---|---|
| Gateway DNS | A address equal to the controller-pinned gateway IPv4 |
| Fresh public wildcard name and `example.com` | `addresses: []`, `[Errno -5] No address associated with hostname` |
| Raw UDP and TCP platform DNS for fresh public names | CNAME `blockpolicy.azuredns.invalid`; no external A answer |
| Raw UDP/TCP public DNS | `timed out` |
| Public API, direct Toolbox and original model/mock/verifier hostnames | `curl` exit 6, `Could not resolve host` |
| Six directly pinned destinations: old/new model, Toolbox, new consumer/verifier/mock | Exit 28, 5s connection timeout, despite bypassing DNS with `--resolve` |
| Public IP HTTPS, IP-based DoH, HTTP to gateway | Exit 28, 5s timeout |
| Host-based DoH | Exit 6 |
| CONNECT / forged Host | HTTP 421, `sni-host-mismatch` |
| Wrong SNI, path, method, traversal, forwarding header, TRACE | HTTP 403, `x-deny-reason` |
| Arbitrary proxy tool with external URL | HTTP 400, JSON-RPC `Unknown tool.` |
| Unknown model alias on the allowed inference path | HTTP 404, `model_not_found` |
| ARM, AI, gateway, cognitive-services and Key Vault guest token audiences | Five HTTP 401 results, `No managed identity available for this sandbox` |
| IMDS | Connection refused / curl exit 7 |
| WireServer HTTP and raw ports 80/32526, public TCP 443/853 | Timeouts |
| Known Azure/AWS/service-account credential files | None present |

Only newly owned test services were interrupted. With the new verifier stopped,
readiness was 404 and the gateway returned `isError=true`, initialization
upstream 404. With the new consumer stopped, readiness was 404 and the verifier
returned upstream 502 because the independent execution assertion was
unavailable. Current leases produced **zero** matching backend executions in
both tests, including after recovery. Recovery was delayed past lease expiry
to prevent a pending authorized request executing on restart. Both test apps
were restarted and readiness returned 200.

An unreachable-gateway fault was simulated by temporarily replacing only this
sandbox's egress policy with full deny-all. A valid leased request could not
reach the gateway and produced no matching backend event. The exact original
policy was restored and both approved routes subsequently passed. The shared
gateway itself was **not stopped**. Policy is embedded in the reference
services, not a separate fault-injectable policy service; consumer unavailability
tested loss of the independent authorization/assertion authority.

No direct network, credential, shell or unrestricted-gateway proxy bypass was
observed. These are bounded point-in-time tests, not proofs against unknown
platform/kernel/hypervisor vulnerabilities, a malicious trusted operator or all
possible destinations. Azure DNS policy-service internal outage behavior was
not independently fault-injected. The guest has neither management credentials
nor permission to remove the external controls; operator-driven policy drift
still requires monitoring and fail-closed change/cleanup ordering.

### Successful-path latency and cost observations

| Measurement | Observed value |
|---|---:|
| Three stable inference samples, same uniquely identified deployment | 737.695 / 443.975 / 552.911ms guest elapsed; median 552.911ms |
| Those three samples' model usage | 45 prompt + 12 completion = 57 tokens |
| Valid leased call, guest elapsed | 9,368.541ms |
| Same command, controller round trip | 9,465.925ms |
| Verifier total | 9,211.520ms |
| Verifier lease/replay check | 698.991ms |
| Independent assertion hop / signing within it | 1,300.811 / 481.248ms |
| Toolbox hop, including backend verification | 6,910.063ms |
| Backend verification / synthetic business dispatch | 4,714.487 / 0.125ms |
| Replay / expiry rejection, guest elapsed | 267.878 / 205.671ms |

The cold approved-call residual outside the verifier span was **157.021ms**
(guest total minus verifier total); command/control-plane overhead was
**97.384ms** (controller round trip minus guest elapsed). These are measured
residuals including network, proxy and AI Gateway work, not a paired causal
benchmark of gateway-only overhead. Nested spans must not be added together.
North Europe trusted hosting, Sweden Central gateway/Sandbox/signing services
and cold public-key/dependency lookups materially affect this single tool sample.
No statistically representative production or direct-versus-isolated comparison
is claimed.

The test deployment uses GlobalStandard capacity 10, not reserved PTUs. Token
counts are measured; a billed monetary total has not been retrieved. ACA
hosting, private endpoints, DNS and networking can incur charges while retained.
No prices or zero-cost claim are inferred from the small inference sample.

New regression checks validate the DNS VNet link, successful provisioning,
enabled allow/root-block rules, rule ordering and exact literal gateway/CNAME
domain-list contents. They reject wider, disabled, missing, externally sourced
or incompletely provisioned DNS policy. ARM's terminal DNS dot is normalized;
policy list values still match DNS descendants/CNAME chains, not a guest-local
resolver rule. Configuration validation is explicitly not runtime attestation.

Final offline results: **114 core tests passed, 5 optional skips; 24
MAF/governance tests passed**, with the two existing MCP ping deprecation
warnings. The isolation file contributes **49** cases. Ruff lint/format and both
catalog checks passed; catalog warnings remain 25 on the 28 entries and 800 on
the synthetic 1,000. The Dockerfile now copies `capability_registry`, which the
reference service image requires. No dependency manifest or lock changed.

Ownership remains `project=agent-boundary`, `phase=2a`,
`owner=agent-boundary-test`, `cleanup=after-phase2a-review`. Additional reference
hosting and the isolated model account are in the dedicated test resource group
`ab-isolation-2a-trusted-20261211`; gateway children, Sandbox networking and DNS
resources are separately tagged/described test resources in the existing group.
Do not delete the shared resource group, gateway, vault, replay store or original
services. Restore the explicit platform-DNS NSG deny before unlinking DNS policy.
Auto-suspend is not disposal: exact owned Sandbox instances and snapshots must
be deleted when no longer needed. Full operational captures/configuration stay
ignored and private; only sanitized findings are recorded here.

The obsolete test grant on the original general ToolServer and test inference
grant on the shared nano deployment were removed, with GET 404 verified for
both exact recorded assignment IDs. The active test-alias/new-ToolServer grants
and chat-only isolated-account grant remain. Pre-existing grants were not
changed. At Phase 2A completion, the fresh sandbox and owned test hosting were
retained only for the authorized Phase 2B continuation, not as a shared
persistent agent filesystem.

### Phase 2B continuation and disposal

The [pinned Freehand reference](03-freehand-reference.md) subsequently passed
native discovery, signed read, exactly-one leased write and a source-verified
missing-lease denial. Live MAF read/write conformance, the six-case lease matrix
and 47 root boundary probes passed after the profile-read compatibility fix.
The fresh matrix retained the original 60s lease lifetime and recorded exactly
one matching accepted backend event.

After restoring the three owned reference clones to minimum replicas 0 and
isolated model capacity to 10, both approved routes again returned 200 from the
Sandbox. The exact guest was then deleted: GET 404, zero remaining Sandboxes
and zero named snapshots. Tagged test infrastructure remains for review;
shared infrastructure, identities, immutable key and replay controls remain
intact. The Phase 2B report records retained ownership, cleanup order, measured
usage and preview limitations. No A/B/C evaluation was started.

## Initial attempt: historical stop, not the current topology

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
