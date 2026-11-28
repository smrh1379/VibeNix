"""Recompute outcome summaries from the public task-level export; no provider calls."""
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = {'Sol': 'sol62-remote-v1', 'Luna': 'luna-remote-v1', 'Nano': 'gpt5nano-all50-v1'}
RECOVERY = {'Sol': 'sol62-remote-recovery-v1', 'Luna': 'luna-remote-recovery-v1'}
FOLLOWUP = 'gpt5nano-budget32k-v1'


def read_rows(path=ROOT / 'results/task-outcomes.csv'):
    with path.open(newline='', encoding='utf-8') as stream:
        rows = list(csv.DictReader(stream))
    pairs = {(row['cohort'], row['task_id']) for row in rows}
    if len(pairs) != len(rows):
        raise ValueError('Duplicate cohort/task pair')
    return rows


def successes(rows, field, value):
    return {row['task_id'] for row in rows if row[field] == value
            and (field == 'generation_status' or row['eligibility'] == 'eligible')}


def summarize(rows):
    by = {label: [x for x in rows if x['cohort'] == label]
          for label in (*ORIGINAL.values(), *RECOVERY.values(), FOLLOWUP)}
    original, cumulative = {}, {}
    for name, label in ORIGINAL.items():
        cohort = by[label]
        eligible = {x['task_id'] for x in cohort if x['eligibility'] == 'eligible'}
        saved = successes(cohort, 'generation_status', 'saved_package')
        base = successes(cohort, 'base_status', 'pass')
        additional = successes(cohort, 'additional_status', 'pass')
        original[name] = (len(saved), len(cohort), len(base), len(additional), len(eligible))
        if name in RECOVERY:
            retry = by[RECOVERY[name]]
            if not {x['task_id'] for x in retry} <= {x['task_id'] for x in cohort}:
                raise ValueError('Recovery contains a task outside the original cohort')
            if not {x['task_id'] for x in retry if x['eligibility'] == 'eligible'} <= eligible:
                raise ValueError('Recovery contains a new eligible task')
            cumulative[name] = (len(saved | successes(retry, 'generation_status', 'saved_package')),
                                len(cohort), len(base | successes(retry, 'base_status', 'pass')),
                                len(additional | successes(retry, 'additional_status', 'pass')),
                                len(eligible))
    followup = by[FOLLOWUP]
    return original, cumulative, Counter(x['generation_status'] for x in followup), sum(bool(x['eligibility']) for x in followup)


def main():
    rows = read_rows()
    original, cumulative, followup, classified = summarize(rows)
    for heading, groups in [('Original/effective cohorts', original), ('Original or recovery (cumulative)', cumulative)]:
        print(heading)
        print('| Configuration | Saved | Base | Additional |\n|---|---:|---:|---:|')
        for name, (saved, total, base, extra, eligible) in groups.items():
            print(f'| {name} | {saved}/{total} | {base}/{eligible} | {extra}/{eligible} |')
        print()
    print('Separate 32k follow-up:', ', '.join(f'{k}={v}' for k, v in sorted(followup.items())))
    print(f'Eligibility classifications available: {classified}/{sum(followup.values())}')
    eligible = [row for row in rows if row['cohort'] == FOLLOWUP and row['eligibility'] == 'eligible']
    if classified == sum(followup.values()) and eligible:
        for label, field in [('Base', 'base_status'), ('Additional', 'additional_status')]:
            print(f'{label} passes: {sum(row[field] == "pass" for row in eligible)}/{len(eligible)} eligible')


if __name__ == '__main__':
    main()
