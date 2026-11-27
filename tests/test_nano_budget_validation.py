"""Offline, mocked checks for the additive nine-task validation protocol."""
import contextlib
import copy
import csv
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import validate_nano_budget_study as validation


class NanoBudgetValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'kit'
        self.root.mkdir()
        self.tasks = [
            {'task_id': tid, 'pname': 'package' + tid, 'package_name': 'Package ' + tid}
            for tid in validation.TASK_IDS
        ]
        self.baseline = {tid: 'no_reference_checks' if rank < 5 else 'eligible'
                         for rank, tid in enumerate(validation.TASK_IDS)}
        self.frozen = {'task_ids': list(validation.TASK_IDS), 'model_id': validation.MODEL,
                       'baseline_validation': self.baseline, 'source_pin': 'frozen'}
        self.protocol = types.SimpleNamespace(
            STUDY=validation.STUDY, MODEL=validation.MODEL, TASK_IDS=validation.TASK_IDS,
            config=Mock(return_value={}), verify_frozen=Mock(side_effect=lambda root: copy.deepcopy(self.frozen)),
            task_folder=lambda root, tid: root / 'runs' / (validation.STUDY + '-' + tid),
        )
        self.protocol.task_row = lambda root, tid: validation.read_json(
            self.protocol.task_folder(root, tid) / 'trial.json')
        self.dataset = {tid: {'random_order': tid, 'commit_hash': 'reference',
                              'post_nixpkgs_base': 'base', 'nixpkgs_target_bump': 'base'}
                        for tid in validation.TASK_IDS}
        for rank, task in enumerate(self.tasks):
            folder = self.protocol.task_folder(self.root, task['task_id'])
            folder.mkdir(parents=True)
            row = {'task_id': task['task_id'], 'study_label': validation.STUDY,
                   'model_id': validation.MODEL,
                   'status': 'generation_failed' if rank in (0, 5) else 'saved_package',
                   'terminal_token_usage': {'total_input_tokens': 20, 'total_output_tokens': 4,
                                            'total_cache_read_tokens': 0},
                   'usage_problem': None, 'client_cleanup': {'unresolved_groups': []}}
            self.write_json(folder / 'trial.json', row)
            self.write_json(folder / 'post-task-cleanup.json', {'complete': True})
            if row['status'] == 'saved_package':
                (folder / 'package.nix').write_text('{ generated = true; }', encoding='utf-8')
        self.evaluator = b'pinned evaluator source'
        files = {
            'work/vibepkgs/scripts/overlay_build_validator.py': self.evaluator,
            'work/vibepkgs/dataset_generation/outputs/nix_bench.csv': b'dataset',
        }
        for name in ('validate_nano_budget_study.py', 'prepare_reference_task.py',
                     'run_pinned_validator_task.py', 'validate_packages.py', 'common.py',
                     'nix_build_identity_guard.py', 'wait_nix_cleanup.py', 'nano_budget_accounting.py'):
            files['scripts/' + name] = name.encode()
        for name, content in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        self.prepare = Mock(side_effect=self.fake_prepare)
        self.real_evaluate = validation.evaluate
        self.evaluate = Mock(side_effect=self.fake_evaluate)
        self.wait = Mock()
        self.commands = Mock()
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(validation, 'load_tasks', return_value=[
            {'task_id': 'not-approved'}, *self.tasks, {'task_id': '280'}]))
        self.stack.enter_context(patch.object(validation, 'load_dataset', return_value=self.dataset))
        self.stack.enter_context(patch.object(validation.subprocess, 'check_output', side_effect=self.check_output))
        self.stack.enter_context(patch.object(validation.subprocess, 'run', self.commands))
        self.stack.enter_context(patch.object(validation, 'wait_for_cleanup', self.wait))
        self.stack.enter_context(patch.object(validation, 'prepare_reference_source', self.prepare))
        self.stack.enter_context(patch.object(validation, 'evaluate', self.evaluate))
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

    @staticmethod
    def write_json(path, value):
        path.write_text(json.dumps(value), encoding='utf-8')

    def check_output(self, command, **kwargs):
        if command[-2:] == ['rev-parse', 'HEAD']:
            return validation.ARTIFACT_COMMIT + '\n'
        if command[0] == 'git' and command[3] == 'show':
            return self.evaluator
        if command == ['nix', '--version']:
            return 'nix (Nix) 2.28.3\n'
        if command == ['which', 'nix']:
            return validation.STABLE_NIX + '\n'
        self.fail('Unexpected command: ' + repr(command))

    def fake_prepare(self, repo, data, folder):
        self.write_json(folder / 'source-preparation.json', {'revision': data['post_nixpkgs_base']})

    def fake_evaluate(self, root, repo, folder):
        tid = folder.name
        self.assertEqual(root, self.root)
        self.assertEqual(repo, self.root.parent / 'validation-sources/nixpkgs')
        staged = folder / 'staged' / ('package' + tid + '-package' + tid)
        self.assertTrue(staged.is_dir())
        source = self.protocol.task_folder(root, tid)
        package = staged / ('package' + tid) / 'package.nix'
        if (source / 'package.nix').exists():
            self.assertEqual(package.read_bytes(), (source / 'package.nix').read_bytes())
        else:
            self.assertFalse(package.exists())
        with (folder / 'reference.csv').open(newline='') as stream:
            self.assertEqual(list(csv.DictReader(stream)), [self.dataset[tid]])
        (folder / 'evaluator.log').write_text('completed', encoding='utf-8')
        eligible = self.baseline[tid] == 'eligible'
        return {'eligibility': self.baseline[tid],
                'base_status': ('fail' if tid == '274' else 'pass') if eligible else 'not_applicable',
                'additional_status': ('fail' if tid == '274' else 'pass') if eligible else 'not_applicable',
                'evaluator_exit_code': 0, 'outer_timed_out': False,
                'infrastructure_error_signatures': []}

    @property
    def target(self):
        return self.root / 'validation_outputs' / validation.STUDY

    def test_exact_subset_staging_missing_package_and_denominators(self):
        originals = {path: path.read_bytes() for path in (self.root / 'runs').rglob('*') if path.is_file()}
        summary = validation.run(self.root, self.protocol)
        self.assertEqual(validation.TASK_IDS, ('243', '199', '166', '81', '17', '274', '169', '281', '83'))
        self.assertEqual([row['task_id'] for row in summary['tasks']], list(validation.TASK_IDS))
        self.assertEqual((summary['planned'], summary['processed'], summary['eligible'],
                          summary['no_reference_checks']), (9, 9, 4, 5))
        self.assertEqual((summary['base_pass'], summary['additional_pass']), (3, 3))
        self.assertTrue(summary['final_percentages_reportable'])
        self.assertEqual(self.evaluate.call_count, 9)
        self.assertEqual(self.prepare.call_count, 9)
        self.assertEqual(self.protocol.verify_frozen.call_count, 2)
        self.assertEqual(originals, {path: path.read_bytes() for path in originals})
        self.assertEqual({path.name for path in self.root.joinpath('validation_outputs').iterdir()}, {validation.STUDY})
        plan = validation.read_json(self.target / 'plan.json')
        self.assertEqual(plan['limits_seconds'], {'eligibility': 60, 'base': 360, 'additional': 120,
                                                'outer': 900, 'source_preparation': 1200})
        self.assertEqual(plan['generation_inputs']['243']['package'], validation.fingerprint(self.root / 'absent'))

    def test_resume_checks_receipts_without_repeating_evaluation(self):
        validation.run(self.root, self.protocol)
        receipts = {path: path.read_bytes() for path in self.target.glob('*/validation.json')}
        self.evaluate.reset_mock()
        self.prepare.reset_mock()
        summary = validation.run(self.root, self.protocol)
        self.assertTrue(summary['complete'])
        self.evaluate.assert_not_called()
        self.prepare.assert_not_called()
        self.assertEqual(receipts, {path: path.read_bytes() for path in receipts})

    def test_resume_refuses_changed_measurement_source_and_preserves_receipts(self):
        validation.run(self.root, self.protocol)
        receipt = self.target / '243/validation.json'
        original = receipt.read_bytes()
        (self.root / 'scripts/prepare_reference_task.py').write_text('changed', encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'measurement plan changed'):
            validation.run(self.root, self.protocol)
        self.assertEqual(receipt.read_bytes(), original)

    def test_resume_refuses_changed_trial_package_cleanup_or_frozen_plan(self):
        validation.run(self.root, self.protocol)
        paths = [self.protocol.task_folder(self.root, '199') / name
                 for name in ('trial.json', 'package.nix', 'post-task-cleanup.json')]
        for path in paths:
            original = path.read_bytes()
            path.write_bytes(original + b'\n')
            with self.subTest(path=path.name), self.assertRaisesRegex(RuntimeError, 'measurement plan changed'):
                validation.run(self.root, self.protocol)
            path.write_bytes(original)
        self.frozen['source_pin'] = 'changed'
        with self.assertRaisesRegex(RuntimeError, 'measurement plan changed'):
            validation.run(self.root, self.protocol)

    def test_resume_refuses_modified_result_or_retained_output(self):
        validation.run(self.root, self.protocol)
        path = self.target / '243/validation.json'
        original = path.read_bytes()
        result = validation.read_json(path)
        result['measurement_plan_sha256'] = 'tampered'
        self.write_json(path, result)
        with self.assertRaisesRegex(RuntimeError, 'receipt content hash mismatch'):
            validation.run(self.root, self.protocol)
        result['receipt_sha256'] = validation.object_hash(
            {key: value for key, value in result.items() if key != 'receipt_sha256'})
        self.write_json(path, result)
        with self.assertRaisesRegex(RuntimeError, 'identity/hash mismatch'):
            validation.run(self.root, self.protocol)
        path.write_bytes(original)
        (self.target / '243/evaluator.log').write_text('tampered', encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'output hash mismatch'):
            validation.run(self.root, self.protocol)

    def test_evaluator_error_is_recorded_then_stops_and_cannot_resume(self):
        self.evaluate.side_effect = lambda *args: {'eligibility': 'evaluation_error',
            'base_status': 'unknown', 'additional_status': 'unknown',
            'evaluator_exit_code': 1, 'outer_timed_out': False, 'infrastructure_error_signatures': []}
        with self.assertRaisesRegex(RuntimeError, 'never silently retry'):
            validation.run(self.root, self.protocol)
        path = self.target / '243/validation.json'
        original = path.read_bytes()
        self.assertEqual(self.evaluate.call_count, 1)
        with self.assertRaisesRegex(RuntimeError, 'never silently retry'):
            validation.run(self.root, self.protocol)
        self.assertEqual(self.evaluate.call_count, 1)
        self.assertEqual(path.read_bytes(), original)
        summary = validation.read_json(self.target / 'summary.json')
        self.assertEqual(summary['evaluation_errors'], 1)
        self.assertFalse(summary['final_percentages_reportable'])

    def test_eligibility_mismatch_explicitly_stops(self):
        self.baseline['243'] = 'eligible'
        # Keep frozen baseline independent from the mocked evaluator's new result.
        self.frozen['baseline_validation'] = {tid: 'no_reference_checks' if rank < 5 else 'eligible'
                                              for rank, tid in enumerate(validation.TASK_IDS)}
        with self.assertRaisesRegex(RuntimeError, 'eligibility mismatch'):
            validation.run(self.root, self.protocol)
        receipt = validation.read_json(self.target / '243/validation.json')
        self.assertTrue(receipt['baseline_eligibility_mismatch'])
        self.assertEqual(self.evaluate.call_count, 1)

    def test_incomplete_attempt_is_not_retried(self):
        self.prepare.side_effect = RuntimeError('source preparation error')
        with self.assertRaisesRegex(RuntimeError, 'source preparation error'):
            validation.run(self.root, self.protocol)
        self.prepare.side_effect = self.fake_prepare
        with self.assertRaisesRegex(RuntimeError, 'Incomplete validation attempt'):
            validation.run(self.root, self.protocol)
        self.evaluate.assert_not_called()

    def test_known_usage_model_terminal_status_and_cleanup_required(self):
        path = self.protocol.task_folder(self.root, '243') / 'trial.json'
        original = validation.read_json(path)
        bad_rows = [
            {**original, 'model_id': 'other'}, {**original, 'status': 'running'},
            {**original, 'terminal_token_usage': None},
            {**original, 'terminal_token_usage': {'total_input_tokens': 0, 'total_output_tokens': 0,
                                                 'total_cache_read_tokens': 0}},
            {**original, 'usage_problem': 'unknown'},
            {**original, 'client_cleanup': {'unresolved_groups': [123]}},
        ]
        for row in bad_rows:
            self.write_json(path, row)
            with self.subTest(row=row), self.assertRaises(RuntimeError):
                validation.run(self.root, self.protocol)
        self.write_json(path, original)
        self.write_json(path.parent / 'post-task-cleanup.json', {'complete': False})
        with self.assertRaisesRegex(RuntimeError, 'cleanup required'):
            validation.run(self.root, self.protocol)
        self.assertFalse(self.target.exists())
        self.evaluate.assert_not_called()

    def test_wrong_label_cohort_order_or_baseline_is_rejected(self):
        cases = [('STUDY', 'gpt5nano-all50-v1'), ('MODEL', 'other'),
                 ('TASK_IDS', tuple(reversed(validation.TASK_IDS)))]
        for name, value in cases:
            previous = getattr(self.protocol, name)
            setattr(self.protocol, name, value)
            with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, 'cohort/model/label'):
                validation.run(self.root, self.protocol)
            setattr(self.protocol, name, previous)
        self.frozen['baseline_validation']['243'] = 'eligible'
        with self.assertRaisesRegex(RuntimeError, 'four eligible and five no-check'):
            validation.run(self.root, self.protocol)
        with patch.object(validation, 'run') as run:
            with self.assertRaises(SystemExit):
                validation.main(['--run-label', 'gpt5nano-all50-v1'])
            run.assert_not_called()
            validation.main([])
            run.assert_called_once_with()

    def test_unmodified_evaluator_and_stable_nix_are_required(self):
        path = self.root / 'work/vibepkgs/scripts/overlay_build_validator.py'
        path.write_bytes(b'locally modified')
        with self.assertRaisesRegex(RuntimeError, 'Unchanged pinned overlay evaluator'):
            validation.run(self.root, self.protocol)
        path.write_bytes(self.evaluator)
        with patch.object(validation.subprocess, 'check_output', side_effect=lambda command, **kwargs:
                          'nix (Nix) 2.34.0\n' if command == ['nix', '--version']
                          else self.check_output(command, **kwargs)):
            with self.assertRaisesRegex(RuntimeError, 'stable Nix 2.28.3'):
                validation.run(self.root, self.protocol)

    def test_pinned_evaluator_invocation_outer_timeout_and_error_classification(self):
        folder = self.root / 'validation_outputs' / validation.STUDY / '243'
        folder.mkdir(parents=True)
        process = Mock(pid=123)
        process.wait.side_effect = [validation.subprocess.TimeoutExpired('validator', 900), 143]
        with patch.object(validation.subprocess, 'Popen', return_value=process) as popen, \
                patch.object(validation.os, 'killpg', create=True) as killpg:
            result = self.real_evaluate(self.root, self.root.parent / 'validation-sources/nixpkgs', folder)
        self.assertEqual(result['eligibility'], 'evaluation_timeout')
        self.assertTrue(result['outer_timed_out'])
        self.assertEqual(process.wait.call_args_list[0].kwargs, {'timeout': 900})
        self.assertEqual(process.wait.call_args_list[1].kwargs, {'timeout': 15})
        killpg.assert_called_once_with(123, validation.signal.SIGTERM)
        command = popen.call_args.args[0]
        self.assertEqual(command[:3], [sys.executable, '-I', str(self.root / 'scripts/run_pinned_validator_task.py')])
        self.assertEqual(command[3], str(self.root / 'work/vibepkgs/scripts/overlay_build_validator.py'))
        self.assertTrue(popen.call_args.kwargs['start_new_session'])
        evaluator = folder / 'evaluator'
        evaluator.mkdir()
        self.write_json(evaluator / 'subprocess-events.json', [{'stderr': 'No space left on device'}])
        process.wait.side_effect = None
        process.wait.return_value = 1
        with patch.object(validation.subprocess, 'Popen', return_value=process):
            result = self.real_evaluate(self.root, self.root.parent / 'validation-sources/nixpkgs', folder)
        self.assertEqual(result['eligibility'], 'evaluation_error')
        self.assertEqual(result['infrastructure_error_signatures'], ['No space left on device'])

    def test_verify_after_detects_midrun_evidence_change(self):
        def change_after_evaluation(*args):
            result = self.fake_evaluate(*args)
            if args[-1].name == '83':
                path = self.protocol.task_folder(self.root, '243') / 'trial.json'
                path.write_bytes(path.read_bytes() + b'\n')
            return result
        self.evaluate.side_effect = change_after_evaluation
        with self.assertRaisesRegex(RuntimeError, 'changed during validation'):
            validation.run(self.root, self.protocol)
        self.assertEqual(self.protocol.verify_frozen.call_count, 2)


if __name__ == '__main__':
    unittest.main()
