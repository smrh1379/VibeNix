from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from wait_nix_cleanup import wait_for_idle


class Pending(RuntimeError):
    pass


class CleanupWaitTests(unittest.TestCase):
    def test_waits_only_for_recognized_cleanup(self):
        verify=Mock(side_effect=[Pending(),Pending(),{'safe':True}])
        sleep=Mock()
        result=wait_for_idle(verify,Pending,clock=lambda:0,sleep=sleep)
        self.assertEqual(result,{'safe':True})
        self.assertEqual(sleep.call_count,2)

    def test_identity_failure_is_not_retried(self):
        verify=Mock(side_effect=RuntimeError('UID collision'))
        sleep=Mock()
        with self.assertRaisesRegex(RuntimeError,'UID collision'):
            wait_for_idle(verify,Pending,sleep=sleep)
        sleep.assert_not_called()

    def test_wait_has_a_deadline(self):
        clock=Mock(side_effect=[0,181])
        with self.assertRaisesRegex(RuntimeError,'bounded wait'):
            wait_for_idle(Mock(side_effect=Pending()),Pending,clock=clock,sleep=Mock())


if __name__=='__main__':
    unittest.main()
