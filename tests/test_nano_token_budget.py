import json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from common import sha256
from prepare_all50_study import STUDY,task_row,token_budget_exhausted
MSG='Model token limit (8192) exceeded before any response was generated. Increase the max_tokens model setting.'
class BudgetTests(unittest.TestCase):
 def test_exact_exception_not_generic_api_failure(self):
  self.assertTrue(token_budget_exhausted({'exception_type':'UnexpectedModelBehavior','message':MSG}))
  self.assertFalse(token_budget_exhausted({'exception_type':'ModelAPIError','message':MSG}))
  self.assertFalse(token_budget_exhausted({'exception_type':'UnexpectedModelBehavior','message':'Invalid response'}))
 def test_annotation_preserves_original_receipt_and_usage(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);f=root/'runs'/(STUDY+'-243');f.mkdir(parents=True);p=f/'trial.json'
   row={'status':'infrastructure_error','terminal_token_usage':{'total_input_tokens':10,'total_output_tokens':1},'harness_exception':{'exception_type':'UnexpectedModelBehavior','message':MSG}}
   p.write_text(json.dumps(row));before=p.read_bytes();(f/'post-task-cleanup.json').write_text('{"complete":true}')
   (f/'outcome-annotation.json').write_text(json.dumps({'status':'generation_failed','original_receipt_sha256':sha256(p)}))
   self.assertEqual(task_row(root,'243')['status'],'generation_failed');self.assertEqual(p.read_bytes(),before)
   p.write_text('{}')
   with self.assertRaises(RuntimeError):task_row(root,'243')
if __name__=='__main__':unittest.main()
