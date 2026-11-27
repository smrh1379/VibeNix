"""Offline freeze and source preparation for the approved nine-task nano condition.

No network, model, cleanup, service operation, or mutation of an earlier study.
All manifests bind file contents only; old lock contents/metadata are excluded.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from common import AGENT_COMMIT, ARTIFACT_COMMIT, atomic_json, sha256
from patch_recovery_harness import patch_checkout

STUDY = 'gpt5nano-budget32k-v1'
MODEL = 'openai/gpt-5-nano'
SERVICE = 'vibenix-gpt5nano-budget32k.service'
GUARD = 'vibenix-gpt5nano-budget32k-safety.service'
TASK_IDS = ['243', '199', '166', '81', '17', '274', '169', '281', '83']
BASELINE = 'gpt5nano-all50-v1'
BASELINE_HASHES = {
    'baseline_plan_sha256': 'aa84838251a964e0122dfe73c110a16c778d9619d39631bba857589052838bd5',
    'baseline_validation_plan_sha256': '973805e204a3ea39d7d6176e1c881f0f9262148db5637f6e86f33a116a156475',
    'baseline_validation_summary_sha256': '76282e41efcc99bca375afaba08a4de49ecbbebf1ed8e0186848e3cf9d3a5698',
}
CONFIG = 'configs/gpt5nano_budget32k_study.json'
HELPERS = [
    'nano_budget_protocol.py', 'prepare_nano_budget_study.py',
    'run_nano_budget_task.py', 'run_nano_budget_study.py',
    'validate_nano_budget_study.py', 'remote_nano_budget_control.py',
    'guard_nano_budget_service.py', 'monitor_nano_budget_study.py',
    'nano_budget_safety.py', 'nano_budget_accounting.py', 'common.py', 'recovery_process.py',
    'patch_recovery_harness.py', 'run_recovery_task.py', 'recovery_protocol.py',
    'nix_build_identity_guard.py', 'wait_nix_cleanup.py', 'nano_chat_compat.py',
    'remote_tunnel_lease.py', 'remote_luna_control.py', 'bounded_ssh_retry.py',
    'prepare_reference_task.py', 'run_pinned_validator_task.py',
    'validate_packages.py', 'prepare_validation_sources.sh', 'docker_safety_snapshot.py',
]
BASELINE_VALIDATION = {tid: ('no_reference_checks' if i < 5 else 'eligible')
                       for i, tid in enumerate(TASK_IDS)}
LIMITS = {'nix_build_seconds': 420, 'build_wall_seconds': 900,
          'eval_wall_seconds': 60, 'log_wall_seconds': 30,
          'session_seconds': 3600, 'outer_seconds': 3900,
          'cleanup_seconds': 600, 'max_tokens': 32768,
          'parallel_tool_calls': False}
OLD_CHAT = '                _cached_model = OpenAIChatModel(config["model_name"], provider=provider, settings=model_settings)'
NEW_CHAT = '                from vibenix.nano_chat_compat import NanoChatModel\n                _cached_model = NanoChatModel(config["model_name"], provider=provider, settings=model_settings)'
TOKEN_EXCEPTION = ('Model token limit (8192) exceeded before any response was generated. '
                   'Increase the `max_tokens` model setting, or simplify the prompt to result '
                   'in a shorter response that will fit within the limit.')


def _safe(root, rel):
    parts = PurePosixPath(rel)
    if parts.is_absolute() or '..' in parts.parts or '\\' in rel or ':' in rel:
        raise RuntimeError('Unsafe evidence path: ' + rel)
    target = Path(root).joinpath(*parts.parts)
    if not target.resolve().is_relative_to(Path(root).resolve()):
        raise RuntimeError('Evidence escapes root: ' + rel)
    current = target
    while current != Path(root):
        if current.is_symlink():
            raise RuntimeError('Symlink evidence refused: ' + str(current))
        current = current.parent
    return target


def read_json(path):
    path = Path(path)
    if path.is_symlink():
        raise RuntimeError('Symlink evidence refused: ' + str(path))
    return json.loads(path.read_text(encoding='utf-8'))


def task_folder(root, tid):
    if str(tid) not in TASK_IDS:
        raise RuntimeError('Task outside approved budget selection')
    return Path(root) / 'runs' / (STUDY + '-' + str(tid))


def task_row(root, tid):
    receipt = task_folder(root, tid) / 'trial.json'
    if not receipt.exists():return None
    from nano_budget_accounting import recover
    return recover(receipt.parent,read_json(receipt))


def _old_folder(root, label):
    direct = Path(root) / 'runs' / label
    mirror = Path(root) / 'runs' / BASELINE / 'tasks' / label
    if direct.exists() == mirror.exists():
        raise RuntimeError('Missing or ambiguous original task layout: ' + label)
    return direct if direct.exists() else mirror


def _layout(root):
    folders = [_old_folder(root, BASELINE + '-' + tid) for tid in TASK_IDS]
    layouts = {'mirror' if p.parent.name == 'tasks' else 'direct' for p in folders}
    if len(layouts) != 1:
        raise RuntimeError('Mixed original task layouts refused')
    return layouts.pop()


def config(root=ROOT):
    root = Path(root)
    cfg = read_json(root / CONFIG)
    old = read_json(root / 'configs/gpt5nano_all50_study.json')
    if any(cfg.get(key) != digest for key, digest in BASELINE_HASHES.items()):
        raise RuntimeError('Original nano baseline identity changed')
    old_plan = read_json(root / 'runs' / BASELINE / 'plan.json')
    if sha256(root / 'configs/gpt5nano_all50_study.json') != old_plan['config_sha256']:
        raise RuntimeError('Original nano configuration identity changed')
    # The original config supplies all unchanged experimental parameters.
    expected = {**old, 'study_label': STUDY, 'limits': LIMITS, 'task_ids': TASK_IDS,
                'cache_condition': 'warm-shared-store-no-new-cleanup'}
    extras = {'baseline_study', 'baseline_plan_sha256', 'baseline_validation_plan_sha256',
              'baseline_validation_summary_sha256', 'baseline_validation', 'experimental_change'}
    if {k: v for k, v in cfg.items() if k not in extras} != expected:
        raise RuntimeError('Approved cap-only nano condition changed')
    if (cfg['model_id'] != MODEL or cfg['agent_commit'] != AGENT_COMMIT
            or cfg['artifact_commit'] != ARTIFACT_COMMIT
            or cfg['api_base'] != 'http://127.0.0.1:20129/v1'
            or cfg['reasoning_effort'] != 'unconfigured_provider_default'
            or cfg.get('baseline_study') != BASELINE
            or cfg.get('baseline_validation') != BASELINE_VALIDATION):
        raise RuntimeError('Nano identity, pins, reasoning or validation strata changed')
    checks = {'protocol/selected_tasks.csv': 'task_sample_sha256',
              'configs/optimized_vibenix_settings.json': 'settings_sha256',
              'runs/luna-remote-v1/environment.patch': 'environment_patch_sha256',
              f'runs/{BASELINE}/plan.json': 'baseline_plan_sha256',
              f'validation_outputs/{BASELINE}/plan.json': 'baseline_validation_plan_sha256',
              f'validation_outputs/{BASELINE}/summary.json': 'baseline_validation_summary_sha256'}
    for rel, key in checks.items():
        if sha256(_safe(root, rel)) != cfg.get(key):
            raise RuntimeError('Frozen baseline/sample/settings changed: ' + rel)
    return cfg


def _legacy(root, cfg, layout):
    """Bind both identities; verify the complete manifest for the present layout."""
    result = {}
    for name, spec in cfg['original_manifests'].items():
        path = _safe(root, 'runs/paired-harness-recovery-v1/' + name)
        manifest = read_json(path)
        actual_hash = sha256(path)
        actual_count = len(manifest)
        alias = (layout == 'direct' and name == 'original-evidence-manifest.json'
                 and actual_hash == cfg['original_manifests']['remote-original-evidence-manifest.json']['sha256']
                 and actual_count == cfg['original_manifests']['remote-original-evidence-manifest.json']['count'])
        if alias:
            remote_path = _safe(root, 'runs/paired-harness-recovery-v1/remote-original-evidence-manifest.json')
            if path.read_bytes() != remote_path.read_bytes():
                raise RuntimeError('Historical remote manifest alias is not byte-identical')
        elif actual_hash != spec['sha256'] or actual_count != spec['count']:
            raise RuntimeError('Legacy original manifest identity/count changed')
        active = name == ('original-evidence-manifest.json' if layout == 'mirror'
                          else 'remote-original-evidence-manifest.json')
        for rel, digest in manifest.items():
            target = _safe(root, rel)
            if active and sha256(target) != digest:
                raise RuntimeError('Legacy original evidence changed: ' + rel)
        result[name] = {**spec, 'contents_verified': active}
        if alias:
            result[name].update({'historical_remote_alias': 'remote-original-evidence-manifest.json',
                                 'actual_sha256': actual_hash, 'actual_count': actual_count})
    return result


def _baseline_row(root, tid):
    folder = _old_folder(root, BASELINE + '-' + tid)
    row = read_json(folder / 'trial.json')
    cleanup = read_json(folder / 'post-task-cleanup.json')
    if (row.get('task_id') != tid or row.get('study_label') != BASELINE
            or row.get('model_id') != MODEL or row.get('limits', {}).get('max_tokens') != 8192
            or not row.get('terminal_token_usage') or row.get('usage_problem') is not None
            or row.get('client_cleanup', {}).get('unresolved_groups')
            or cleanup.get('complete') is not True):
        raise RuntimeError('Original failed task usage/cleanup mismatch: ' + tid)
    exception = row.get('harness_exception', {})
    if (exception.get('exception_type') != 'UnexpectedModelBehavior'
            or exception.get('message') != TOKEN_EXCEPTION
            or row.get('session_timed_out') or row.get('outer_timeout')
            or row.get('runner_error') or row.get('provider_error_detected')):
        raise RuntimeError('Original exact 8192 failure required: ' + tid)
    usage = row['terminal_token_usage']
    if any(type(usage.get(k)) is not int or usage[k] < 0
           for k in ('total_input_tokens', 'total_output_tokens', 'total_cache_read_tokens')):
        raise RuntimeError('Original token accounting unknown: ' + tid)
    if tid == '243':
        annotation = read_json(folder / 'outcome-annotation.json')
        exception = row.get('harness_exception', {})
        if (row.get('status') != 'infrastructure_error'
                or exception.get('exception_type') != 'UnexpectedModelBehavior'
                or exception.get('message') != TOKEN_EXCEPTION
                or annotation.get('original_receipt_sha256') != sha256(folder / 'trial.json')
                or annotation.get('status') != 'generation_failed'
                or annotation.get('cause') != 'model_output_token_budget_exhausted'
                or annotation.get('max_tokens_unchanged') != 8192
                or annotation.get('new_attempts') != 0):
            raise RuntimeError('Task243 exact annotated 8192 exception mismatch')
        row = {**row, 'status': 'generation_failed', 'original_status': 'infrastructure_error'}
    if row.get('status') != 'generation_failed':
        raise RuntimeError('Only original generation failures selected: ' + tid)
    return folder, row


def _selection(root, cfg):
    summary = read_json(Path(root) / 'validation_outputs' / BASELINE / 'summary.json')
    if summary.get('complete') is not True or len(summary.get('tasks', [])) != 50:
        raise RuntimeError('Complete original all50 validation required')
    strata = {r['task_id']: r['eligibility'] for r in summary['tasks']
              if r['task_id'] in TASK_IDS}
    if strata != BASELINE_VALIDATION:
        raise RuntimeError('Original validation eligibility changed')
    tasks = {}
    for tid in TASK_IDS:
        folder, row = _baseline_row(root, tid)
        files = {p.name: sha256(p) for p in folder.iterdir()
                 if p.is_file() and not p.name.endswith('.lock')}
        if not {'trial.json', 'run.ccl', 'post-task-cleanup.json'} <= files.keys():
            raise RuntimeError('Missing original receipt/CCL/cleanup: ' + tid)
        tasks[tid] = {'effective_status': row['status'], 'files': files,
                      'terminal_token_usage': row['terminal_token_usage']}
    return {'schema_version': 1, 'study_label': STUDY, 'baseline_study': BASELINE,
            'task_ids': TASK_IDS, 'baseline_validation': strata, 'tasks': tasks,
            'baseline_plan_sha256': cfg['baseline_plan_sha256'],
            'baseline_validation_plan_sha256': cfg['baseline_validation_plan_sha256'],
            'baseline_validation_summary_sha256': cfg['baseline_validation_summary_sha256']}


def _source_inventory(root, cfg):
    """Scope public evidence, not workspaces, caches, Git trees or lock metadata."""
    root = Path(root)
    paths = set()
    def add(path):
        rel = path.relative_to(root).as_posix()
        _safe(root, rel)
        if path.is_file() and not path.name.endswith('.lock'):
            paths.add(rel)
    old = root / 'runs' / BASELINE
    for p in old.iterdir():
        add(p)
    # Both original 280 interruptions and the effective compatibility attempt remain evidence.
    labels = set(read_json(old / 'plan.json')['task_ids'])
    for tid in labels:
        folder = _old_folder(root, BASELINE + '-' + tid)
        for p in folder.iterdir():
            add(p)
        for p in (folder / 'recovery-diagnostics').glob('*/result.json'):
            add(p)
    task_parent = root / 'runs' if _layout(root) == 'direct' else old / 'tasks'
    for folder in task_parent.glob(BASELINE + '-280-*'):
        for p in folder.iterdir():
            add(p)
    validation = root / 'validation_outputs' / BASELINE
    # The public validator evidence is bounded by these exact artifact types/locations.
    for p in validation.iterdir():
        add(p)
    for tid in labels:
        folder = validation / tid
        for p in folder.iterdir():
            add(p)
        for p in (folder / 'evaluator').glob('*'):
            add(p)
        for p in (folder / 'staged').glob('*/*/package.nix'):
            add(p)
    old_plan = read_json(old / 'plan.json')
    for name, digest in old_plan['runner_hashes'].items():
        p = root / 'scripts' / name
        if sha256(p) != digest:
            raise RuntimeError('Original helper changed: ' + name)
        add(p)
    for rel in ('configs/gpt5nano_all50_study.json', 'configs/optimized_vibenix_settings.json',
                'protocol/selected_tasks.csv', 'runs/luna-remote-v1/environment.patch',
                'scripts/apply_nano_chat_compat.py'):
        add(root / rel)
    for name in cfg['original_manifests']:
        add(root / 'runs/paired-harness-recovery-v1' / name)
    return {rel: sha256(_safe(root, rel)) for rel in sorted(paths)}


def verify_preserved(root=ROOT):
    root = Path(root)
    cfg = config(root)
    path = root / 'runs' / STUDY / 'protected-original-evidence-manifest.json'
    manifest = read_json(path)
    layout = _layout(root)
    if (manifest.get('schema_version') != 1 or manifest.get('study_label') != STUDY
            or manifest.get('layout') != layout
            or manifest.get('legacy_manifests') != _legacy(root, cfg, layout)):
        raise RuntimeError('Protected original layout/legacy bindings changed')
    if manifest.get('files') != _source_inventory(root, cfg):
        raise RuntimeError('Protected original source/evidence contents changed')
    return manifest


def _runner_hashes(root):
    return {name: sha256(_safe(root, 'scripts/' + name)) for name in HELPERS}


def _plan(root, cfg):
    folder = root / 'runs' / STUDY
    return {**cfg, 'workspace': str(root.parent / 'home' / ('vibenix-' + STUDY)),
            'selected_tasks_sha256': cfg['task_sample_sha256'],
            'config_sha256': sha256(root / CONFIG),
            'selection_sha256': sha256(folder / 'selection.json'),
            'protected_original_evidence_manifest_sha256': sha256(folder / 'protected-original-evidence-manifest.json'),
            'environment_sha256': sha256(folder / 'environment.json'),
            'runner_hashes': _runner_hashes(root)}


def verify_frozen(root=ROOT):
    root = Path(root)
    cfg = config(root)
    folder = root / 'runs' / STUDY
    plan = read_json(folder / 'plan.json')
    if plan != _plan(root, cfg):
        raise RuntimeError('Frozen budget plan/helpers/config changed')
    verify_preserved(root)
    if read_json(folder / 'selection.json') != _selection(root, cfg):
        raise RuntimeError('Frozen budget selection changed')
    proof = read_json(folder / 'environment.json')
    if sha256(folder / 'environment.patch') != proof['full_diff_sha256']:
        raise RuntimeError('Frozen complete environment patch changed')
    return plan


def _git(checkout, *args):
    return subprocess.check_output(['git', '-C', str(checkout), *args])


def _freeze_json(path, value):
    if path.exists():
        if read_json(path) != value:
            raise RuntimeError('Refuse to replace frozen artifact: ' + str(path))
    else:
        atomic_json(path, value)


def preserve_only(root=ROOT):
    """Freeze layout-local originals/selection without creating a workspace."""
    root = Path(root)
    cfg = config(root)
    _runner_hashes(root)
    layout = _layout(root)
    legacy = _legacy(root, cfg, layout)
    selection = _selection(root, cfg)
    protected = {'schema_version': 1, 'study_label': STUDY, 'layout': layout,
                 'legacy_manifests': legacy, 'files': _source_inventory(root, cfg)}
    folder = root / 'runs' / STUDY
    folder.mkdir(parents=True, exist_ok=True)
    _freeze_json(folder / 'protected-original-evidence-manifest.json', protected)
    _freeze_json(folder / 'selection.json', selection)
    return verify_preserved(root)


def prepare(root=ROOT):
    root = Path(root)
    cfg = config(root)
    folder = root / 'runs' / STUDY
    if (folder / 'plan.json').exists():
        return verify_frozen(root)
    work = root.parent / 'home' / ('vibenix-' + STUDY)
    if work.exists():
        raise RuntimeError('Unrecorded workspace exists; inspect, never silently reuse')
    # Preserve before cloning; never change the patch module's globals.
    preserve_only(root)
    work.mkdir(parents=True)
    for name, pin in (('vibenix', AGENT_COMMIT), ('vibepkgs', ARTIFACT_COMMIT)):
        subprocess.run(['git', 'clone', '--no-hardlinks', '--no-checkout',
                        str(root / 'work' / name), str(work / name)], check=True)
        subprocess.run(['git', '-C', str(work / name), 'checkout', '--detach', pin], check=True)
        if _git(work / name, 'rev-parse', 'HEAD').decode().strip() != pin:
            raise RuntimeError('Pinned checkout mismatch')
    checkout = work / 'vibenix'
    # Do not assign to patch_recovery_harness globals or run the historical amendment.
    patch = patch_checkout(checkout)
    source = checkout / 'src/vibenix/model_config.py'
    text = source.read_text(encoding='utf-8')
    if text.count(OLD_CHAT) != 1 or NEW_CHAT in text:
        raise RuntimeError('Nano compatibility source anchor mismatch')
    source.write_text(text.replace(OLD_CHAT, NEW_CHAT, 1), encoding='utf-8', newline='\n')
    helper = checkout / 'src/vibenix/nano_chat_compat.py'
    if helper.exists():
        raise RuntimeError('Unexpected existing nano compatibility helper')
    helper.write_bytes((root / 'scripts/nano_chat_compat.py').read_bytes())
    patch = {k: v for k, v in patch.items() if k not in ('changed', 'applied')}
    patch['files'] = [{k: v for k, v in row.items() if k not in ('changed', 'before_sha256')}
                      for row in patch['files']]
    for row in patch['files']:
        if row['path'] == 'src/vibenix/model_config.py':
            row['after_sha256'] = sha256(source)
    patch['files'].append({'path': 'src/vibenix/nano_chat_compat.py', 'after_sha256': sha256(helper)})
    # Full source files (including untracked copied helpers) are individually bound.
    for row in patch['files']:
        if sha256(checkout / row['path']) != row['after_sha256']:
            raise RuntimeError('Prepared patch source hash mismatch')
    diff = _git(checkout, 'diff', '--binary')
    (folder / 'environment.patch').write_bytes(diff)
    proof = {'workspace': str(work), 'full_diff_sha256': hashlib.sha256(diff).hexdigest(),
             'patch_manifest': patch}
    _freeze_json(folder / 'environment.json', proof)
    _freeze_json(folder / 'plan.json', _plan(root, cfg))
    return verify_frozen(root)
