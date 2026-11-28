from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

WRAPPER=Path(__file__).resolve().parents[1]/'scripts/run_pinned_validator_task.py'


class ValidatorObservationTests(unittest.TestCase):
    def invoke(self,message):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            script=root/'validator.py'
            script.write_text('import subprocess,sys\ndef check_attrs_presence_bulk():\n print('+repr(message)+')\n return {"doCheck": False}\ndef main():\n check_attrs_presence_bulk()\n subprocess.run([sys.executable,"-c","pass"],capture_output=True,text=True,timeout=5)\n')
            logs=root/'logs'
            result=subprocess.run([sys.executable,'-I',str(WRAPPER),str(script),'--log-dir',str(logs)],capture_output=True,text=True)
            events=json.loads((logs/'subprocess-events.json').read_text()) if (logs/'subprocess-events.json').exists() else []
            attrs=json.loads((logs/'reference-attrs.json').read_text()) if (logs/'reference-attrs.json').exists() else None
            return result,events,attrs

    def test_empty_reference_attrs_are_valid_when_evaluation_succeeds(self):
        result,events,attrs=self.invoke('Reference inspection completed')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(attrs,{'doCheck':False})
        self.assertEqual(len(events),1)
        self.assertEqual(events[0]['returncode'],0)

    def test_eval_error_is_not_silent_exclusion(self):
        result,events,attrs=self.invoke('Nix eval failed when checking attrs presence for example')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('NOT a no-reference-tests exclusion',result.stderr)
        self.assertIsNone(attrs)

    def test_exception_message_is_not_silent_exclusion(self):
        result,_,attrs=self.invoke('Error checking attrs presence for example: timeout')
        self.assertNotEqual(result.returncode,0)
        self.assertIsNone(attrs)
