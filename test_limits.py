import tempfile,unittest
from unittest.mock import patch
from limits import research, Limit
from test_backend import sample,simulate
class TestLimits(unittest.TestCase):
    def test_quota(self):
        with tempfile.TemporaryDirectory() as d:
            config=dict(DATABASE_URL=d+'/test.db',DAILY_COMPANIES=1,EXA_API_KEY='x',GEMINI_API_KEY='y')
            def analyze(rows):
                return research(rows,config,lambda _:None)
            with patch('backend.run',return_value=[simulate()[0]]) as mock:
                for i in range(5):
                    self.assertTrue(analyze([sample()])[0]['Draft_pitch'])
                self.assertEqual(mock.call_count,1)
                with self.assertRaises(Limit):analyze([dict(sample(),SIREN='222222222')])
                with self.assertRaises(Limit):analyze([sample()]*6)
                self.assertEqual(mock.call_count,1)

    def test_candidate_review(self):
        import backend
        from limits import continue_review
        url='https://example.org/legal'
        with tempfile.TemporaryDirectory() as d:
            config=dict(DATABASE_URL=d+'/test.db',DAILY_COMPANIES=1,EXA_API_KEY='x',GEMINI_API_KEY='y')
            log=lambda _:None
            with patch('backend.search',side_effect=[[],[dict(url=url,text='Tours')]]),patch('backend.ai') as ai:
                rows=research([sample()],config,log)
                self.assertEqual(rows[0]['Candidates'][0]['url'],url)
                self.assertNotIn('Priority',rows[0])
                self.assertEqual(research([sample()],config,log),rows)
                ai.assert_not_called()
            with self.assertRaises(Limit):
                continue_review(rows,'123456789','https://other.example',config,log)
            with patch('backend.search',side_effect=[[dict(url=url,text='Select your dates')],[]]) as search,patch('backend.registry',return_value=('https://example.org',[])),patch('backend.ai',side_effect=[dict(index=0,quote='Select your dates',Service='Self-service',Observed='Choose dates',Proposed_MCP_use='Return dates'),dict(pitch='Try a calendar?')]):
                new=continue_review(rows,'123456789',url,config,log)
                self.assertEqual(new[0]['Match status'],'Confirmed by reviewer')
                self.assertEqual(new[0]['Draft_pitch'],'Try a calendar?')
                self.assertEqual(search.call_args_list[0].args[2],'example.org')
                self.assertEqual(continue_review(rows,'123456789',url,config,log),new)
                self.assertEqual(search.call_count,2)
            self.assertFalse(backend.candidate_sites([dict(url='javascript:alert(1)'),dict(url='https://host@other.org')]))
