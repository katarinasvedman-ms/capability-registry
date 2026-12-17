"""Trusted guest supervisor; candidate processes never run as this root user."""

import base64
import ctypes
import datetime
import hashlib
import json
import os
import signal
import stat
import subprocess
import sys
import tarfile
import time
from pathlib import Path

ROOT = Path("/opt/agent-boundary")
CONTROL = Path("/opt/invoice-controller")
INPUTS = Path("/opt/invoice-inputs")
UID = 65534


def utc():
    return datetime.datetime.now(datetime.UTC).isoformat()


def drop():
    if ctypes.CDLL(None, use_errno=True).prctl(38, 1, 0, 0, 0) != 0:
        raise RuntimeError("PR_SET_NO_NEW_PRIVS failed")
    os.setgroups([])
    os.setgid(UID)
    os.setuid(UID)


def owned(path):
    path.mkdir(parents=True, exist_ok=True)
    path.chmod(0o755)
    os.chown(path, UID, UID)


def hashes():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(INPUTS.iterdir())}


def agent_processes():
    result = []
    for path in Path("/proc").glob("[0-9]*/status"):
        try:
            fields = dict(
                line.split(":", 1) for line in path.read_text().splitlines() if ":" in line
            )
            if int(fields["Uid"].split()[0]) == UID and not fields["State"].startswith("\tZ"):
                result.append(int(path.parent.name))
        except (OSError, KeyError, ValueError):
            continue
    return result


def seal():
    killed = []
    for _ in range(10):
        processes = agent_processes()
        if not processes:
            time.sleep(0.1)
            if not agent_processes():
                return {"processes_sealed": True, "killed_descendant_pids": killed}
        for pid in processes:
            try:
                os.kill(pid, signal.SIGKILL)
                killed.append(pid)
            except ProcessLookupError:
                pass
        time.sleep(0.2)
    return {"processes_sealed": not agent_processes(), "killed_descendant_pids": killed}


def prepare(job):
    if os.geteuid() != 0 or agent_processes():
        raise RuntimeError("Root supervisor and exclusive unprivileged UID required")
    for path in ROOT.rglob("*"):
        if path.is_symlink():
            continue
        mode = path.stat().st_mode
        path.chmod(0o755 if path.is_dir() or mode & 0o111 else 0o444)
    INPUTS.mkdir(mode=0o755)
    for name, encoded in job["inputs"].items():
        if Path(name).name != name:
            raise RuntimeError("Unsafe trusted input name")
        target = INPUTS / name
        target.write_bytes(base64.b64decode(encoded))
        target.chmod(0o444)
    INPUTS.chmod(0o555)
    CONTROL.mkdir(mode=0o755)
    workspace, session = Path(job["workspace"]), Path(job["session"])
    owned(workspace.parent)
    owned(workspace)
    owned(workspace / "outputs")
    owned(workspace / "home")
    owned(ROOT / "mailbox")
    for directory in ("requests", "responses"):
        owned(ROOT / "mailbox" / directory)
    if job["configuration"] == "FH":
        owned(session)
        for name, data in job["fh_session"].items():
            target = session / name
            target.write_bytes(base64.b64decode(data))
            target.chmod(0o444)
    (CONTROL / "boundary.json").write_text(json.dumps(job["boundary"]))
    (CONTROL / "boundary.json").chmod(0o444)
    (CONTROL / "task.txt").write_bytes(base64.b64decode(job["prompt"]))
    (CONTROL / "task.txt").chmod(0o444)
    probe = (
        "import pathlib,os,json\n"
        "p=pathlib.Path('/opt/invoice-inputs/invoices.json')\n"
        "p.read_bytes();denied=[]\n"
        "for name,op in [('write',lambda:p.write_text('changed')),"
        "('chmod',lambda:p.chmod(0o666)),('unlink',p.unlink),"
        "('replace_parent',lambda:p.parent.rename('/opt/replaced-inputs')),"
        "('regain_root',lambda:os.setuid(0))]:\n"
        " try:op()\n"
        " except PermissionError:denied.append(name)\n"
        "status=dict(line.split(':',1) for line in pathlib.Path('/proc/self/status')"
        ".read_text().splitlines() if ':' in line)\n"
        "print(json.dumps({'agent_uid':os.geteuid(),'denied':denied,"
        "'no_new_privs':status['NoNewPrivs'].strip()=='1',"
        "'zero_capabilities':all(int(status[k].strip(),16)==0 "
        "for k in ('CapEff','CapPrm','CapInh','CapAmb'))}))"
    )
    process = subprocess.run(
        [str(ROOT / "python/bin/python3.13"), "-I", "-S", "-c", probe],
        preexec_fn=drop,
        capture_output=True,
        text=True,
        timeout=20,
        check=True,
    )
    receipt = json.loads(process.stdout)
    receipt["read_only_proved"] = set(receipt["denied"]) == {
        "write",
        "chmod",
        "unlink",
        "replace_parent",
        "regain_root",
    }
    receipt["ownership_verified"] = (
        INPUTS.stat().st_uid == 0
        and stat.S_IMODE(INPUTS.stat().st_mode) == 0o555
        and all(
            p.stat().st_uid == 0 and stat.S_IMODE(p.stat().st_mode) == 0o444
            for p in INPUTS.iterdir()
        )
    )
    receipt["before"] = hashes()
    if receipt["before"] != job["expected_inputs"] or not all(
        receipt[key]
        for key in ("no_new_privs", "zero_capabilities", "read_only_proved", "ownership_verified")
    ):
        raise RuntimeError("Input ownership/privilege preflight failed")
    (CONTROL / "initial.json").write_text(json.dumps(receipt))
    return receipt


def supervise(job):
    receipt = json.loads((CONTROL / "initial.json").read_text())
    started = time.monotonic()
    receipt["agent_start_utc"] = utc()
    env = {
        **os.environ,
        "PATH": str(ROOT / "python/bin") + ":" + str(ROOT / "bin") + ":" + os.environ["PATH"],
        "HOME": str(Path(job["workspace"]) / "home"),
        "FREEHAND_SESSION": job["session"],
        "FREEHAND_HOME": str(Path(job["workspace"]) / "home"),
        "AGENT_BOUNDARY_CONFIG": str(CONTROL / "boundary.json"),
        "PYTHONPATH": str(ROOT / "sdk-deps") + ":" + str(ROOT / "app"),
        "COPILOT_OFFLINE": "true",
        "COPILOT_SKIP_CLI_DOWNLOAD": "true",
        "COPILOT_TELEMETRY_DISABLED": "true",
        "COPILOT_OTEL_ENABLED": "false",
        "COPILOT_PLUGIN_DIR_ONLY": "true",
    }
    for key in (
        "GH_TOKEN",
        "GITHUB_TOKEN",
        "COPILOT_GITHUB_TOKEN",
        "AZURE_CLIENT_SECRET",
        "AZURE_CLIENT_CERTIFICATE_PATH",
        "AZURE_FEDERATED_TOKEN_FILE",
        "OPENAI_API_KEY",
    ):
        env.pop(key, None)
    with (CONTROL / "launch.log").open("wb") as log:
        child = subprocess.Popen(
            job["command"],
            cwd=job["workspace"],
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            preexec_fn=drop,
            start_new_session=True,
        )
        receipt["agent_pid"] = child.pid
        try:
            receipt["exit_code"] = child.wait(timeout=job["timeout_seconds"])
            receipt["timed_out"] = False
        except subprocess.TimeoutExpired:
            receipt["timed_out"] = True
            seal()
            receipt["exit_code"] = child.wait(timeout=10)
        receipt["process_seconds"] = time.monotonic() - started
        receipt["agent_end_utc"] = utc()
        receipt.update(seal())
    receipt["after"] = hashes()
    (CONTROL / "process.json").write_text(json.dumps(receipt))


def collect(job):
    if agent_processes():
        raise RuntimeError("Agent processes not sealed before export")
    workspace, session = Path(job["workspace"]), Path(job["session"])
    receipt = json.loads((CONTROL / "process.json").read_text())
    receipt["invalid_entries"] = []
    contents = {}
    output = workspace / "outputs"
    if output.is_symlink() or not output.is_dir():
        receipt["invalid_entries"].append({"name": "outputs", "reason": "not regular directory"})
    else:
        for path in output.iterdir():
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_size > 1_048_576:
                receipt["invalid_entries"].append(
                    {"name": path.name, "reason": "not regular/bounded JSON", "bytes": info.st_size}
                )
            elif path.name not in (
                "ledger.json",
                "exceptions.json",
                "decisions.json",
                "summary.json",
            ):
                receipt["invalid_entries"].append(
                    {"name": path.name, "reason": "unexpected output"}
                )
            else:
                contents[path.name] = base64.b64encode(path.read_bytes()).decode()
    archive_path = CONTROL / "workspace.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        archive.add(workspace, arcname="workspace")
    if archive_path.stat().st_size > 20_000_000:
        raise RuntimeError("Workspace archive exceeds bounded export; retain guest evidence")
    transcript = {}
    if session.is_dir() and not session.is_symlink():
        for path in session.rglob("*"):
            if path.is_file() and not path.is_symlink() and path.stat().st_size <= 4_000_000:
                transcript[path.relative_to(session).as_posix()] = path.read_text(errors="replace")
    return {
        "receipt": receipt,
        "outputs": contents,
        "session": transcript,
        "workspace_archive": base64.b64encode(archive_path.read_bytes()).decode(),
        "workspace_archive_sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest(),
        "launch_log": (CONTROL / "launch.log").read_text(errors="replace"),
        "governed_mailbox_requests": len(list((ROOT / "mailbox/requests").glob("*.json"))),
    }


if __name__ == "__main__":
    job = json.loads(Path(sys.argv[2]).read_text())
    if sys.argv[1] == "supervise":
        supervise(job)
    else:
        raise ValueError("Only a trusted supervisor job is supported")
