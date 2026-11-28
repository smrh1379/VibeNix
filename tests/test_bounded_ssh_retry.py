from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from bounded_ssh_retry import connect_bounded


class Fatal(Exception):
    pass


class SSHRetryTests(unittest.TestCase):
    def test_transient_failure_retries(self):
        connection=object()
        connect=Mock(side_effect=[OSError(),connection])
        sleep=Mock()
        self.assertIs(connect_bounded(connect,(OSError,),(Fatal,),sleep=sleep),connection)
        sleep.assert_called_once_with(1)

    def test_fatal_identity_or_auth_failure_never_retried(self):
        connect=Mock(side_effect=Fatal())
        sleep=Mock()
        with self.assertRaises(Fatal):
            connect_bounded(connect,(Exception,),(Fatal,),sleep=sleep)
        self.assertEqual(connect.call_count,1)
        sleep.assert_not_called()

    def test_retry_budget_is_finite(self):
        connect=Mock(side_effect=OSError())
        sleep=Mock()
        with self.assertRaises(OSError):
            connect_bounded(connect,(OSError,),(Fatal,),attempts=3,sleep=sleep)
        self.assertEqual(connect.call_count,3)
        self.assertEqual(sleep.call_count,2)


if __name__=='__main__':
    unittest.main()
