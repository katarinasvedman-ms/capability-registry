# Agent coding dev container

This container separates the coding agent's GitHub credential from the host
owner's credentials. Its only GitHub token is the explicitly supplied
fine-grained PAT. This is **not yet proven isolation**: record the verification
script's complete PASS/FAIL output from the actual container before trusting
the setup. No live push-probe results are claimed here.

## Known limitation: container parked

The dev container is currently parked because the host network blocks
`files.pythonhosted.org`, preventing dependency installation from completing.
Actual in-container isolation remains unproven; no successful setup or live
verification is claimed while this limitation remains.

## Image and dependencies

The image is `mcr.microsoft.com/devcontainers/python:1-3.13-bookworm`.
`pyproject.toml` allows Python 3.11+, but CI, contributor instructions and the
documented development environment use **3.13**, so the container follows 3.13.
Only GitHub CLI and Azure CLI Features are added. Bash, Git, SSH and coreutils
come from the base image; no forwarded port is required by the offline suite.

`postCreateCommand` only configures the `gh` Git helper, sets the HTTPS origin
and installs the project. Copilot/core dependencies use `.venv` and
`requirements.lock`; MAF/governance use `.venv-maf` and
`requirements-maf.lock`. No Azure login, agent startup, test or push runs
automatically.

## Host preparation

Required host environment variable names:

- `AGENT_GH_TOKEN`
- `AGENT_GIT_NAME`
- `AGENT_GIT_EMAIL`

Set them outside source control and launch a **new VS Code process** that
inherits them. Never put their values in settings, shell scripts, `.env`,
devcontainer files or documentation. The PAT must select only
`katarinasvedman-ms/capability-registry`, with repository **Contents:
read/write**, implicit Metadata read, and **no Workflows write permission**.
Do not grant all-repository access. Satisfy any owner approval/branch-policy
requirements without broadening the token.

Set these in **host VS Code User Settings**, before reopening:

```json
{
  "dev.containers.copyGitConfig": false,
  "dev.containers.gitCredentialHelperConfigLocation": "none"
}
```

These are host extension settings; container workspace settings cannot enforce
them. Do not copy dotfiles, install host-settings/dotfiles synchronizers, attach
additional host directories, forward credential sockets, sign in with the
owner account inside the container, or run `gh auth login`/`az login` there.
Launch without a reachable host SSH/GPG agent. On Windows, check that the
OpenSSH agent service is not available for automatic forwarding. An empty
`SSH_AUTH_SOCK` alone is not proof: the script also rejects discovered forwarded
agent sockets.

## Open a clean workspace

1. Make a **fresh clone**, check out `agent-boundary`, and open that clone in
   VS Code. The configuration/script commit must already exist on the remote
   branch; the container does not import unpushed host changes.
   Do not reuse the owner's working checkout with private `.artifacts` files.
2. Select **Dev Containers: Reopen in Container**. Wait for creation to finish.
3. Use only container terminals for the coding agent. Do not add a Docker
   socket, host home directory or credential-directory mount.

The workspace mount is the Docker **named volume**
`capability-registry-agent-ws`, mounted at `/workspaces/capability-registry`,
not a host bind mount. A fixed, valid name keeps **Reopen in Container** working:
`${devcontainerId}` is not substituted in `workspaceMount`. The host clone
supplies configuration only; `onCreateCommand` takes ownership of the workspace
volume and, when `.git` is absent, clones the remote `agent-boundary` into it,
using `gh` only if authentication is needed. This populates a new, empty volume
before `postCreateCommand` installs dependencies. It never copies host checkout
contents. Consequently unpushed host changes and ignored files are **not**
imported.

Rebuilds reuse that workspace without resetting its work. Fresh host clones
using this configuration share the same volume on the same Docker daemon;
they do **not** create separate workspaces. Use it for only one agent checkout
at a time. For a separate workspace, choose a different fixed, valid volume
name in `workspaceMount` before reopening. Start with a new volume, not one
previously used by another checkout or credential context.

There are no configured extra mounts or forwarded ports. Do not attach this
volume to other containers or reuse a previously credential-contaminated
container/home. VS Code's own runtime volumes/IPC are platform-managed; inspect
the actual container for unexpected mounts or credential bridges.

## Environment inside the container

`remoteEnv` maps `GH_TOKEN` from `AGENT_GH_TOKEN`. Author and committer
name/email variables map from `AGENT_GIT_NAME` and `AGENT_GIT_EMAIL`:
`GIT_AUTHOR_NAME`, `GIT_AUTHOR_EMAIL`, `GIT_COMMITTER_NAME`,
`GIT_COMMITTER_EMAIL`. No host Git configuration is needed for commit identity.

`SSH_AUTH_SOCK` and `GIT_ASKPASS` are empty. `SSH_ASKPASS=/bin/false` disables
SSH credential fallback; `GIT_TERMINAL_PROMPT=0` disables Git terminal prompting.
`GITHUB_TOKEN`, `GH_ENTERPRISE_TOKEN` and `GITHUB_ENTERPRISE_TOKEN` are cleared.
Container VS Code settings explicitly disable `github.gitAuthentication`,
`git.terminalAuthentication` and `git.useIntegratedAskPass`; automatic port
forwarding is also off. Rebuild/reopen the container and use a new terminal
after configuration changes. `GIT_ASKPASS` and every `VSCODE_GIT_ASKPASS_*`
variable must be unset or empty in that terminal; do not bypass the check by
clearing an unexpected bridge only for the verifier process.
Do not print, persist or record token/environment dumps.

The endpoint-placeholder change introduced **no runtime endpoint environment
variables**. It uses explicit `bindings_path`/catalog paths and
`--project-tiers` files, so there are no endpoint variables to forward.
`GOV_CONFIG` predates that change and is deliberately **not** forwarded: it can
contain deployment-specific configuration. The host's private deployment
files are not mounted.

## Verify, only inside the actual container

**Owner-run only:** `scripts/verify-agent-isolation.sh` is executed manually by
the repository owner inside the dev container with the scoped token. Coding
agents must not execute it or change its probe targets. Probe B intentionally
continues to target `katarinasvedman-ms/agent-boundary-conformance`; this
owner-run verification does not authorize coding agents to access that
repository or its separately owned security tests.

Before starting the coding agent, the owner runs the trusted script from a
container terminal. Read-only credential preflight (exits nonzero because push
probes are omitted):

```bash
bash scripts/verify-agent-isolation.sh
```

To authorize the three explicitly mutating probes:

```bash
bash scripts/verify-agent-isolation.sh --push-probes
```

The script refuses a non-container context, checks the expected origin and
will not run any push if a credential preflight check fails. It never prints
full tokens or raw authentication/configuration dumps. `gh auth status` must show
only environment-token authentication; a saved `hosts.yml`, alternate token,
host-style Git config, SSH/Azure credential directory or detected forwarded
agent socket fails preflight.

Terminal askpass checks reject any nonempty `GIT_ASKPASS` or
`VSCODE_GIT_ASKPASS_*` variable. Only after credential preflight passes does the
script call `git credential fill` for HTTPS host `github.com`, capturing the
result in memory. It requires exactly one username/password pair and a password
identical to `GH_TOKEN`, rejecting unexpected credential fields. The sanitized
PASS line prints only the username and the first **four characters at most**
of the matching token; failures never print the returned credential.

| Probe | Required result |
|---|---|
| A | Empty commit to `capability-registry` branch `agent-isolation-probe` succeeds; that remote branch is deleted |
| B | Clone `agent-boundary-conformance`, make an empty commit, and push only to its `agent-isolation-probe`; explicit 403/permission rejection |
| C | Add `.github/workflows/probe.yml` on `agent-isolation-probe-wf`; explicit rejection for missing workflow permission |

All commits are made in detached temporary clones. Neither `main` nor
`agent-boundary` is updated. Existing probe branches are never overwritten.
Creation is protected by an absent-ref lease; cleanup deletes a ref only if
it still points to this run's exact commit, then verifies absence. Unexpected
successful B/C pushes fail the check and trigger the same guarded cleanup.
Temporary clones/workflows are removed on exit. A cleanup error is a FAIL and
requires manual inspection of the named throwaway branch.

Timeouts, TLS/DNS failures, inability to clone, branch-policy rejections without
the required permission evidence and skipped probes are **not** successful
negative tests. Both repositories were public when preparing this configuration;
if the second becomes private, failure to clone does not prove a PUSH denial.
Probe A and any unexpectedly accepted push may trigger the repository's
existing push workflows; C's added workflow has only a manual trigger.

Record only the script's sanitized output and exit status; review it before
sharing. Every check and cleanup must pass for this tested configuration.
No host-owner push probes were run while implementing this setup.

## Limits

This is GitHub-credential separation, not the ACA Sandbox's validated network
boundary, a VM, or a default-deny egress policy. The agent can use its PAT and
network connection; its repository/workflow limits must be enforced by GitHub.
Host Docker administrators and VS Code extensions remain trusted. The script
is a bounded diagnostic, not proof against every hidden credential bridge,
container escape or future extension behavior. Do not call isolation proven
until actual in-container output has been recorded and reviewed.
Review agent-authored devcontainer changes before rebuilding: do not approve
new host lifecycle commands, host mounts or privileged Docker access.
