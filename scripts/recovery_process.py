"""Stdlib-only recovery client lifecycle; copied into vibenix by patch_checkout.

run_command(args, *, kind, input=None, cwd=None) returns CompletedProcess[str].
kind is eval (60s), build (900s), or log (30s); all clamp to the session
remaining time. begin_session(seconds, terminal_callback) sets that deadline.
finish_session(reason=None) cancels the timer, cleans only tracked client groups,
and calls terminal_callback(reason) exactly once. cleanup_owned_commands() is
also safe for the outer runner to call; it never targets a Nix daemon/database.
terminate_owned_groups_from_artifacts(directory) is the Linux runner's last-resort
identity-validated group sweep; it returns signaled_pgids and skipped_artifacts.
Artifacts live in VIBENIX_RECOVERY_DIAGNOSTICS (default ./recovery-diagnostics).
VIBENIX_RECOVERY_EXCEPTION selects the structured exception JSON path.
VIBENIX_RECOVERY_DEADLINE_EPOCH optionally supplies the runner's session deadline.
The runner must additionally TERM/KILL its own task group after child completion.
"""
from __future__ import annotations

import atexit
import json
import os
import re
from pathlib import Path
import signal
import subprocess
import tempfile
import threading
import time
import traceback

LIMITS = {"eval": 60.0, "build": 900.0, "log": 30.0}
POSIX = os.name == "posix"
_lock = threading.RLock()
_owned = {}  # pid -> Popen: all clients are launched in their own session/group
_deadline = None
_timer = None
_terminal_callback = None
_finished = False


class SessionTimeout(TimeoutError):
    """No model-session time remains for another command."""


def artifact_root():
    root = Path(os.environ.get("VIBENIX_RECOVERY_DIAGNOSTICS", "recovery-diagnostics"))
    root.mkdir(parents=True, exist_ok=True)
    return root


def record_exception(exc, *, phase):
    """Return a unique structured harness-exception JSON artifact path."""
    configured = os.environ.get("VIBENIX_RECOVERY_EXCEPTION")
    path = Path(configured) if configured else artifact_root() / "harness-exception.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    classification = (
        "session_timeout" if isinstance(exc, SessionTimeout) else
        "iteration_limit" if isinstance(exc, RuntimeError) and re.fullmatch(
            r"Reached MAX_ITERATIONS build iteration limit of \d+\.", str(exc)) else
        "harness_exception"
    )
    # Serialize before opening any destination: abrupt exits must never truncate
    # the published artifact, and concurrent writers publish whole documents.
    payload = json.dumps({"type": "harness-exception", "phase": phase,
                         "classification": classification,
                         "exception_type": type(exc).__name__, "message": str(exc),
                         "traceback": "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))}, indent=2)
    fd, temporary = tempfile.mkstemp(prefix='.exception-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)
    return path


def read_exception_artifact(path):
    """Malformed accounting artifacts are explicit harness errors, not success."""
    path = Path(path)
    if not path.exists(): return None
    raw = path.read_bytes()
    try:
        result = json.loads(raw)
        if not isinstance(result, dict): raise ValueError('Expected JSON object')
        return result
    except (ValueError, UnicodeDecodeError) as exc:
        return {'classification': 'harness_exception', 'exception_type': 'InvalidExceptionArtifact',
                'message': str(exc), 'artifact_path': str(path), 'artifact_bytes': len(raw)}



def command_timeout(kind):
    limit = LIMITS[kind]
    with _lock:
        if _finished:
            raise SessionTimeout("Recovery session already finished")
        if _deadline is not None:
            remaining = _deadline - time.monotonic()
            if remaining <= 0:
                raise SessionTimeout("Model session deadline exceeded")
            limit = min(limit, remaining)
    return limit


def _linux_identity(pid):
    """Linux process start identity; None when the client has already exited."""
    try:
        directory = Path("/proc") / str(pid)
        fields = (directory / "stat").read_text().rsplit(")", 1)[1].split()
        return {"pid": pid, "pgid": int(fields[2]), "session_id": int(fields[3]),
                "start_ticks": int(fields[19]), "uid": directory.stat().st_uid,
                "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip()}
    except FileNotFoundError:
        return None


def _write_record(directory, record):
    # Timer and command completion may both flush; each published JSON is whole.
    directory = Path(directory)
    fd, name = tempfile.mkstemp(prefix=".result-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(record, stream, indent=2)
        os.replace(name, directory / "result.json")
    finally:
        if os.path.exists(name):
            os.unlink(name)


def terminate_owned_groups_from_artifacts(directory):
    """Linux runner recovery: signal only live, exact recorded start identities.

    Returns a report of signaled and skipped groups. Never signals a reused PID
    or an unverifiable orphan group; the runner's /proc ownership sweep covers
    the latter. This intentionally is not a generic process-name killer.
    """
    signaled, skipped = [], []
    if not POSIX or not Path("/proc/sys/kernel/random/boot_id").exists():
        raise RuntimeError("Artifact group cleanup requires Linux /proc")
    for path in sorted(Path(directory).glob("*/result.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        identity = record.get("process_identity")
        if not identity or identity.get("pid") != identity.get("pgid") or identity.get("pid") != identity.get("session_id"):
            skipped.append(str(path))
            continue
        pid = identity["pid"]
        current = _linux_identity(pid)
        if current != identity or current["uid"] != os.getuid() or pid == os.getpid():
            skipped.append(str(path))
            continue
        _signal_client(type("OwnedClient", (), {"pid": pid})())
        signaled.append(pid)
    # Use a bounded grace period shared by all groups. Identity must still match
    # before KILL; a disappeared/reused leader is never targeted by this sweep.
    end = time.monotonic() + 1.0
    while signaled and time.monotonic() < end:
        if not any(_linux_identity(pid) is not None for pid in signaled):
            break
        time.sleep(0.02)
    for path in sorted(Path(directory).glob("*/result.json")):
        identity = json.loads(path.read_text(encoding="utf-8")).get("process_identity")
        if identity and identity["pid"] in signaled and _linux_identity(identity["pid"]) == identity:
            _signal_client(type("OwnedClient", (), {"pid": identity["pid"]})(), force=True)
    return {"signaled_pgids": signaled, "skipped_artifacts": skipped}


def _signal_client(proc, force=False):
    try:
        if POSIX:
            # The group is ours even after the group leader exits. Do not use
            # poll() to skip it: a wrapper may have left children behind.
            os.killpg(proc.pid, signal.SIGKILL if force else signal.SIGTERM)
        elif force:
            proc.kill()
        else:
            proc.terminate()
    except ProcessLookupError:
        pass


def _cleanup_clients(clients):
    # Signal every owned group before waiting for any single client.
    for proc in clients:
        _signal_client(proc)
    end = time.monotonic() + 1.0
    for proc in clients:
        try:
            proc.wait(timeout=max(0.0, end - time.monotonic()))
        except subprocess.TimeoutExpired:
            pass
    # Always KILL groups, even if their leaders exited after TERM.
    for proc in clients:
        _signal_client(proc, force=True)
        try:
            proc.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            pass
        with _lock:
            _owned.pop(proc.pid, None)


def cleanup_owned_commands(reason=None):
    """TERM then KILL only clients/groups launched by this module.

    Flush command metadata here too: the timer exits the process without waiting
    for a worker's finally block. Raw stdout/stderr already stream to disk.
    """
    with _lock:
        clients = list(_owned.values())
    _cleanup_clients(clients)
    for proc in clients:
        record = dict(proc._recovery_record)
        record.update(returncode=proc.returncode,
                      duration_seconds=time.monotonic() - proc._recovery_started,
                      timed_out=reason == "TIMEOUT", termination_reason=reason)
        _write_record(proc._recovery_directory, record)


def run_command(args, *, kind, input=None, cwd=None):
    """Capture original bytes on disk before any Vibenix log substitution.

    Each command directory has stdout, stderr, result.json (argv, original
    returncode, duration_seconds, timeout_seconds, timed_out, exception).
    A command timeout returns synthetic 124 to existing Nix error handling;
    result.json retains the actual killed client's returncode separately.
    """
    timeout = command_timeout(kind)
    directory = Path(tempfile.mkdtemp(prefix=kind + "-", dir=artifact_root()))
    started = time.monotonic()
    proc = None
    timed_out = False
    exception = None
    try:
        with (directory / "stdout").open("wb") as out, (directory / "stderr").open("wb") as err:
            with _lock:
                # Close the launch-vs-session-cleanup race under the same lock.
                timeout = min(timeout, command_timeout(kind))
                proc = subprocess.Popen(
                    args, stdin=subprocess.PIPE if input is not None else subprocess.DEVNULL,
                    stdout=out, stderr=err, cwd=cwd,
                    start_new_session=POSIX,
                )
                proc._recovery_directory = str(directory)
                proc._recovery_started = started
                identity = _linux_identity(proc.pid) if Path("/proc/sys/kernel/random/boot_id").exists() else None
                proc._recovery_record = {"argv": list(args), "kind": kind,
                    "timeout_seconds": timeout, "exception": None,
                    "pid": proc.pid, "pgid": proc.pid if POSIX else None,
                    "session_id": proc.pid if POSIX else None,
                    "process_identity": identity,
                    "returncode": None, "duration_seconds": None, "timed_out": False,
                    "stdout_path": str(directory / "stdout"),
                    "stderr_path": str(directory / "stderr")}
                _owned[proc.pid] = proc
                _write_record(directory, proc._recovery_record)
            try:
                proc.communicate(input=input.encode("utf-8") if input is not None else None, timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
            finally:
                # Normal completion may leave a child in the owned group too.
                _cleanup_clients([proc])
    except BaseException as exc:
        exception = {"type": type(exc).__name__, "message": str(exc)}
        if proc is not None:
            with _lock:
                still_owned = proc.pid in _owned
            if still_owned:
                _cleanup_clients([proc])
        raise
    finally:
        metadata = dict(proc._recovery_record) if proc and hasattr(proc, "_recovery_record") else {}
        metadata.update({"argv": list(args), "kind": kind,
                    "returncode": proc.returncode if proc else None,
                    "duration_seconds": time.monotonic() - started,
                    "timeout_seconds": timeout, "timed_out": timed_out,
                    "exception": exception,
                    "stdout_path": str(directory / "stdout"),
                    "stderr_path": str(directory / "stderr")})
        _write_record(directory, metadata)
    result = subprocess.CompletedProcess(args, 124 if timed_out else proc.returncode,
        (directory / "stdout").read_bytes().decode("utf-8", errors="replace"),
        (directory / "stderr").read_bytes().decode("utf-8", errors="replace"))
    result.recovery_artifact_dir = str(directory)
    return result


def finish_session(reason=None):
    """Idempotent terminal usage callback and own-client cleanup."""
    global _finished
    with _lock:
        if _finished:
            return
        _finished = True
        if _timer is not None:
            _timer.cancel()
        callback = _terminal_callback
    try:
        cleanup_owned_commands(reason)
    finally:
        if callback is not None:
            callback(reason)


def _session_timeout():
    try:
        finish_session("TIMEOUT")
    finally:
        os._exit(124)


def begin_session(seconds, terminal_callback):
    """Arm once, from ccl_log_safe; seconds<=0 disables the session timer."""
    global _deadline, _timer, _terminal_callback, _finished
    with _lock:
        if _terminal_callback is not None:
            raise RuntimeError("Recovery session already initialized")
        _finished = False
        _terminal_callback = terminal_callback
        epoch = os.environ.get("VIBENIX_RECOVERY_DEADLINE_EPOCH")
        if epoch is not None:
            remaining = float(epoch) - time.time()
            seconds = min(seconds, remaining) if seconds > 0 else remaining
            seconds = max(0.000001, seconds)
        _deadline = time.monotonic() + seconds if seconds > 0 else None
        if seconds > 0:
            _timer = threading.Timer(float(seconds), _session_timeout)
            _timer.daemon = True
            _timer.start()


atexit.register(cleanup_owned_commands)
