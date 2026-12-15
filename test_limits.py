import tempfile,unittest
from unittest.mock import patch
from limits import research, Limit
from test_backend import sample,simulate
class TestLimits(unittest.TestCase):
    def test_quota(self):
        with tempfile.TemporaryDirectory() as d:
            config=dict(VISITOR_SALT='test',DATABASE_URL=d+'/test.db',DAILY_COMPANIES=1,EXA_API_KEY='x',OPENAI_API_KEY='y')
            def analyze(rows,visitor='one'):
                return research(rows,visitor,config,lambda _:None)
            with patch('backend.run',return_value=[simulate()[0]]) as mock:
                for i in range(3):
                    self.assertTrue(analyze([sample()])[0]['Draft_pitch'])
                self.assertEqual(mock.call_count,1)
                with self.assertRaises(Limit):analyze([sample()])
                with self.assertRaises(Limit):analyze([dict(sample(),SIREN='222222222')],'two')
                with self.assertRaises(Limit):analyze([sample()]*6,'three')
                self.assertEqual(mock.call_count,1)
