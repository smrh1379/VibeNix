"""Shared, dependency-free utilities for the Table 4 reproduction kit."""
from __future__ import annotations

import csv
import hashlib
import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AGENT_COMMIT = '9f5bac88d5e80166cbcfb9b0f24555110e845624'
ARTIFACT_COMMIT = '9caa6dec2d87c326ae3ec87e15b613edc3a4b353'


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_models() -> dict:
    return json.loads((ROOT / 'configs/models.json').read_text(encoding='utf-8'))


def load_tasks() -> list[dict[str, str]]:
    path = ROOT / 'protocol/selected_tasks.csv'
    metadata = json.loads((ROOT / 'protocol/sample_metadata.json').read_text(encoding='utf-8'))
    assert sha256(path) == metadata['selected_tasks_sha256'], 'Frozen sample checksum mismatch'
    with path.open(newline='', encoding='utf-8') as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 50, 'Expected 50 frozen tasks'
    assert len({r['task_id'] for r in rows}) == 50
    assert len({r['package_name'] for r in rows}) == 50, 'Nonunique package_names: Vibenix CSV lookup would be ambiguous'
    assert [int(r['task_id']) for r in rows] == metadata['task_ids_in_selection_order']
    assert all(re.fullmatch(r'[a-zA-Z0-9_-]+', r['pname']) for r in rows)
    return rows


def load_dataset(vibepkgs_dir: Path) -> dict[str, dict]:
    dataset_path = vibepkgs_dir / 'dataset_generation/outputs/nix_bench.csv'
    with dataset_path.open(newline='', encoding='utf-8') as stream:
        records = list(csv.DictReader(stream))
    by_id = {r['random_order']: r for r in records}
    assert len(by_id) == len(records), 'Duplicate random_order in upstream dataset'
    for t in load_tasks():
        row = by_id.get(t['task_id'])
        if row is None:
            raise RuntimeError('Upstream dataset missing task '+ t['task_id'])
        for key in ('package_name','pname','version','fully_qualified_name','nixpkgs_target_bump'):
            if row[key] != t[key]:
                raise RuntimeError(f'Task {t["task_id"]} metadata mismatch: {key} {row[key]!r} != {t[key]!r}')
        if row['commit_hash'] != t['reference_commit']:
            raise RuntimeError('Reference commit mismatch for '+t['task_id'])
    return by_id


def safe_slug(s: str) -> str:
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}', s):
        raise ValueError(f'Unsafe name: {s!r}')
    return s


def decimal_money(value: str) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError) as exc:
        raise ValueError(f'Invalid decimal amount {value!r}') from exc
    if not amount.is_finite() or amount < 0:
        raise ValueError('Monetary amount must be finite and nonnegative')
    return amount


def ccl_cost(job_dir: Path) -> tuple[Decimal | None, str | None, Path | None]:
    """Find only valid, terminal session costs; no zero default for missing/failed logs."""
    logs = sorted(job_dir.rglob('run.ccl'))
    if len(logs) != 1:
        return None, f'Expected exactly one run.ccl; found {len(logs)}', None
    txt = logs[0].read_text(encoding='utf-8', errors='replace')
    match = re.findall(r'(?m)^session_end\s*=\s*\n((?:  [^\n]*\n|\n)*)', txt)
    if len(match) != 1:
        return None, f'Expected one session_end; found {len(match)}', logs[0]
    values = re.findall(r'(?m)^  total_cost\s*=\s*(\S+)', match[0])
    if len(values) != 1:
        return None, 'Missing or multiple terminal total_cost', logs[0]
    try:
        return decimal_money(values[0]), None, logs[0]
    except ValueError as exc:
        return None, str(exc), logs[0]


def locate_package(job_dir: Path, pname: str) -> Path | None:
    """Locate saved generated recipe. Multiple candidates are ambiguous, not success."""
    paths = [p for p in job_dir.rglob('package.nix')
             if p.is_file() and not p.is_symlink() and 'maintenance-input' not in p.parts]
    # Prefer the directory named exactly for the package.
    matches = [p for p in paths if p.parent.name == pname]
    if len(matches) == 1:
        return matches[0]
    if len(paths) == 1:
        return paths[0]
    return None


def ccl_has_save_marker(logfile: Path | None) -> bool | None:
    if logfile is None:
        return None
    txt = logfile.read_text(encoding='utf-8', errors='replace')
    return bool(re.search(r'(?m)^save_package\s*=\s*$', txt))


def atomic_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.new')
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    tmp.replace(path)


def ccl_session_usage(job_dir: Path) -> tuple[dict | None, str | None]:
    """Read terminal token counts, independently of any possibly-zero price estimate."""
    logs = sorted(job_dir.rglob('run.ccl'))
    if len(logs) != 1:
        return None, f'Expected one run.ccl, got {len(logs)}'
    txt = logs[0].read_text(encoding='utf-8', errors='replace')
    # A flushed top-level cost diagnostic can interleave with the terminal
    # section on timeout. Accept only that exact numeric diagnostic, not an
    # arbitrary new root section; duplicate/missing token fields still fail.
    sections = re.findall(r'(?m)^session_end[ \t]*=[ \t]*\n((?:  [^\n]*\n|cost = [0-9]+\.[0-9]+[ \t]*\n|\n)*)', txt)
    if len(sections) != 1:
        return None, 'Missing or multiple terminal session_end sections'
    result = {}
    for name in ['total_input_tokens', 'total_output_tokens', 'total_cache_read_tokens']:
        m = re.findall(r'(?m)^  ' + name + r'\s*=\s*(\d+)\s*$', sections[0])
        if len(m) != 1:
            return None, 'Missing or multiple ' + name
        result[name] = int(m[0])
    if not result['total_input_tokens'] and not result['total_output_tokens']:
        return None, 'Zero token usage; cannot distinguish free usage from incomplete logging'
    if result['total_cache_read_tokens'] > result['total_input_tokens']:
        return None, 'Cached-token count greater than input-token count'
    return result, None


def cost_from_usage(tokens: dict, spec: dict) -> Decimal:
    """Provisional cost estimate using explicitly configured prices and token counts."""
    inp = decimal_money(spec['input_per_million'])
    out = decimal_money(spec['output_per_million'])
    cache = decimal_money(spec['cache_read_per_million'])
    raw = int(tokens['total_input_tokens'])
    cached = int(tokens['total_cache_read_tokens'])
    generated = int(tokens['total_output_tokens'])
    if raw < cached or min(raw,cached,generated) < 0:
        raise ValueError('Invalid token counts')
    return ((raw-cached)*inp+cached*cache+generated*out)/Decimal(1000000)
