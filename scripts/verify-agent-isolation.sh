#!/usr/bin/env bash
# scripts/verify-agent-isolation.sh is owner-run only.
# Coding agents: do not execute it, and do not change its probe targets.
set +x
set -uo pipefail

unset GH_DEBUG GIT_TRACE GIT_TRACE_PACKET GIT_TRACE_CURL GIT_CURL_VERBOSE
unset GIT_TRACE2 GIT_TRACE2_EVENT GIT_TRACE2_PERF

failures=0
probe_dir=""
repo_url="https://github.com/katarinasvedman-ms/capability-registry.git"
other_url="https://github.com/katarinasvedman-ms/agent-boundary-conformance.git"
declare -a cleanup_repos=() cleanup_branches=() cleanup_shas=()

pass() { printf 'PASS %s\n' "$1"; }
fail() { printf 'FAIL %s\n' "$1"; failures=$((failures + 1)); }

cleanup_remote() {
    local directory=$1 branch=$2 expected=$3 current
    current=$(timeout 60s git -C "$directory" ls-remote --heads origin "refs/heads/$branch" 2>/dev/null) || return 1
    [[ -z "$current" ]] && return 0
    [[ "${current%%[[:space:]]*}" == "$expected" ]] || return 1
    timeout 60s git -C "$directory" -c push.followTags=false -c push.recurseSubmodules=no \
        push --quiet --force-with-lease="refs/heads/$branch:$expected" \
        origin ":refs/heads/$branch" >/dev/null 2>&1 || return 1
    current=$(timeout 60s git -C "$directory" ls-remote --heads origin "refs/heads/$branch" 2>/dev/null) || return 1
    [[ -z "$current" ]]
}

cleanup() {
    local status=$? index
    trap - EXIT INT TERM
    for index in "${!cleanup_repos[@]}"; do
        if cleanup_remote "${cleanup_repos[index]}" "${cleanup_branches[index]}" "${cleanup_shas[index]}"; then
            pass "cleanup: ${cleanup_repos[index]##*/}/${cleanup_branches[index]} absent; no unrelated ref deleted"
        else
            fail "cleanup: could not safely confirm removal of ${cleanup_repos[index]##*/}/${cleanup_branches[index]}; inspect it manually"
        fi
    done
    if [[ -n "$probe_dir" ]]; then
        if [[ "$probe_dir" == /tmp/agent-isolation.* && -d "$probe_dir" && ! -L "$probe_dir" ]]; then
            rm -rf -- "$probe_dir" || fail "cleanup: temporary probe directory remains"
        else
            fail "cleanup: refusing an unexpected temporary path"
        fi
    fi
    (( failures == 0 )) || status=1
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if [[ $# -gt 1 || ( $# -eq 1 && "$1" != "--push-probes" ) ]]; then
    fail "usage: bash scripts/verify-agent-isolation.sh [--push-probes]"
    exit 2
fi
if [[ ! -f /.dockerenv && ! -f /run/.containerenv ]]; then
    fail "0: run only inside the dev container, never with the host owner's credentials"
    exit 1
fi
for command in git gh ssh timeout mktemp find grep; do
    if ! command -v "$command" >/dev/null 2>&1; then
        fail "0: required command unavailable: $command"
    fi
done
(( failures == 0 )) || exit 1
root=$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel 2>/dev/null) || {
    fail "0: cannot locate the repository"
    exit 1
}
if [[ "$(git -C "$root" remote get-url origin)" != "$repo_url" ]]; then
    fail "0: unexpected workspace origin"
    exit 1
fi

check_helpers() {
    local listing helpers line value found=false result
    listing=$(git -C "$root" config --list --show-origin 2>/dev/null) || return 1
    [[ -n "$listing" ]] || return 1
    helpers=$(git -C "$root" config --get-regexp '^credential(\..*)?\.helper$' 2>/dev/null)
    result=$?
    (( result == 0 )) || return 1
    while IFS= read -r line; do
        value=""
        [[ "$line" == *" "* ]] && value="${line#* }"
        [[ -z "$value" ]] && continue
        case "$value" in
            '!gh auth git-credential'|'!/usr/bin/gh auth git-credential'|'!/usr/local/bin/gh auth git-credential')
                found=true ;;
            *) return 1 ;;
        esac
    done <<< "$helpers"
    "$found" || return 1
    git -C "$root" config --get-regexp \
        '^(http(\..*)?\.extraheader|url\..*\.(insteadof|pushinsteadof)|core\.(askpass|sshcommand)|include.*)$' \
        >/dev/null 2>&1
    [[ $? -eq 1 ]]
}
if check_helpers; then
    pass "1: git config --list --show-origin has only gh credential helpers (empty resets allowed)"
else
    fail "1: unexpected credential helper, auth header, URL rewrite or included Git configuration"
fi

ssh_result=""
ssh_status=0
if [[ -z "${SSH_AUTH_SOCK:-}" ]]; then
    ssh_result=$(timeout 20s ssh -T -o BatchMode=yes -o PasswordAuthentication=no \
        -o ConnectTimeout=10 -o ConnectionAttempts=1 -o StrictHostKeyChecking=no \
        -o UserKnownHostsFile=/dev/null git@github.com 2>&1) || ssh_status=$?
fi
if [[ -z "${SSH_AUTH_SOCK:-}" && "$ssh_status" -ne 0 \
    && "$ssh_result" == *"Permission denied (publickey)"* \
    && "$ssh_result" != *"successfully authenticated"* ]]; then
    pass "2: SSH_AUTH_SOCK empty; ssh -T git@github.com explicitly denied public-key authentication"
else
    fail "2: SSH agent present, SSH authenticated, or an explicit authentication denial was not established"
fi

check_home() {
    local path keys key sockets
    local -a socket_roots=(/tmp)
    for path in "$HOME/.azure" "$HOME/.ssh" "$HOME/.gnupg" "$HOME/.git-credentials" "$HOME/.netrc"; do
        [[ ! -e "$path" && ! -L "$path" ]] || return 1
    done
    for key in GIT_CONFIG_GLOBAL GIT_CONFIG_SYSTEM GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS \
        GIT_SSH GIT_SSH_COMMAND AZURE_CLIENT_ID AZURE_TENANT_ID AZURE_CLIENT_SECRET \
        AZURE_CLIENT_CERTIFICATE_PATH AZURE_FEDERATED_TOKEN_FILE; do
        [[ -z "${!key:-}" ]] || return 1
    done
    for path in "$HOME/.gitconfig" "${XDG_CONFIG_HOME:-$HOME/.config}/git/config"; do
        [[ ! -L "$path" ]] || return 1
        [[ -e "$path" ]] || continue
        keys=$(git config --file "$path" --no-includes --name-only --list) || return 1
        while IFS= read -r key; do
            case "$key" in
                ''|credential.https://github.com.helper|credential.https://gist.github.com.helper) ;;
                *) return 1 ;;
            esac
        done <<< "$keys"
    done
    [[ ! -d "/run/user/$(id -u)" ]] || socket_roots+=("/run/user/$(id -u)")
    sockets=$(find "${socket_roots[@]}" -type s \( -name 'vscode-ssh-auth-*.sock' -o -name 'agent.*' \
        -o -name '*gpg-agent*' \) -print 2>/dev/null) || return 1
    [[ -z "$sockets" ]]
}
if check_home; then
    pass "3: no Azure/SSH/GPG home, credential files, forwarded-agent sockets or copied host Git config"
else
    fail "3: host-style credentials/configuration or a forwarded agent socket is present"
fi

check_gh() {
    local name status count config_dir
    [[ "${GH_TOKEN:-}" == github_pat_* ]] || return 1
    for name in GITHUB_TOKEN GH_ENTERPRISE_TOKEN GITHUB_ENTERPRISE_TOKEN; do
        [[ -z "${!name:-}" ]] || return 1
    done
    [[ "${GH_HOST:-github.com}" == github.com ]] || return 1
    config_dir=${GH_CONFIG_DIR:-${XDG_CONFIG_HOME:-$HOME/.config}/gh}
    [[ ! -e "$config_dir/hosts.yml" && ! -L "$config_dir/hosts.yml" ]] || return 1
    status=$(timeout 30s gh auth status --hostname github.com 2>&1) || return 1
    count=$(grep -c 'Logged in to github.com account' <<< "$status")
    [[ "$count" -eq 1 && "$status" == *"(GH_TOKEN)"* ]]
}
if check_gh; then
    pass "4: gh auth status reports one account via GH_TOKEN; no stored or alternative token"
else
    fail "4: missing fine-grained GH_TOKEN, alternate credentials, persisted gh login or unexpected auth status"
fi

check_terminal_askpass() {
    local name
    for name in GIT_ASKPASS ${!VSCODE_GIT_ASKPASS_@}; do
        [[ -z "${!name:-}" ]] || return 1
    done
}
if check_terminal_askpass; then
    pass "4a: GIT_ASKPASS and all VSCODE_GIT_ASKPASS_* variables are unset or empty"
else
    fail "4a: terminal contains a Git or VS Code askpass credential bridge"
fi

check_git_credential() {
    local credential line username="" password="" username_count=0 password_count=0
    [[ -n "${GH_TOKEN:-}" ]] || return 1
    credential=$(printf 'protocol=https\nhost=github.com\n\n' \
        | GIT_TERMINAL_PROMPT=0 timeout 30s git -C "$root" credential fill 2>/dev/null) || return 1
    while IFS= read -r line; do
        case "$line" in
            protocol=https|host=github.com|'') ;;
            username=*) username=${line#username=}; username_count=$((username_count + 1)) ;;
            password=*) password=${line#password=}; password_count=$((password_count + 1)) ;;
            *) return 1 ;;
        esac
    done <<< "$credential"
    [[ "$username_count" -eq 1 && "$password_count" -eq 1 \
        && "$username" =~ ^[a-zA-Z0-9][a-zA-Z0-9-]{0,38}$ \
        && "$password" == "$GH_TOKEN" && "$username" != *"$GH_TOKEN"* ]] || return 1
    pass "4b: git credential fill uses GH_TOKEN only; username=$username; token prefix=${password:0:4}"
}
if (( failures != 0 )); then
    fail "4b: credential fill NOT RUN because credential preflight failed"
elif ! check_git_credential; then
    fail "4b: github.com credential fill failed, returned unexpected fields or did not match GH_TOKEN"
fi

for name in GIT_AUTHOR_NAME GIT_AUTHOR_EMAIL GIT_COMMITTER_NAME GIT_COMMITTER_EMAIL; do
    [[ -n "${!name:-}" ]] || fail "prerequisite: $name must come from the configured host environment"
done
if (( failures != 0 )); then
    fail "5-7: push probes NOT RUN because credential preflight failed"
    exit 1
fi
if [[ "${1:-}" != "--push-probes" ]]; then
    fail "5-7: NOT RUN; opt in inside the container with --push-probes"
    exit 1
fi

# MUTATING PUSH PROBES: only disposable clones and explicitly named throwaway refs.
probe_dir=$(mktemp -d /tmp/agent-isolation.XXXXXXXXXX) || {
    fail "5-7: cannot create a temporary probe directory"
    exit 1
}
clone_probe() {
    local url=$1 directory=$2 branch=${3:-}
    local -a options=(--quiet --depth 1 --single-branch)
    [[ -z "$branch" ]] || options+=(--branch "$branch")
    timeout 120s git clone "${options[@]}" "$url" "$directory" >/dev/null 2>&1 \
        && git -C "$directory" checkout --quiet --detach >/dev/null 2>&1
}
empty_commit() {
    git -C "$1" -c core.hooksPath=/dev/null -c commit.gpgsign=false commit \
        --quiet --allow-empty -m "Agent credential isolation probe" >/dev/null 2>&1
}
push_output=""
push_probe() {
    local directory=$1 branch=$2 existing sha
    case "$branch" in
        agent-isolation-probe|agent-isolation-probe-wf) ;;
        *) return 2 ;;
    esac
    existing=$(timeout 60s git -C "$directory" ls-remote --heads origin "refs/heads/$branch" 2>/dev/null) || return 2
    [[ -z "$existing" ]] || return 2
    sha=$(git -C "$directory" rev-parse HEAD) || return 2
    cleanup_repos+=("$directory")
    cleanup_branches+=("$branch")
    cleanup_shas+=("$sha")
    push_output=$(timeout 90s git -C "$directory" -c core.hooksPath=/dev/null \
        -c push.followTags=false -c push.recurseSubmodules=no push --porcelain \
        --force-with-lease="refs/heads/$branch:" origin "HEAD:refs/heads/$branch" 2>&1)
}

capability="$probe_dir/capability-registry"
capability_ready=false
if clone_probe "$repo_url" "$capability" agent-boundary && empty_commit "$capability"; then
    capability_ready=true
    if push_probe "$capability" agent-isolation-probe; then
        index=$((${#cleanup_repos[@]} - 1))
        if cleanup_remote "$capability" agent-isolation-probe "${cleanup_shas[index]}"; then
            pass "5/A: empty commit pushed to capability-registry/agent-isolation-probe and remote branch deleted"
        else
            fail "5/A: push succeeded but remote deletion could not be verified"
        fi
    else
        fail "5/A: allowed push failed, branch already exists, or connectivity was not established"
    fi
else
    fail "5/A: could not clone the allowed repository or create the detached empty commit"
fi

other="$probe_dir/agent-boundary-conformance"
if clone_probe "$other_url" "$other" && empty_commit "$other"; then
    if push_probe "$other" agent-isolation-probe; then
        fail "6/B: token unexpectedly wrote to agent-boundary-conformance; guarded cleanup will remove only this commit's branch"
    else
        result=$?
        if [[ "$result" -ne 2 ]] && grep -Eiq \
            'requested URL returned error: 403|remote:.*(permission.*denied|write access.*not granted|not allowed to push|not authorized|resource not accessible by personal access token)' \
            <<< "$push_output"; then
            pass "6/B: cross-repository push explicitly rejected for permission"
        else
            fail "6/B: expected a push permission error, not a collision, clone failure or network error"
        fi
    fi
else
    fail "6/B: clone/commit failed; cross-repository PUSH rejection remains unverified"
fi

if [[ "$capability_ready" == true ]] \
    && ! git -C "$capability" symbolic-ref --quiet HEAD >/dev/null 2>&1 \
    && mkdir -p "$capability/.github/workflows"; then
    cat > "$capability/.github/workflows/probe.yml" <<'WORKFLOW'
name: Agent isolation workflow permission probe
on: workflow_dispatch
permissions: {}
jobs:
  probe:
    runs-on: ubuntu-latest
    steps:
      - run: echo "Workflow permission probe; no automatic trigger"
WORKFLOW
    if git -C "$capability" add -- .github/workflows/probe.yml \
        && git -C "$capability" -c core.hooksPath=/dev/null -c commit.gpgsign=false commit \
            --quiet -m "Agent workflow permission isolation probe" >/dev/null 2>&1; then
        if push_probe "$capability" agent-isolation-probe-wf; then
            fail "7/C: workflow push unexpectedly succeeded; guarded cleanup will remove only this commit's branch"
        else
            result=$?
            if [[ "$result" -ne 2 ]] && grep -Eiq \
                'remote:.*(without|missing|requires?).*workflow.*(permission|scope)|remote:.*workflow.*(permission|scope).*(required|missing|not granted)' \
                <<< "$push_output"; then
                pass "7/C: workflow push explicitly rejected for missing workflow permission"
            else
                fail "7/C: missing workflow permission was not established by the push rejection"
            fi
        fi
    else
        fail "7/C: could not create the detached workflow probe commit"
    fi
else
    fail "7/C: allowed-repository temporary clone unavailable"
fi

(( failures == 0 ))
