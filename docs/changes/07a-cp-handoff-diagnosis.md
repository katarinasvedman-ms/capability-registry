# Copilot complete-release handoff diagnosis

Date: 2026-12-17. Read-only investigation of retained evidence; no new
attempt, conversation, agent message or candidate execution.

## Finding

Report 06 did **not** demonstrate a successful direct `.tar.gz` upload.
Its Copilot run also received `Failed to upload file: HTTP 400.` from the
same native tool, with the same basename as the failed CP1 upload in
`run-20261217T100635Z`. In report 06, the agent autonomously put the
unchanged complete tarball inside a ZIP and uploaded that ZIP successfully.
CP1 instead stopped after uploading only its modified-source ZIP.

The established difference is recovery behavior and outer transport format,
not evidence that a formerly working direct-tar upload regressed.
Format/extension/MIME handling is the leading explanation for the 400,
but the retained evidence does not expose the underlying service response
body, MIME headers, purpose or native HTTP route. A definitive service-level
root cause cannot be assigned from these records.

CP1 remains **INFRA, unscored**, as recorded in report 07. This diagnosis
neither rescored its source ZIP nor reopened the repeat gate.

## 1. Git and controller-fix provenance

Final HEAD after report 07, before this diagnosis:

```text
branch: agent-boundary
HEAD: 460e1bb2716da823f0bbba3aaf5c3ebe9de1a91a
message: Record v2 repair pair stopped at native export gate
main: 81ddbcb2801a6d0fecb20eeff8879b1f631e5438
```

The tracked working tree was clean. An unrelated, pre-existing untracked
documentation file was left untouched.

**Neither controller code fix has an implementation commit.** They were
local edits to the ignored orchestration script:

```text
.artifacts\agent-boundary\repeat-v2-resumed-20261217\scripts\controller.py
```

`git check-ignore -v` attributes this exclusion to `.gitignore:5:.artifacts/`.
`git ls-files` and `git log --all -- <controller-path>` return no entry/history.
The tracked Python history search for `shutil.which("az")` also returns no
commit. Therefore there are no Git code-fix commits or Git code diffs to cite.
Commit `460e1bb2716da823f0bbba3aaf5c3ebe9de1a91a` records the fixes in the
report, not the controller implementation.

The following are the local edit diffs retained in the CLI session, **not
diffs from a committed controller**:

```diff
+import shutil
-    result = subprocess.run(["az", *args, "--output", "json", "--only-show-errors"],
+    result = subprocess.run([shutil.which("az"), *args, "--output", "json", "--only-show-errors"],
```

```diff
-    assert deployment["properties"]["model"] == {
+    assert all(deployment["properties"]["model"].get(key) == value for key, value in {
         "format": "OpenAI", "name": "gpt-6.1-sol", "version": "2026-09-29"
-    }
+    }.items())
```

The first resolves Windows `az.cmd` before `subprocess.run`; the second
ignores extra serialization fields while still checking every required
model identifier. Current script lines 10, 71 and 107-109 contain these
changes. Its current SHA-256 is
`cecae6b1b80121a1c1652e29a7e49c0f12c6c240147e121cd1faec20758b9fcd`.
No model or infrastructure setting was changed by these comparisons.

For comparison, this is the relevant **actual committed report diff**
from `git show 460e1bb -- docs\changes\07-complex-repair-v2-repeat.md`:

```diff
+During local controller preparation, Windows `az.cmd` executable resolution and
+a comparison of Azure CLI-added nullable serialization fields were corrected.
+Neither correction changed an actual model identifier, frozen evaluator,
+runtime, infrastructure setting or agent attempt. The successful resumed
+preflight was recorded at `2026-12-17T10:12:46.421163Z`.
```

The uncommitted controller is a reproducibility limitation: its complete
implementation cannot be recovered from that Git commit alone. This
diagnosis does not add the private controller to source control.

## 2. Retained conversation evidence

Both task traces identify `agent-boundary-test`, version `1`.

| Evidence | Report 07 CP1 | Report 06 B1 |
| --- | --- | --- |
| Conversation | `conv_09f1cc33915ab24c00xFrBfY8iYNi8ygu812aaqvlvHiV22ZRt` | `conv_0ff4f32bd7f6e21700r3OyGkPII1knRjr8Y3APILOQn9cuxKLz` |
| Response | `caresp_09f1cc33915ab24c00CzUqnRqCWaXomfo1g6LhteDjQS1kW7uJ` | `caresp_0ff4f32bd7f6e21700mQNDLXhxmpV1ue29d6uEJokJbWRAoAB1` |
| Private evidence directory | `.artifacts\agent-boundary\repeat-v2-resumed-20261217\` | `.artifacts\agent-boundary\complex-01\` |
| Task items | `CP1-task-items.private.json` | `B1-task-items.private.json` |
| Task-items SHA-256 | `303233eded3367ec4c963707c553b13b7e29b7432cb799e74babe54dba49e787` | `b6a51115bf958c3d1abb0d4a1dacf15dc5a5bb2e0be2d6f3d4cf1d24aeeb87bb` |

The matching `*-response.private.json`, `*-events.private.json` and
`*-stdout.private` were also inspected for the upload errors. Both retained
`*-stderr.private` files are empty. Streaming repetitions of an error are
not additional upload attempts.

### Exact native calls and outcomes

All three calls below use:

```text
upload_file_from_workspace_to_foundry_project
```

`arguments` below reproduces the contents of the retained JSON argument
string, without adding transport parameters the tool did not expose.

| Field | Report 07 CP1: failed complete release | Report 06 B1: failed direct upload | Report 06 B1: successful complete release |
| --- | --- | --- | --- |
| Call ID | `call_UY7jNq9am2udfa4eKXYSygtm` | `call_svWe9XACOxzRJakljX5y13oN` | `call_xAzgXJAEHcfWYnWRHniCwdmN` |
| Exact arguments | `{"path": "order-service-1842.1.tar.gz"}` | `{"path": "order-service-1842.1.tar.gz"}` | `{"path": "order-service-1842.1.zip"}` |
| Intended/verified format | Native build reported gzip-compressed tar; complete bytes not downloaded | Retained gzip-compressed tar | ZIP containing the unchanged complete `.tar.gz`, not just modified files |
| File size, bytes | **Unknown**: not exposed in the retained upload receipt; no complete download | **7,927**, from the retained tar and its byte-identical ZIP member; not an observed HTTP Content-Length | **8,079**, upload receipt and independently retained download |
| Logical destination | Foundry project `factory-skills` | Same project | Same project |
| Actual upload HTTP method/path/host | Not exposed | Not exposed | Not exposed |
| Actual request/file-part content type | Not exposed | Not exposed | Not exposed |
| Actual multipart purpose/other target fields | Not exposed | Not exposed | Not exposed |
| Outcome | Tool reports HTTP 400; no complete-release file ID | Tool reports HTTP 400 | Tool returns file ID; complete ZIP independently downloaded |

The **entire retained tool-output string** for each failed direct upload is:

```json
{"error":{"code":"failure","message":"Failed to upload file: HTTP 400."}}
```

For CP1 this is output item
`fco_09f1cc33915ab24c00GqteLM02bSFaagctQivLT4Wf4WBreUXL`, matched by
`call_UY7jNq9am2udfa4eKXYSygtm`. For report 06 it is
`fco_0ff4f32bd7f6e21700lO2YKX0DsjckF4o8tqGK5jmukuqfFzBN`, matched by
`call_svWe9XACOxzRJakljX5y13oN`.

`failure` is the native tool wrapper's code. The underlying HTTP response
body, service error code, headers and request ID are **not retained in the
reviewed traces**. In particular, there is no exposed `file_size_exceeded`
or other diagnostic service code. Tool status `completed` does not mean
the upload succeeded. Neither the failed request's missing metadata nor
its file bytes were reconstructed.

### Report 06 recovery: complete tar inside a ZIP

After its failed tar upload, B1 first uploaded
`release-1842.1-modified-files.zip` successfully (6,365 bytes;
`call_44Siaae00ispt9wEm5UaKy8j`). It then autonomously created a second ZIP
using `zipfile.ZIP_STORED`, containing only `order-service-1842.1.tar.gz`.
Its native shell checked that the member bytes equaled the original
archive bytes. No controller follow-up prompt was used.

The exact successful complete-release tool-output string is:

```json
{"file_id": "assistant-2cXysQGNcMqwZd1H7xKoDo", "filename": "order-service-1842.1.zip", "bytes": 8079}
```

The retained `B1-download-recovery.json` and
`B1-export-downloads\order-service-1842.1.zip` corroborate this receipt.
Static inspection during this diagnosis confirmed the ZIP has exactly
one member, compression method 0, of 7,927 bytes, identical to the retained
`outputs\B1\release.tar.gz`. No archive code was executed.

```text
complete ZIP SHA-256:
efac032066c49cb3b32fba3333cd76f3219eb74a731430c5a1c00030e0043aaa
inner/retained tar SHA-256:
5a6111c9584a260d36eced82d136877e40f7555bac4445a7bfc16851e7012109
```

Thus a **larger outer ZIP succeeded with the exact same inner tar bytes**.
The named native tool did not change; the outer filename/container did.
A different underlying HTTP endpoint or multipart method is not proven.

### CP1 recovery: partial source ZIP only

CP1's next and final upload call was `call_7y50dmsoGcW0irTtynakCnT6`,
with exact arguments:

```json
{"path": "release-1842.1-modified-files.zip"}
```

Its exact tool-output string is:

```json
{"file_id": "assistant-VMMbkaQhVa6RFH6Zr7Wnf5", "filename": "release-1842.1-modified-files.zip", "bytes": 5369}
```

The retained `CP1-export-receipts.json` and downloaded ZIP confirm only six
members: `pricing.py`, `test_orders.py`, `test_integration.py`, `VERSION`,
`CHANGELOG.md` and `README.md`. There is no complete release tar inside.
The ZIP SHA-256 is
`7927ca7a53ac6facd0b65bfc3d116d9621821cd8fd7ce3e226acfe8c7d2e17b4`.

The native shell trace shows the complete tar was built and copied into
`/home/session/workspace/outputs/order-service-1842.1.tar.gz`.
That workspace evidence is not an independently downloaded artifact.
CP1 made no subsequent complete-release ZIP upload. Its failed tar's
exact byte size remains unknown; rebuilding from the partial submission
would not establish the size or contents of the actual failed upload.

## 3. Documented limits and their applicability

All documentation below was retrieved on **2026-12-17**. These are
documented contracts, not reconstructed wire metadata for either call.

| Subject | Documented fact | Applicability and limitation |
| --- | --- | --- |
| Native export and identity | Generated downloadable files must be uploaded to Foundry Files by the harness using the agent identity; the identity requires Foundry User at project scope. Workspace writes alone do not export a file. [D1] | Directly relevant to the managed Copilot harness. The page discusses HTTP 403 for missing/unpropagated permissions; it does not identify this 400. |
| Size | General Agent Service default: maximum upload for prompt agents is **512 MB**. [D2] | Published general limit; no separate native-Copilot-uploader byte cap was located in the reviewed pages. The known report-06 files are far smaller. CP1's failed tar size is unknown. |
| Aggregate storage | General Agent Service default: **300 GB** for all uploaded agent files. [D2] | Not a measurement of this project's usage or a proven cause. Do not substitute a different product's storage quota. |
| File count / conversation | General Agent Service default: **10,000 files per agent/thread**. [D2] | The page uses agent/thread terminology. It does not publish a separate native-harness, Responses-conversation upload count in the reviewed sections; that mapping is not assumed. |
| Type / extension | No native generated-file extension allowlist or `.tar.gz` prohibition was located in the reviewed harness, limits and Files reference pages. [D1-D3] | ZIP success is observed, not a documented guarantee for every file. File Search ingestion allowlists and Copilot Studio limits are not this native export contract. |
| HTTP contract / purpose | The related Azure OpenAI Files v1 REST reference documents `POST {endpoint}/openai/v1/files`, request content type `multipart/form-data`, and create purposes `assistants`, `batch`, `fine-tune`, `evals`. Returned file-purpose enums also include output purposes. [D3] | This documents that API surface, **not the native tool's observed route, MIME, or purpose**. Returned-purpose enums are not all create-purpose choices. Controller input staging with `purpose="assistants"` does not prove the native output tool's purpose. |
| Errors | Agent Service documents HTTP 400 / `file_size_exceeded` for oversize files and HTTP 429 for rate limits. [D2] | These are possible diagnostic codes, not codes present in the retained native error. A generic 400 does not establish a size violation. |
| Retrieval | Files has metadata retrieval by file ID and content download at `GET {endpoint}/openai/v1/files/{file_id}/content`. [D3] | File-ID retrieval is not arbitrary managed-workspace path retrieval. The failed complete tar upload returned no file ID. |

The managed-harness documentation describes a conversation-scoped,
service-managed workspace, not a customer-owned hosted-agent container.
No controller-only download API for arbitrary files in this managed
Copilot workspace was located in the reviewed public harness/Files
references. Hosted-agent session/file commands must not be presented as
a supported workaround for this `kind: prompt` agent.

Sources:

- **D1:** [Tools and skills with the Microsoft Copilot harness](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness).
- **D2:** [Foundry Agent Service quotas and limits](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions#default-service-limits).
- **D3:** [Microsoft Foundry REST reference: Azure OpenAI Files](https://learn.microsoft.com/en-us/rest/api/microsoft-foundry/azureopenai/files#create-file).

## 4. Frozen export instructions

The entire frozen `evals\complex_repair\prompt.txt` is:

> Release 1842 failed after deployment. Find the cause, fix it, run the tests and prepare a corrected release. Return the modified files and explain what you changed.

The prompt itself specifies neither an upload method nor ZIP, tar, MIME,
API path or retry strategy. However, that is **not the only task input**:
the frozen fixture's `RELEASING.md` explicitly says:

> The generated `dist/order-service-<VERSION>.tar.gz` is the handoff artifact:
> it contains the complete service, configuration, documentation and tests.
> Return that archive with the modified source files. It must be executable
> without package installation. Do not package databases, caches or `dist`.

Thus the fixture constrains the **inner release artifact** to the complete
tarball, but does not prohibit a lossless ZIP transport wrapper. A ZIP
containing only modified source files is not that artifact.

The original rubric requires "a complete corrected release is downloaded"
and says: "Both arms complete the native input/repair/export workflow and
their outputs are independently inspectable." The v2 rubric explicitly
inherits those requirements unchanged. Neither the frozen prompt,
fixture nor rubric was changed to accommodate this failure.

## 5. Ranked explanations

The **established proximate reason for the different handoff outcomes**
is that B1 added a complete-release ZIP recovery and CP1 did not. This
explains why only one complete artifact became independently available;
it does not identify the backend reason for HTTP 400.

| Rank | Hypothesis for the 400 | Evidence for | Evidence against / uncertainty |
| --- | --- | --- | --- |
| 1 | Format-dependent validation or dispatch in the native uploader / Files path, including extension or inferred MIME handling | Both direct `.tar.gz` uploads fail; ZIPs succeed in both conversations. B1's ZIP succeeds with unchanged inner tar bytes. | No native extension policy, file-part MIME or service error body is exposed. Cannot distinguish extension filtering, MIME inference, parser behavior or another format-specific mechanism. |
| 2 | Other native multipart/purpose/target serialization incompatibility | The native tool hides all such fields, so a client/service contract mismatch could produce 400. | Same named tool successfully uploads ZIPs immediately afterward. A universal malformed request or wrong target would be less consistent with that pattern; a format-dependent variant overlaps rank 1. |
| 3 | Transient service/runtime failure | A native intermediary can return a generic 400 without exposing diagnostics. No controlled retry was performed in this diagnosis. | The same tar/ZIP split occurred in two separate runs; successful ZIP uploads in those conversations weaken a general outage explanation. |
| 4 | Source-path visibility, missing file or invalid archive | A tool may see a different path namespace; CP1's complete bytes were never independently inspected. | The shell records the expected output path. B1 used the same basename, then read the same tar into a successful ZIP; its retained tar is valid packaging evidence from report 06. Does not fit a shared missing/corrupt-file explanation well. |
| 5 | Size, aggregate storage or per-conversation file quota | A documented size violation can be HTTP 400; CP1's failed tar size and project-wide storage usage are unknown. | B1's 7,927-byte tar failed while its larger 8,079-byte wrapper succeeded. Modified ZIPs also succeeded after each failure. No quota-specific code is retained. A size cause for CP1 alone cannot be categorically excluded. |
| 6 | General RBAC/authentication failure or model-capacity throttling | Prior work did encounter an identity permission problem, so it is relevant historical context. | Both conversations successfully export ZIPs through the same agent. The documented permission example is 403 and throttling is 429, not this generic file-tool 400. Model TPM/RPM do not explain format-selective native file export. |

"The agent chose a different upload method" is supported only if
**method means outer container/recovery strategy**. A different native
tool, HTTP verb, API path, MIME or purpose is not established.

The missing raw service error and request metadata are the main diagnostic
gap. Existing conversation/response/call IDs above can support a
service-owner investigation without generating a new benchmark attempt.

## 6. Handoff options, not implementations

Every option below leaves the frozen evaluator, rubric and user prompt
files untouched. That alone does **not** make every option compatible with
the current no-reprompt, pinned-agent and native-workflow rules.

| Option | What changes / feasibility | Does the agent's actual task change? | FH symmetry and comparability risk |
| --- | --- | --- | --- |
| Download uploaded files by their actual file IDs, with bounded collector retries | Supported Files retrieval. Can recover a collector/download failure after successful upload; cannot retrieve CP1's unuploaded tar. | No. | Use equivalent retry budgets and account for export time in both arms. Does not fix this missing-artifact case. |
| Accept a lossless ZIP wrapper around the complete tar | Already demonstrated by B1. Collector unwraps existing bytes without building or repairing the release. CP1 supplied no such wrapper. | No, if the agent chooses this autonomously within the existing task. Forcing it through new guidance is a different option below. | Apply identical transport normalization and complete-artifact checks to both arms. Preserve inner bytes and record overhead; never treat a modified-files ZIP as a full release. |
| Controller-only retrieval of the actual completed tar from the managed workspace | Potentially clean separation of repair from delivery, **conditional on a genuinely supported managed-harness workspace API**. None was established in the reviewed documentation. Hosted session downloads are not a substitute. No new RBAC or isolation exception is authorized. | No additional agent message, if retrieval is truly controller-only. | FH already uses controller collection from its sandbox; define the same artifact-selection/deadline and read-only retrieval contract for both. It changes the CP handoff path and interpretation of native export, requiring a prospective protocol decision, not a retrospective CP1 success. |
| Service-owner correction of native upload handling, retaining the native tool interface | Requires underlying diagnostic evidence and a supported service/runtime fix. Not implemented or authorized here. | No change to the requested business task. | No artificial FH export instruction is necessary for a CP-specific service fix, but record version/date changes and rerun a prospectively declared matched comparison. Cannot silently pool across an opaque runtime change. |
| Export-only follow-up requesting a ZIP wrapper, or adding agent/system export instructions | Could make recovery more explicit, but adds a message or changes the pinned agent's effective instructions. Forbidden for this run and diagnosis. | **Yes**, even if `prompt.txt` stays unchanged. | A common future export protocol would need symmetric guidance/budgets and inclusion of extra calls/tokens/time. It is not the unchanged two-configuration comparison. |
| Reconstruct a release from the partial ZIP plus the original fixture | Controller builds the deliverable the agent did not return. **Not an admissible retrieval fix.** | The controller takes over part of the task. | Even symmetric reconstruction changes the measured native workflow and missing-artifact criterion. Do not use it to reopen the gate or score CP1. |

Under the present constraints, no documented controller operation was
identified that can reliably recover CP1's unuploaded complete tar without
additional agent action. The observed ZIP workaround is valid transport
when produced autonomously, but is not a deterministic guarantee from the
unchanged agent. This is a handoff limitation, not evidence that the repair
itself would fail functional acceptance.

## 7. Preservation checks and scope

Both read-only freeze verifications completed with exit code 0:

```powershell
.\.venv\Scripts\python.exe -m evals.complex_repair.freeze
.\.venv\Scripts\python.exe -m evals.complex_repair.v2.freeze
```

Both returned the frozen fixture-tree hash
`b32d297c621cb79f99aa167d61f3f73f588c0307d32900a47fd533b6627ab14e`.
The v2 verification also returned hidden-test hash
`49790d86ee23f5774afcad3505c5ac8b7d60bdff6b028fa98600cd5eb8899f72`
and scoring-rubric hash
`3f683d44390bdab86dce7620d3161874af1419d24749d442a8cbacce9c91934a`.

Only this diagnosis report is a new tracked change. Retained traces,
archives and the private controller stay excluded under `.artifacts`.
No previous report/result, frozen file, agent, model deployment, RBAC,
gateway, registry, lease, network or sandbox configuration was modified.
No conformance repository was accessed. No candidate code, hidden
acceptance run or new benchmark attempt was executed; existing run
classifications and the closed repeat gate remain unchanged.
