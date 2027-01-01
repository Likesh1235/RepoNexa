import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from diagnose import advice, local_ai

class Diagnosis(unittest.TestCase):
    def test_rule_advice(self):
        self.assertIn('aborted',advice('Remote integration would delete local tracked files'))
        self.assertIn('Credentials',advice('Possible credential detected'))
    @patch('diagnose._call')
    def test_local_model_only(self, mock):
        mock.side_effect=[{'models':[{'name':'model:cloud'},{'name':'local:latest'}]},{'response':'Check your access.'}]
        model, result=local_ai('error'+' ghp_'+'a'*36)
        self.assertEqual(model,'local:latest')
        self.assertEqual(result,'Check your access.')
        payload=mock.call_args.args[1]
        self.assertNotIn('ghp_',payload['prompt'])
    @patch('diagnose._call')
    def test_no_cloud_fallback(self,mock):
        mock.return_value={'models':[{'name':'model:cloud'}]}
        with self.assertRaisesRegex(RuntimeError,'No downloaded'):
            local_ai('error')
        self.assertEqual(mock.call_count,1)
