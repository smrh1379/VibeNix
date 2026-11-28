#!/usr/bin/env python3
"""Guarded recovery patch for NEW, separate pinned Vibenix checkouts only.

Parent API (stdlib, no model/Nix invocation)::
    manifest = patch_checkout(checkout)
    preview = patch_checkout(checkout, apply=False)

Import this file by importlib.util.spec_from_file_location under python -I.
Returns a complete JSON-serializable manifest, including environment patch and
copied helper hashes, before/after hashes and every changed-source anchor.
Accepts clean pinned source, exact existing environment patch, or this exact
complete patch; all other drift fails before writes. Does not alter prompts,
templates, iteration policy, or Nix's configured 420-second build timeout.

Copied helper API is documented in recovery_process.py. Its only subprocess
scope is owned clients (not the Nix daemon/database); the parent runner must
also TERM/KILL its own task group after child completion.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PIN = "9f5bac88d5e80166cbcfb9b0f24555110e845624"
ENV_PATCH = ROOT / "patches/luna-environment.patch"
ENV_SHA256 = "df7aa580b4f3b14a65c2d2f71cbd75b86925c769778ecbdc0fbc5e55d7a0d885"
PREFIX = "src/vibenix/"


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _git(checkout, *args):
    return subprocess.check_output(["git", "-C", str(checkout), *args])


def _replace(text, old, new, anchors, label):
    if text.count(old) != 1:
        raise RuntimeError(f"Expected exactly one source anchor: {label}")
    anchors.append({"name": label, "before": old, "after": new})
    return text.replace(old, new, 1)


def _function(text, name, replacement, anchors):
    node = next(n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == name)
    lines = text.splitlines(keepends=True)
    old = "".join(lines[node.lineno - 1:node.end_lineno])
    return _replace(text, old, replacement.rstrip() + "\n", anchors, name)


def _environment(baselines, patch):
    """Replay the frozen unified diff in memory, requiring exact hunk text."""
    result = dict(baselines)
    path = None
    lines = patch.splitlines(keepends=True)
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("+++ b/"):
            path = line[len("+++ b/"):].strip()
        elif line.startswith("@@"):
            old, new = [], []
            index += 1
            while index < len(lines) and lines[index][:1] in (" ", "+", "-") and not lines[index].startswith("--- a/"):
                item = lines[index]
                if item[0] in " -":
                    old.append(item[1:])
                if item[0] in " +":
                    new.append(item[1:])
                index += 1
            result[path] = _replace(result[path], "".join(old), "".join(new), [], "environment " + path)
            continue
        index += 1
    return result


def _harness(path, text):
    anchors = []
    if path == PREFIX + "agent.py":
        for old, new in (
            ("encoder.encode(str(result))", "encoder.encode(str(result), disallowed_special=())"),
            ("encoder.encode(tool_call_str)", "encoder.encode(tool_call_str, disallowed_special=())"),
        ):
            text = _replace(text, old, new, anchors, old)
    elif path == PREFIX + "nix.py":
        text = _replace(text, "import subprocess\n", "from vibenix.recovery_process import run_command\n", anchors, "owned command import")
        # Full-file baseline guards below ensure this list covers every call.
        calls = [n for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)
                 and n.func.value.id == "subprocess" and n.func.attr == "run"]
        if len(calls) != 7:
            raise RuntimeError("Expected seven audited Nix subprocess calls")
        lines = text.splitlines(keepends=True)
        for node in sorted(calls, key=lambda n: n.lineno, reverse=True):
            old = "".join(lines[node.lineno - 1:node.end_lineno])
            kind = "build" if '"--timeout"' in old else "log" if ('"log"' in old or "full_log_cmd.split()" in old) else "eval"
            new = old.replace("subprocess.run(", "run_command(", 1)
            new = re.sub(r"\n\s*text=True,?", "", new)
            new = new.replace("capture_output=True", f'kind="{kind}"')
            text = _replace(text, old, new, anchors, f"bounded {kind} line {node.lineno}")
        text = _replace(text,
            "error=NixError(type=NixErrorKind.BUILD_ERROR, error_message=log_result.stdout)",
            '''error=NixError(type=NixErrorKind.BUILD_ERROR, error_message=(
            "=== original nix build stderr ===\\n" + build_result.stderr
            + "\\n=== original nix build stdout ===\\n" + build_result.stdout
            + "\\n=== supplemental nix log stdout ===\\n" + log_result.stdout
            + "\\n=== supplemental nix log stderr ===\\n" + log_result.stderr
        ))''', anchors, "preserve original build streams alongside supplemental log")
        text = _replace(text,
            "            result.error.error_message = log_result.stdout",
            '''            result.error.error_message += (
                "\\n=== supplemental full nix log stdout ===\\n" + log_result.stdout
                + "\\n=== supplemental full nix log stderr ===\\n" + log_result.stderr
            )''', anchors, "append full log without replacing original build evidence")
    elif path == PREFIX + "main.py":
        text = _replace(text, "import csv\n", "import csv\nfrom vibenix.recovery_process import record_exception, finish_session, SessionTimeout\n", anchors, "lifecycle imports")
        text = _replace(text, "    def run_coordinator():\n", "    coordinator_errors = []\n\n    def run_coordinator():\n", anchors, "coordinator error channel")
        text = _replace(text,
            '''        except Exception as e:
            logger.error(f"Error in packaging flow: {e}")
            import traceback
            traceback.print_exc()
''',
            '''        except BaseException as e:
            coordinator_errors.append(e)
            try:
                record_exception(e, phase="raw-coordinator")
                logger.error(f"Error in packaging flow: {e}")
            finally:
                finish_session("TIMEOUT" if isinstance(e, SessionTimeout) else "EXCEPTION")
''', anchors, "coordinator failure artifact and cleanup")
        text = _replace(text, "    coordinator_thread.join()\n",
            '''    coordinator_thread.join()
    if coordinator_errors:
        error = coordinator_errors[0]
        if isinstance(error, SessionTimeout):
            raise error
        failure = RuntimeError("Recovery raw coordinator failed")
        failure.recovery_recorded = True
        raise failure from error
''', anchors, "coordinator nonzero propagation")
        text = _replace(text,
            '''    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        import traceback
        traceback.print_exc()
        sys.exit(1)
''',
            '''    except SessionTimeout as e:
        try:
            record_exception(e, phase="main-timeout")
        finally:
            finish_session("TIMEOUT")
        sys.exit(124)
    except Exception as e:
        try:
            # Preserve the original coordinator exception artifact if present.
            if not getattr(e, "recovery_recorded", False):
                record_exception(e, phase="main")
            logger.error(f"Fatal error: {e}", exc_info=True)
        finally:
            finish_session("EXCEPTION")
        sys.exit(1)
    finally:
        finish_session()
''', anchors, "main exception outcome and normal cleanup")
    elif path == PREFIX + "ccl_log_safe.py":
        text = _replace(text, "from .ccl_log import get_logger, close_logger\n", "from .ccl_log import get_logger, close_logger\nfrom .recovery_process import begin_session, finish_session, record_exception\n", anchors, "session imports")
        text = _replace(text, "def ensure_log_cleanup(signal_name: Optional[str] = None):", "def _log_terminal_usage(signal_name: Optional[str] = None):", anchors, "terminal usage callback")
        text = _function(text, "handle_uncaught_exception", '''def handle_uncaught_exception(exc_type, exc_value, exc_traceback):
    try:
        record_exception(exc_value, phase="uncaught")
        get_logger().log_exception(''.join(traceback.format_exception(exc_type, exc_value, exc_traceback)))
    finally:
        try:
            ensure_log_cleanup("EXCEPTION")
        finally:
            import os
            os._exit(1)
''', anchors)
        text = _function(text, "setup_safe_logging", '''def setup_safe_logging():
    """One session deadline, one terminal usage record, owned-client cleanup."""
    import os
    atexit.register(ensure_log_cleanup)
    sys.excepthook = handle_uncaught_exception

    def signal_handler(signum, frame):
        ensure_log_cleanup(signal.Signals(signum).name)
        signal.signal(signum, signal.SIG_DFL)
        signal.raise_signal(signum)

    for sig in [signal.SIGTERM, signal.SIGINT]:
        signal.signal(sig, signal_handler)
    begin_session(int(os.environ.get('VIBENIX_TIMEOUT_SECONDS', '3600')), _log_terminal_usage)
''', anchors)
        text += '''\n\ndef ensure_log_cleanup(signal_name: Optional[str] = None):
    """Cancel the deadline and log final usage once, after owned-client cleanup."""
    finish_session(signal_name)
'''
        anchors.append({"name": "cleanup wrapper", "before": "", "after": "ensure_log_cleanup -> finish_session"})
    return text, anchors


def patch_checkout(checkout, *, apply=True):
    """Apply all guarded changes or dry-run, returning the complete manifest.

    Never call against work/vibenix. No target writes occur until every file,
    source anchor, helper, HEAD and environment-patch digest has been validated.
    Idempotence requires every target to match its exact expected patched bytes.
    """
    checkout = Path(checkout).resolve()
    reference = (ROOT / "work/vibenix").resolve()
    if checkout == reference or reference in checkout.parents:
        raise RuntimeError("work/vibenix is read-only reference; use a separate checkout")
    if _git(checkout, "rev-parse", "HEAD").decode().strip() != PIN:
        raise RuntimeError("Wrong Vibenix HEAD; expected pinned " + PIN)
    patch_bytes = ENV_PATCH.read_bytes()
    if _digest(patch_bytes) != ENV_SHA256:
        raise RuntimeError("Frozen environment patch digest drift")
    patch = patch_bytes.decode("utf-8")
    environment_paths = re.findall(r"^\+\+\+ b/(.+)$", patch, re.M)
    paths = sorted(set(environment_paths + [PREFIX + n for n in ("agent.py", "nix.py", "main.py", "ccl_log_safe.py")]))
    baseline_bytes = {p: _git(checkout, "show", PIN + ":" + p) for p in paths}
    baselines = {p: b.decode("utf-8") for p, b in baseline_bytes.items()}
    environment = _environment(baselines, patch)
    manifest = {"version": 1, "pinned_commit": PIN, "environment_patch_sha256": ENV_SHA256,
                "helper_api": ["run_command(args, *, kind, input=None, cwd=None)",
                               "begin_session(seconds, terminal_callback)",
                               "finish_session(reason=None)", "cleanup_owned_commands()",
                               "terminate_owned_groups_from_artifacts(directory)"],
                "files": []}
    writes = []
    states = []
    for path in paths:
        target = checkout / path
        if target.is_symlink() or any(p.is_symlink() for p in target.parents if p != checkout.parent):
            raise RuntimeError("Refusing symlink target " + str(target))
        before = target.read_bytes()
        desired, anchors = _harness(path, environment[path])
        after = desired.encode("utf-8")
        allowed = (baseline_bytes[path], environment[path].encode("utf-8"), after)
        if before not in allowed:
            raise RuntimeError("Source drift at " + path)
        if before != after:
            states.append("unpatched")
        elif after != environment[path].encode("utf-8"):
            states.append("patched")
        if path in environment_paths:
            anchors.insert(0, {"name": "frozen environment patch", "before_sha256": _digest(baseline_bytes[path]),
                               "after_sha256": _digest(environment[path].encode("utf-8"))})
        ast.parse(desired) if path.endswith(".py") else None
        manifest["files"].append({"path": path, "before_sha256": _digest(before),
                                  "after_sha256": _digest(after), "pinned_sha256": _digest(baseline_bytes[path]),
                                  "changed": before != after, "anchors": anchors})
        writes.append((target, after))
    helper = (Path(__file__).with_name("recovery_process.py")).read_bytes()
    ast.parse(helper)
    helper_path = PREFIX + "recovery_process.py"
    helper_target = checkout / helper_path
    if helper_target.is_symlink():
        raise RuntimeError("Refusing symlink helper")
    helper_before = helper_target.read_bytes() if helper_target.exists() else None
    if helper_before is not None and helper_before != helper:
        raise RuntimeError("Recovery helper drift")
    if len(set(states)) > 1 or (("patched" in states) != (helper_before is not None)):
        raise RuntimeError("Partially patched checkout; manual review required")
    manifest["files"].append({"path": helper_path, "before_sha256": _digest(helper_before) if helper_before else None,
                              "after_sha256": _digest(helper), "changed": helper_before != helper,
                              "anchors": [{"name": "copy stdlib lifecycle helper"}]})
    writes.append((helper_target, helper))
    if apply:
        for target, after in writes:
            if not target.exists() or target.read_bytes() != after:
                target.write_bytes(after)
    manifest["applied"] = bool(apply)
    manifest["changed"] = any(f["changed"] for f in manifest["files"])
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    print(json.dumps(patch_checkout(args.checkout, apply=args.execute), indent=2))


if __name__ == "__main__":
    main()
