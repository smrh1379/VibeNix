"""Exact hash-bound recovery of one preserved interleaved timeout receipt.

Not a general malformed-log parser. No source/log/receipt rewriting or inference
from message-level token estimates. Only the observed immutable task199 incident.
"""
from pathlib import Path
import json
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import sha256
TRIAL='9fc7ae1fdab0fd7320234b57f92756ea581eced4cc8c87296b13d3a06d1c98c1'
CCL='daafc8547c1ab57aa6687225276c90ce8034cd81cc6ab7cd3cd52bc28922f6cb'
USAGE={'total_input_tokens':2062086,'total_output_tokens':308008,'total_cache_read_tokens':643328}
TAIL=('session_end =\ninput_tokens = 4448\n  elapsed = 00:56:48.283\n'
      '  output_tokens = 234\n  signal = TIMEOUT\n  total_cost = 0.000000\n'
      '  cost = 0.000000\n  total_input_tokens = 2062086\n'
      'nixpkgs_read_file_content =\ntotal_output_tokens = 308008\n'
      'total_cache_read_tokens = 643328\n')


def recover(folder,row):
    folder=Path(folder);note_path=folder/'accounting-annotation.json'
    if not note_path.exists():return row
    for path in [note_path,folder/'trial.json',folder/'run.ccl',folder/'post-task-cleanup.json']:
        if path.is_symlink():raise RuntimeError('Symlink accounting evidence')
    note=json.loads(note_path.read_text(encoding='utf-8'))
    text=(folder/'run.ccl').read_text(encoding='utf-8')
    starts=re.findall(r'^session_end\s*=',text,re.M)
    tail=text[text.rfind('session_end ='):]
    cleanup=json.loads((folder/'post-task-cleanup.json').read_text(encoding='utf-8'))
    if (row.get('study_label')!='gpt5nano-budget32k-v1' or row.get('task_id')!='199'
        or row.get('status')!='timed_out' or row.get('session_timed_out') is not True
        or row.get('terminal_token_usage') is not None
        or row.get('usage_problem')!='Missing or multiple total_input_tokens'
        or row.get('client_cleanup',{}).get('unresolved_groups')!=[]
        or cleanup.get('complete') is not True or len(starts)!=1 or tail!=TAIL
        or sha256(folder/'trial.json')!=TRIAL or sha256(folder/'run.ccl')!=CCL
        or note.get('original_receipt_sha256')!=TRIAL or note.get('ccl_sha256')!=CCL
        or note.get('terminal_token_usage')!=USAGE or note.get('status_unchanged')!='timed_out'):
        raise RuntimeError('Exact timeout accounting annotation mismatch')
    return {**row,'terminal_token_usage':dict(USAGE),'usage_problem':None,
            'original_usage_problem':row['usage_problem'],
            'accounting_annotation_sha256':sha256(note_path)}
