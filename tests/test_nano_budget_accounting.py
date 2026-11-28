"""Exact observed task199 recovery; arbitrary malformed logs remain blocked."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import nano_budget_accounting as a
from common import sha256

class Tests(unittest.TestCase):
    def test_exact_incident_and_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)
            row={'task_id':'199','study_label':'gpt5nano-budget32k-v1','status':'timed_out',
                 'session_timed_out':True,'terminal_token_usage':None,'usage_problem':'Missing or multiple total_input_tokens',
                 'client_cleanup':{'unresolved_groups':[]}}
            (f/'trial.json').write_text(json.dumps(row));(f/'run.ccl').write_text(a.TAIL)
            (f/'post-task-cleanup.json').write_text('{"complete":true}')
            th=sha256(f/'trial.json');ch=sha256(f/'run.ccl')
            with patch.object(a,'TRIAL',th),patch.object(a,'CCL',ch):
                self.assertEqual(a.recover(f,row),row)
                note={'original_receipt_sha256':th,'ccl_sha256':ch,'terminal_token_usage':a.USAGE,'status_unchanged':'timed_out'}
                (f/'accounting-annotation.json').write_text(json.dumps(note))
                before=(f/'trial.json').read_bytes();out=a.recover(f,row)
                self.assertEqual(out['terminal_token_usage'],a.USAGE);self.assertEqual(out['status'],'timed_out')
                self.assertEqual((f/'trial.json').read_bytes(),before)
                for path,content in [(f/'run.ccl',a.TAIL+'total_input_tokens = 1\n'),(f/'post-task-cleanup.json','{"complete":false}'),(f/'accounting-annotation.json','{}')]:
                    original=path.read_bytes();path.write_text(content)
                    with self.assertRaises(RuntimeError):a.recover(f,row)
                    path.write_bytes(original)
                with self.assertRaises(RuntimeError):a.recover(f,{**row,'task_id':'243'})
    def test_real_evidence_hash_and_totals(self):
        r=Path(__file__).resolve().parents[1]/'runs/gpt5nano-budget32k-v1/tasks/gpt5nano-budget32k-v1-199'
        if not r.exists():self.skipTest('Evidence mirror not available')
        self.assertEqual(sha256(r/'trial.json'),a.TRIAL);self.assertEqual(sha256(r/'run.ccl'),a.CCL)
        text=(r/'run.ccl').read_text(encoding='utf-8');self.assertEqual(text[text.rfind('session_end ='):],a.TAIL)

if __name__=='__main__':unittest.main()
