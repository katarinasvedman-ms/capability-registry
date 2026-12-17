# 08a: SDK gateway authentication and unattended identity addendum

Date: **2026-12-17**. Companion to
[the SDK feasibility report](08-copilot-sdk-spike.md).
This is diagnosis only: no RBAC or gateway configuration was changed.

## Finding

**The gateway classified the observed 403 as a runtime authorization denial,
not the earlier 401 token/scope rejection.** The diagnostic SDK call used a
**delegated user token**, with `scp="Data.All"` and no observed app-role value. Its literal
JWT audience was an **application GUID**, not the resource URI string.

For existing FH calls, the retained evidence proves successful authenticated
proxy-mediated calls but **does not expose the inbound bearer token's type,
audience, delegated scopes or app roles**. It would be incorrect to invent those
values or claim that a backend managed identity proves the inbound token was
app-only.

## Actual SDK request: exact permitted claims

The earlier `model-06` evidence retained the 403 and presence of an Authorization
header, not decoded claims. Those missing historical fields were not
reconstructed. A further **trivial host-only SDK diagnostic**, not a benchmark,
captured the following allowlisted claims on the actual outbound request in
`model-07-claims`:

```json
{
  "type": "delegated",
  "aud": "18550318-e177-4205-a743-6816d6fcdc3f",
  "scp": "Data.All",
  "roles": null
}
```

Here `roles: null` is the observer's representation of an absent/null claim,
not an empty granted-role array; claim presence was not recorded separately.
The `scp` claim establishes delegated/user context. Azure CLI was the
controller-host credential source. No token, signature, user identity,
tenant identifier or complete decoded payload is included in this report.

The token callback requested **`https://ai.gateway.azure.com/.default`**.
Official gateway samples document that this resource request also works for an
existing Azure CLI sign-in. A delegated MSAL application explicitly requests
**`https://ai.gateway.azure.com/Data.All`**. Requesting `/.default` does **not**
turn a signed-in user's token into an application token.

### Resource URI is not necessarily the literal `aud`

The owner's documented resource/audience identifier is
`https://ai.gateway.azure.com`. That is the token resource requested here.
It must not be substituted for the actual captured GUID above.

[Microsoft's token-claims reference][claims] explicitly permits audience values
as an application ID URI or GUID; v2 access tokens use the API's client ID.
Therefore an assertion that the literal claim must always equal the URI would
be too strict.

Read-only directory lookups by the resource URI and by the observed GUID both
returned not-found responses. No service principal was created and no directory
permission was granted. **Independent directory confirmation of the
URI-to-GUID mapping was not obtained.** The actual claim, configured token
resource and gateway decision are reported separately; no mapping is fabricated.

Claim decoding in the probe is metadata observation, not signature validation.
Authentication and authorization remain the gateway's responsibility.

## Why this 403 is authorization, not the prior token/scope failure

The actual request was:

```text
POST /default/models/openai/v1/responses
model: gpt-6.1-sol-phase3
Authorization present: true
captured scp: Data.All
HTTP status: 403
```

The gateway returned:

```json
{
  "statusCode": 403,
  "message": "Access denied. You do not have permission to access the requested resource. Ask an administrator to grant the required Azure role.",
  "activityId": "c31017bc-044d-4beb-bce4-751710f27469"
}
```

The SDK wraps this in a generic "Authentication failed with provider" exception.
That wrapper does not change the underlying HTTP 403 and explicit role-denial
response; the raw gateway response is the evidence used for classification.

By comparison, the preceding unauthenticated/wrong-resource probes returned
**401**, with:

> Unauthorized. Missing or invalid Entra ID token, or missing Data.All scope.

[The official gateway RBAC documentation][rbac] describes token validation at
the gateway edge followed by runtime RBAC for the requested model alias. It
states that lack of a matching runtime role produces **403 before policy or
backend execution**. The observed status, explicit Azure-role message and
captured delegated scope support that documented authorization classification.

This confirms the **reported failure stage**, not a complete reconstruction of
the authorization decision. No role-assignment inventory or gateway
decision trace was captured to isolate a particular missing assignment,
scope, deny assignment or policy. It would be stronger than the evidence to
name a particular missing assignment as independently proven.

The documented narrow runtime role is **AI Gateway Models User**, on the
specific model alias or the default workspace. These are configuration shapes,
not this deployment's resource identifiers:

```text
<gateway-resource-id>/workspaces/default
<gateway-resource-id>/workspaces/default/aliases/gpt-6.1-sol-phase3
```

**AI Gateway User** is broader, covering models and tools. Control-plane roles
and `Foundry User` on the model project are not equivalent to this inbound
gateway runtime authorization. No role assignment was made.

## FH: same questions, separately bounded evidence

The retained FH1 capture from `run-20261217T100635Z` contains:

```text
provider: openai-responses
model: gpt-6.1-sol-phase3
reasoning_effort: medium
stream: true
max_output_tokens: null
auth: none
api_key_env: null
```

`auth: none` describes what FH itself attaches. It does **not** mean the gateway
accepted anonymous inference. The existing ACA route uses authenticated egress
with proxy-side authentication; earlier negative controls rejected unauthenticated
direct inference.

Its eight retained wire rows expose only:

```text
gateway_request_id, headers_ms, inference_settings, method, path,
request_id, status, tool_set
```

Those rows and the retained configuration/journal contain no decoded `aud`,
`scp`, `roles` or `idtyp`, and no inbound Authorization/access-token field.
The controller-side artifact/config bundle likewise contains no such
authentication metadata.

| Field | SDK diagnostic `model-07-claims` | Existing FH1 gateway ingress |
|---|---|---|
| Token type | Delegated user, established by `scp` | **Not observed** |
| Literal `aud` | `18550318-e177-4205-a743-6816d6fcdc3f` | **Not observed** |
| `scp` | `Data.All` | **Not observed** |
| `roles` | Captured as `null`; no app-role value observed | **Not observed**, not established absent |
| Result | 403, explicit runtime authorization denial | Eight successful Responses requests |
| Authentication attachment point | SDK bearer callback, controller-host CLI identity | Outside FH, existing authenticated ACA egress path |

The retained model-operations query is scoped to the **Foundry model account**,
not gateway-ingress authentication. Its caller/backend evidence cannot supply
the missing inbound claims.

There are two distinct trust boundaries: caller to gateway, and gateway to
Foundry. [The backend-identity documentation][backend] explicitly separates
them. The gateway's managed identity authenticating to Foundry is **not proof**
that FH supplied an app-only token to the gateway.

Consequently, **the claim that FH's inbound path uses app-only authentication
cannot be certified from these retained records**. No FH attempt or guest was
rerun, and no credentials were extracted from the egress service to fill this
gap.

## Unattended benchmark identity and documented app-only support

A delegated user token is appropriate for this interactive controller-host
diagnostic, **not the intended identity for an unattended benchmark agent**.
Its lifecycle, refresh/MFA/conditional-access requirements, permissions and
caller-scoped budgets depend on a human. It would also change the authority
being compared if only the SDK used it. No user refresh token or controller
credential should be copied into an agent workspace.

**Documented app-only support exists.** The gateway RBAC documentation lists
service principals, managed identities and agent identities as app-only callers,
requesting **`https://ai.gateway.azure.com/.default`**, with an appropriate
gateway runtime RBAC assignment. The gateway Python sample uses an identity
credential provider rather than requiring a manually stored gateway key.

`Data.All` is the documented **delegated scope**, not the Azure RBAC role name.
An app-only token does not have a delegated `scp` claim. Application-permission
`roles`, when present, are also not the names of Azure resource RBAC assignments.
Do not infer app-only status merely because `scp` is missing, or infer a required
app-role value without evidence from the resource's application-permission
definition.

For a future comparison, the SDK must preserve the **same existing ACA
authentication route and effective workload authority as FH**, rather than
substituting this controller user's token. Inbound workload identity and actual
claim metadata need verification before claiming app-only parity. This report
does not implement a managed identity, app-role assignment, consent grant,
RBAC change or proxy change.

## Retained evidence and references

Raw artifacts remain ignored; only the allowlisted claims above are published.

| Retained evidence | SHA-256 |
|---|---|
| `copilot-sdk-spike\model-07-claims\evidence.private.json` | `6f4e4d7686bda4df4214b0d097358819e4dde78ed1416de99f0c7ca70c9182c3` |
| `repeat-v2-resumed-20261217\FH1-runtime.private.json` | `323c13213305a92095fcbb2709d57e7e48ea8466f875969a41f81c7ef0073244` |

Both paths are relative to `.artifacts\agent-boundary`.
Official documentation/source retrieved **2026-12-17**:

- [Gateway token resource, delegated scope and workload identity guidance][auth].
- [Gateway runtime RBAC, alias/workspace scopes, app-only callers and 401/403 distinction][rbac].
- [Gateway Python credential-provider sample][sample]; read only, not executed.
  Its Chat Completions example was **not** used by the SDK spike.
- [Inbound caller versus outbound backend managed identity][backend].
- [Entra token audience, delegated `scp` and permission `roles` semantics][claims].

[auth]: https://github.com/Azure/aigateway/blob/main/skills/use-ai-gateway/references/authentication.md
[rbac]: https://github.com/Azure/aigateway/blob/main/labs/11-entra-rbac/README.md
[sample]: https://github.com/Azure/aigateway/blob/main/labs/11-entra-rbac/infra/call_with_entra.py
[backend]: https://github.com/Azure/aigateway/blob/main/labs/12-backend-identity/README.md
[claims]: https://learn.microsoft.com/en-us/entra/identity-platform/access-token-claims-reference
