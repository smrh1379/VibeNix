"""Offline focused suite: python -I tests/test_recovery_harness.py.

No model, Nix, network or external Python dependencies. Git reads only supply
frozen fixture bytes; patch and process behavior use mocked/fake subprocesses.
"""
from __future__ import annotations

import ast
from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


harness = load("patch_recovery_harness", ROOT / "scripts/patch_recovery_harness.py")
BASE_PATHS = ["flake.nix"] + ["src/vibenix/" + f for f in (
    "model_config.py", "packaging_flow/run.py", "agent.py", "nix.py", "main.py", "ccl_log_safe.py")]
BASE = {p: subprocess.check_output(["git", "-C", str(ROOT / "work/vibenix"),
                                  "show", harness.PIN + ":" + p]) for p in BASE_PATHS}


def fake_git(checkout, *args):
    if args == ("rev-parse", "HEAD"):
        return harness.PIN.encode() + b"\n"
    if args[0] == "show":
        return BASE[args[1].split(":", 1)[1]]
    raise AssertionError(args)


def make_checkout(root):
    for p, data in BASE.items():
        target = root / p
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def changed_source(name):
    path = "src/vibenix/" + name + ".py"
    return harness._harness(path, BASE[path].decode())[0]


def function_namespace(source, names, namespace):
    nodes = [n for n in ast.parse(source).body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<patched functions>", "exec"), namespace)
    return namespace


@contextmanager
def modules(mapping):
    with patch.dict(sys.modules, mapping):
        yield


class PatchTests(unittest.TestCase):
    def test_separate_checkout_manifest_and_idempotence(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(harness, "_git", side_effect=fake_git):
            root = Path(tmp)
            make_checkout(root)
            preview = harness.patch_checkout(root, apply=False)
            self.assertTrue(preview["changed"])
            self.assertEqual(len(preview["files"]), 8)
            self.assertTrue(all(f["anchors"] for f in preview["files"]))
            self.assertEqual((root / "src/vibenix/nix.py").read_bytes(), BASE["src/vibenix/nix.py"])
            manifest = harness.patch_checkout(root)
            self.assertTrue(manifest["applied"])
            self.assertEqual(preview["files"], manifest["files"])
            again = harness.patch_checkout(root)
            self.assertFalse(again["changed"])
            for file in again["files"]:
                self.assertEqual(file["before_sha256"], file["after_sha256"])
            nix = (root / "src/vibenix/nix.py").read_text(encoding="utf-8")
            self.assertIn('"--timeout", config.build_timeout', nix)
            self.assertNotIn("subprocess.run", nix)
            self.assertIn('kind="build"', nix)
            self.assertEqual(nix.count('kind="log"'), 2)

    def test_existing_environment_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(harness, "_git", side_effect=fake_git):
            root = Path(tmp)
            make_checkout(root)
            env = harness._environment({p: b.decode() for p, b in BASE.items()}, harness.ENV_PATCH.read_text())
            for p, text in env.items():
                (root / p).write_bytes(text.encode())
            self.assertTrue(harness.patch_checkout(root)["changed"])

    def test_drift_partial_helper_and_wrong_pin_fail_before_writes(self):
        for mode in ("drift", "partial", "helper", "pin"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                make_checkout(root)
                if mode == "drift":
                    (root / "src/vibenix/main.py").write_text("# drift\n")
                if mode == "partial":
                    (root / "src/vibenix/agent.py").write_bytes(changed_source("agent").encode())
                if mode == "helper":
                    (root / "src/vibenix/recovery_process.py").write_text("# drift\n")
                before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
                git = (lambda *a: b"wrong") if mode == "pin" else fake_git
                with patch.object(harness, "_git", side_effect=git), self.assertRaises(RuntimeError):
                    harness.patch_checkout(root)
                self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})

    def test_readonly_reference_refused(self):
        with self.assertRaisesRegex(RuntimeError, "read-only"):
            harness.patch_checkout(ROOT / "work/vibenix")

    def test_all_changed_source_anchors_guarded(self):
        for name in ("agent", "nix", "main", "ccl_log_safe"):
            with self.subTest(name=name), self.assertRaises((RuntimeError, StopIteration)):
                harness._harness("src/vibenix/" + name + ".py", "# changed upstream\n")


class TokenTests(unittest.TestCase):
    def test_tokens_in_tool_arguments_and_results_preserve_text(self):
        calls = []
        def encode(text, *, disallowed_special):
            self.assertEqual(disallowed_special, ())
            calls.append(text)
            return list(text)
        manager = Mock()
        templated = types.ModuleType("vibenix.ui.conversation_templated")
        templated.get_model_prompt_manager = lambda: manager
        tokenizer = types.ModuleType("tiktoken")
        tokenizer.encoding_for_model = lambda _: types.SimpleNamespace(encode=encode)
        from functools import wraps
        ns = function_namespace(changed_source("agent"), {"tool_wrapper"}, {"wraps": wraps})
        result = "<|endoftext|> result <|fim_suffix|>"
        def tool(value, *, extra):
            return result
        with modules({"tiktoken": tokenizer, "vibenix.ui.conversation_templated": templated}):
            output = ns["tool_wrapper"](tool)("<|endoftext|>", extra="<|fim_prefix|>")
        self.assertIs(output, result)
        self.assertEqual(calls, [result, "tool(<|endoftext|>, extra=<|fim_prefix|>)"])
        manager.add_session_tool_usage.assert_called_once_with("tool", prompt=len(calls[0]), completion=len(calls[1]))


class FakeProcess:
    sequence = 1000
    stdout = b"out\n"
    stderr = b"original build stderr <|endoftext|>\n"
    timeout = False
    fail = False

    def __init__(self, args, **kwargs):
        type(self).sequence += 1
        self.pid = self.sequence
        self.returncode = None
        self.kwargs = kwargs
        self.waits = []
        kwargs["stdout"].write(self.stdout)
        kwargs["stdout"].flush()
        kwargs["stderr"].write(self.stderr)
        kwargs["stderr"].flush()

    def communicate(self, *, input, timeout):
        self.received_input = input
        self.received_timeout = timeout
        if self.fail:
            raise ValueError("fake client exception")
        if self.timeout:
            raise subprocess.TimeoutExpired("nix", timeout)
        self.returncode = 7

    def wait(self, *, timeout):
        self.waits.append(timeout)
        if self.returncode is None:
            self.returncode = -15
        return self.returncode

    def terminate(self):
        self.returncode = -15

    def kill(self):
        if self.returncode is None:
            self.returncode = -9


class ProcessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = patch.dict(os.environ, {"VIBENIX_RECOVERY_DIAGNOSTICS": self.tmp.name}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.helper = load("recovery_process_test", ROOT / "scripts/recovery_process.py")
        self.timer = patch.object(self.helper.threading, "Timer")
        self.timer.start()
        self.addCleanup(self.timer.stop)
        sigkill = patch.object(self.helper.signal, "SIGKILL", 9, create=True)
        sigkill.start()
        self.addCleanup(sigkill.stop)
        self.signals = patch.object(self.helper.os, "killpg", create=True)
        self.killpg = self.signals.start()
        self.addCleanup(self.signals.stop)
        self.osname = patch.object(self.helper, "POSIX", True)
        self.osname.start()
        self.addCleanup(self.osname.stop)

    def run_fake(self, kind="build", **kwargs):
        with patch.object(self.helper.subprocess, "Popen", side_effect=FakeProcess):
            return self.helper.run_command(["nix", kind], kind=kind, **kwargs)

    def test_original_stdout_stderr_returncode_duration_and_input(self):
        result = self.run_fake(input="<|endoftext|>")
        self.assertEqual(result.returncode, 7)
        directory = Path(result.recovery_artifact_dir)
        metadata = json.loads((directory / "result.json").read_text())
        self.assertEqual((directory / "stderr").read_bytes(), FakeProcess.stderr)
        self.assertEqual((directory / "stdout").read_bytes(), FakeProcess.stdout)
        self.assertEqual(metadata["returncode"], 7)
        self.assertGreaterEqual(metadata["duration_seconds"], 0)
        self.assertEqual(metadata["timeout_seconds"], 900)
        self.assertFalse(self.helper._owned)
        self.assertEqual(len(self.killpg.call_args_list), 2)

    def test_command_timeout_keeps_original_output_and_cleans(self):
        with patch.object(FakeProcess, "timeout", True):
            result = self.run_fake()
        self.assertEqual(result.returncode, 124)
        meta = json.loads((Path(result.recovery_artifact_dir) / "result.json").read_text())
        self.assertTrue(meta["timed_out"])
        self.assertEqual(meta["returncode"], -15)
        self.assertEqual(result.stderr.encode(), FakeProcess.stderr)
        self.assertFalse(self.helper._owned)

    def test_command_exception_cleans_and_records(self):
        with patch.object(FakeProcess, "fail", True), self.assertRaises(ValueError):
            self.run_fake()
        meta = json.loads(next(Path(self.tmp.name).rglob("result.json")).read_text())
        self.assertEqual(meta["exception"]["type"], "ValueError")
        self.assertFalse(self.helper._owned)
        self.assertEqual(len(self.killpg.call_args_list), 2)

    def test_limits_and_remaining_session_clamp(self):
        self.assertEqual([self.helper.command_timeout(k) for k in ("eval", "build", "log")], [60, 900, 30])
        with patch.object(self.helper.time, "monotonic", return_value=100):
            self.helper.begin_session(20, Mock())
            self.assertEqual(self.helper.command_timeout("build"), 20)
            self.assertEqual(self.helper.command_timeout("log"), 20)
        with patch.object(self.helper.time, "monotonic", return_value=121), self.assertRaises(self.helper.SessionTimeout):
            self.helper.command_timeout("eval")

    def test_runner_epoch_clamps_session(self):
        with patch.dict(os.environ, {"VIBENIX_RECOVERY_DEADLINE_EPOCH": "1015"}), patch.object(self.helper.time, "time", return_value=1000), patch.object(self.helper.time, "monotonic", return_value=100):
            callback = Mock()
            self.helper.begin_session(3600, callback)
            self.assertEqual(self.helper.command_timeout("build"), 15)
            self.helper.finish_session()
            self.helper.finish_session("EXCEPTION")
            callback.assert_called_once_with(None)

    def test_timer_exit124_terminal_usage_once_and_cleanup(self):
        callback = Mock()
        self.helper.begin_session(20, callback)
        with patch.object(self.helper, "cleanup_owned_commands") as cleanup, patch.object(self.helper.os, "_exit") as exit_process:
            self.helper._session_timeout()
            self.helper.finish_session()
            cleanup.assert_called_once_with("TIMEOUT")
            callback.assert_called_once_with("TIMEOUT")
            exit_process.assert_called_once_with(124)
        with self.assertRaises(self.helper.SessionTimeout):
            self.helper.command_timeout("eval")

    def test_cleanup_tracks_fake_grandchildren_after_leader_exit(self):
        descendants = {1001: {2001, 2002}, 9999: {9998}}
        def signal_group(pid, signum):
            if signum == 9:
                descendants.pop(pid, None)
        FakeProcess.sequence = 1000
        with patch.object(self.helper.os, "killpg", side_effect=signal_group):
            self.run_fake()
        self.assertNotIn(1001, descendants)
        self.assertEqual(descendants, {9999: {9998}})

    def test_artifact_sweep_validates_start_identity(self):
        identity = {"pid": 1001, "pgid": 1001, "session_id": 1001,
                    "uid": 42, "start_ticks": 100, "boot_id": "boot"}
        folder = Path(self.tmp.name) / "build-owned"
        folder.mkdir()
        (folder / "result.json").write_text(json.dumps({"process_identity": identity}))
        other = Path(self.tmp.name) / "build-reused"
        other.mkdir()
        reused = dict(identity, pid=1002, pgid=1002, session_id=1002)
        (other / "result.json").write_text(json.dumps({"process_identity": reused}))
        def current(pid):
            return identity if pid == 1001 else dict(reused, start_ticks=999)
        with patch.object(self.helper, "_linux_identity", side_effect=current), patch.object(self.helper.os, "getuid", return_value=42, create=True), patch.object(self.helper.time, "monotonic", side_effect=[0, 2]), patch.object(Path, "exists", return_value=True), patch.object(self.helper, "_signal_client") as signal_client:
            report = self.helper.terminate_owned_groups_from_artifacts(self.tmp.name)
        self.assertEqual(report["signaled_pgids"], [1001])
        self.assertEqual(len(report["skipped_artifacts"]), 1)
        self.assertEqual([call.args[0].pid for call in signal_client.call_args_list], [1001, 1001])

    def test_timer_flushes_active_command_before_exit(self):
        folder = Path(self.tmp.name) / "build-active"
        folder.mkdir()
        proc = types.SimpleNamespace(pid=12345, returncode=-15, wait=lambda **kw: 0,
            _recovery_directory=str(folder), _recovery_started=0,
            _recovery_record={"argv": ["fake"], "kind": "build"})
        self.helper._owned[proc.pid] = proc
        callback = Mock()
        self.helper.begin_session(30, callback)
        with patch.object(self.helper.os, "_exit"):
            self.helper._session_timeout()
        result = json.loads((folder / "result.json").read_text())
        self.assertEqual(result["termination_reason"], "TIMEOUT")
        self.assertTrue(result["timed_out"])
        self.assertFalse(self.helper._owned)
        callback.assert_called_once_with("TIMEOUT")

    def test_structured_exception_path_contract(self):
        dest = Path(self.tmp.name) / "custom" / "exception.json"
        with patch.dict(os.environ, {"VIBENIX_RECOVERY_EXCEPTION": str(dest)}):
            path = self.helper.record_exception(ValueError("raw failure"), phase="raw-coordinator")
        record = json.loads(path.read_text())
        self.assertEqual(path, dest)
        self.assertEqual(record["type"], "harness-exception")
        self.assertEqual(record["exception_type"], "ValueError")
        self.assertEqual(record["classification"], "harness_exception")
        for error, expected in (
            (RuntimeError("Reached MAX_ITERATIONS build iteration limit of 12."), "iteration_limit"),
            (RuntimeError("unexpected MAX_ITERATIONS failure"), "harness_exception"),
            (self.helper.SessionTimeout("deadline"), "session_timeout"),
        ):
            with patch.dict(os.environ, {"VIBENIX_RECOVERY_EXCEPTION": str(dest)}):
                self.helper.record_exception(error, phase="raw-coordinator")
            self.assertEqual(json.loads(dest.read_text())["classification"], expected)


class NixTests(unittest.TestCase):
    def test_stderr_survives_both_replacements(self):
        helper = load("recovery_process_nix", ROOT / "scripts/recovery_process.py")
        class Result:
            def __init__(self, **kw): self.__dict__.update(kw)
        config = types.SimpleNamespace(flake_dir=Path("flake"), build_timeout="420", solution_stack=[])
        kinds = types.SimpleNamespace(**{k: k for k in ("INVALID_HASH", "HASH_MISMATCH", "EVAL_ERROR", "DEPENDENCY_BUILD_ERROR", "BUILD_ERROR")})
        original_stderr = "original build failure"
        class SequenceProcess(FakeProcess):
            count = 0
            def __init__(self, args, **kwargs):
                self.args = args
                type(self).count += 1
                if self.count == 1:
                    self.stdout, self.stderr = b"/nix/store/test.drv\n", b""
                elif self.count == 2:
                    self.stdout, self.stderr = b"build stdout", original_stderr.encode()
                elif self.count == 3:
                    self.stdout, self.stderr = b"For full logs, run 'nix log /nix/store/dep.drv'", b"first log stderr"
                else:
                    self.stdout, self.stderr = b"replacement full log", b"second log stderr"
                super().__init__(args, **kwargs)
            def communicate(self, *, input, timeout):
                self.returncode = 1 if self.count == 2 else 0
        ns = function_namespace(changed_source("nix"), {"invoke_build", "execute_build_and_add_to_stack"}, {
            "config": config, "run_command": helper.run_command, "NixBuildResult": Result,
            "NixError": Result, "NixErrorKind": kinds, "logger": Mock(), "Solution": Result,
            "update_flake": lambda *a, **k: "commit", "get_build_output_path": lambda: None,
        })
        invoke_errors = []
        original_invoke = ns["invoke_build"]
        def capture_invoke(src_only):
            result = original_invoke(src_only)
            invoke_errors.append(result.error.error_message)
            return result
        ns["invoke_build"] = capture_invoke
        source = changed_source("nix")
        self.assertNotIn("error_message=log_result.stdout", source)
        self.assertNotIn("result.error.error_message = log_result.stdout", source)
        self.assertIn("result.error.error_message += (", source)
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"VIBENIX_RECOVERY_DIAGNOSTICS": tmp}, clear=True), patch.object(helper.subprocess, "Popen", side_effect=SequenceProcess), patch.object(helper, "_signal_client"):
            solution = ns["execute_build_and_add_to_stack"]("unchanged code")
            self.assertEqual(len(invoke_errors), 1)
            invoke_error = invoke_errors[0]
            self.assertIn("=== original nix build stderr ===\n" + original_stderr, invoke_error)
            self.assertIn("=== original nix build stdout ===\nbuild stdout", invoke_error)
            self.assertIn("=== supplemental nix log stdout ===\nFor full logs, run", invoke_error)
            self.assertIn("=== supplemental nix log stderr ===\nfirst log stderr", invoke_error)
            final_error = solution.result.error.error_message
            self.assertTrue(final_error.startswith(invoke_error))
            self.assertIn("=== supplemental full nix log stdout ===\nreplacement full log", final_error)
            self.assertIn("=== supplemental full nix log stderr ===\nsecond log stderr", final_error)
            self.assertEqual(final_error.count(original_stderr), 1)
            records = [json.loads(p.read_text()) for p in Path(tmp).rglob("result.json")]
            self.assertEqual(len(records), 4)
            build = next(r for r in records if r["kind"] == "build")
            self.assertEqual(Path(build["stderr_path"]).read_text(), original_stderr)
            self.assertEqual(build["returncode"], 1)
            self.assertEqual(build["argv"][2:4], ["--timeout", "420"])
            self.assertEqual(sum(r["kind"] == "log" for r in records), 2)


class MainTests(unittest.TestCase):
    def make_namespace(self, error=None):
        def module(name, **attrs):
            m = types.ModuleType(name)
            m.__dict__.update(attrs)
            return m
        def packaging(**kwargs):
            if error is not None:
                raise error
        mods = {
            "vibenix.ui.logging_config": module("vibenix.ui.logging_config", enable_console_logging=Mock()),
            "vibenix.ui.conversation": module("vibenix.ui.conversation", set_ui_adapter=Mock(), TerminalUIAdapter=Mock()),
            "vibenix.packaging_flow.run": module("vibenix.packaging_flow.run", run_packaging_flow=packaging),
            "vibenix.model_config": module("vibenix.model_config", load_saved_configuration=lambda: {"model": "fake"}, initialize_model_config=Mock()),
            "vibenix.ui.raw_terminal.terminal_vibenix_settings": module("vibenix.ui.raw_terminal.terminal_vibenix_settings", ensure_settings_configured=Mock()),
            "vibenix.ccl_log_safe": module("vibenix.ccl_log_safe", setup_safe_logging=Mock()),
        }
        helper = load("recovery_process_main", ROOT / "scripts/recovery_process.py")
        ns = {"logger": Mock(), "set_ui_mode": Mock(), "sys": sys, "argparse": __import__("argparse"),
              "config": types.SimpleNamespace(), "record_exception": helper.record_exception,
              "finish_session": Mock(), "SessionTimeout": helper.SessionTimeout}
        function_namespace(changed_source("main"), {"main", "run_terminal_ui"}, ns)
        return ns, mods

    def test_raw_coordinator_exception_artifact_and_nonzero_main(self):
        ns, mods = self.make_namespace(ValueError("coordinator failure"))
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"VIBENIX_RECOVERY_DIAGNOSTICS": tmp}, clear=True), modules(mods), patch.object(sys, "argv", ["vibenix", "fake-local-url"]):
            with self.assertRaises(SystemExit) as outcome:
                ns["main"]()
            self.assertEqual(outcome.exception.code, 1)
            artifact = json.loads((Path(tmp) / "harness-exception.json").read_text())
            self.assertEqual(artifact["phase"], "raw-coordinator")
            self.assertEqual(artifact["exception_type"], "ValueError")
            self.assertIn("coordinator failure", artifact["message"])
            ns["finish_session"].assert_any_call("EXCEPTION")

    def test_normal_finish_cleans(self):
        ns, mods = self.make_namespace()
        with modules(mods), patch.object(sys, "argv", ["vibenix", "fake-local-url"]):
            ns["main"]()
        ns["finish_session"].assert_called_once_with()

    def test_session_deadline_exception_returns124(self):
        ns, mods = self.make_namespace()
        def timeout(**kwargs):
            raise ns["SessionTimeout"]("deadline")
        ns["run_terminal_ui"] = timeout
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"VIBENIX_RECOVERY_DIAGNOSTICS": tmp}, clear=True), modules(mods), patch.object(sys, "argv", ["vibenix", "fake-local-url"]):
            with self.assertRaises(SystemExit) as outcome:
                ns["main"]()
            self.assertEqual(outcome.exception.code, 124)
            ns["finish_session"].assert_any_call("TIMEOUT")

    def test_terminal_usage_fields_logged_exactly_once(self):
        helper = load("recovery_process_usage", ROOT / "scripts/recovery_process.py")
        logger = Mock()
        manager = Mock()
        manager.get_session_usage.return_value = types.SimpleNamespace(prompt_tokens=12, completion_tokens=34, cache_read_tokens=5)
        manager.get_session_cost.return_value = 0.5
        templated = types.ModuleType("vibenix.ui.conversation_templated")
        templated.get_model_prompt_manager = lambda: manager
        ns = function_namespace(changed_source("ccl_log_safe"), {"_log_terminal_usage"}, {
            "Optional": __import__("typing").Optional, "get_logger": lambda: logger, "close_logger": Mock()})
        with patch.object(helper.threading, "Timer"), modules({"vibenix.ui.conversation_templated": templated}):
            helper.begin_session(60, ns["_log_terminal_usage"])
            helper.finish_session("TIMEOUT")
            helper.finish_session()
        logger.log_session_end.assert_called_once_with(signal="TIMEOUT", total_cost=0.5,
            total_input_tokens=12, total_output_tokens=34, total_cache_read_tokens=5)

    def test_ccl_uses_terminal_usage_callback_not_duplicate_end(self):
        source = changed_source("ccl_log_safe")
        self.assertEqual(source.count("logger.log_session_end("), 1)
        self.assertIn("_log_terminal_usage", source)
        self.assertNotIn("threading.Timer", source)
        self.assertIn("finish_session(signal_name)", source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
