"""Timeout usage recovery must preserve receipts and fail closed on ambiguity."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from common import ccl_session_usage,sha256
from prepare_all50_study import STUDY,task_row

NORMAL='session_end =\n  signal = TIMEOUT\n  total_input_tokens = 42\n  total_output_tokens = 7\n  total_cache_read_tokens = 10\n'
INTERLEAVED=NORMAL.replace('session_end =\n','session_end =\ncost = 0.000000\n')

class TimeoutAccountingTests(unittest.TestCase):
    def parse(self,text):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'run.ccl').write_text(text)
            return ccl_session_usage(p)

    def test_normal_and_exact_interleaving(self):
        for text in (NORMAL,INTERLEAVED):
            usage,error=self.parse(text)
            self.assertIsNone(error)
            self.assertEqual(usage,{'total_input_tokens':42,'total_output_tokens':7,'total_cache_read_tokens':10})

    def test_ambiguity_and_other_root_sections_fail_closed(self):
        for text in (INTERLEAVED+'  total_input_tokens = 42\n',
                     INTERLEAVED+NORMAL,
                     INTERLEAVED.replace('cost = 0.000000','other_section ='),
                     INTERLEAVED.replace('cost = 0.000000','cost = UNKNOWN'),
                     INTERLEAVED.replace('  total_input_tokens = 42\n',''),
                     INTERLEAVED.replace('total_cache_read_tokens = 10','total_cache_read_tokens = 100')):
            usage,error=self.parse(text)
            self.assertIsNone(usage)
            self.assertIsNotNone(error)

    def test_hash_bound_annotation_preserves_timeout_and_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);f=root/'runs'/(STUDY+'-31');f.mkdir(parents=True)
            receipt=f/'trial.json';ccl=f/'run.ccl';note=f/'accounting-annotation.json'
            row={'status':'timed_out','session_timed_out':True,'terminal_token_usage':None,
                 'usage_problem':'Missing or multiple total_input_tokens','client_cleanup':{'unresolved_groups':[]}}
            receipt.write_text(json.dumps(row));before=receipt.read_bytes();ccl.write_text(INTERLEAVED)
            (f/'post-task-cleanup.json').write_text('{"complete":true}')
            usage,error=ccl_session_usage(f);self.assertIsNone(error)
            data={'original_receipt_sha256':sha256(receipt),'ccl_sha256':sha256(ccl),'terminal_token_usage':usage}
            note.write_text(json.dumps(data))
            effective=task_row(root,'31');self.assertEqual(effective['status'],'timed_out')
            self.assertEqual(effective['terminal_token_usage'],usage);self.assertEqual(receipt.read_bytes(),before)
            for target,bad in ((receipt,'{}'),(ccl,NORMAL),(note,'{}'),(f/'post-task-cleanup.json','{"complete":false}')):
                original=target.read_bytes();target.write_text(bad)
                with self.assertRaises(RuntimeError):task_row(root,'31')
                target.write_bytes(original)

if __name__=='__main__':unittest.main()
