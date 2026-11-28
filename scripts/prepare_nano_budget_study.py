"""Prepare the approved nano budget32k condition using local pinned sources only."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from nano_budget_protocol import prepare


if __name__ == '__main__':
    plan = prepare(ROOT)
    print(json.dumps({'prepared': plan['study_label'], 'task_count': len(plan['task_ids']),
                      'cache_condition': plan['cache_condition']}), flush=True)
