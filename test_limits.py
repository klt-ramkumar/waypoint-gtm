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

    def test_publisher(self):
        from backend import publisher_site
        text="Mentions légales. Éditeur du site : Example Tours, SIREN 123 456 789"
        url="https://example.org/legal"
        def match(body=text,link=url):
            return publisher_site(sample(),[dict(url=link,text=body)])
        self.assertEqual(match(),url)
        for bad in [text.replace('789','7890'),text.replace('Example','Other'),text.replace('SIREN','Hébergeur SIREN'),text.replace('Éditeur du site','Client')]:
            self.assertIsNone(match(bad))
        for bad in ['https://www.pappers.fr/legal','javascript:alert(1)','https://host@other.org']:
            self.assertIsNone(match(link=bad))
        self.assertIsNone(publisher_site(sample(),[dict(url=u,text=text) for u in [url,'https://other.com']]))
    
    @patch('backend.time.sleep')
    def test_live_replacement(self,sleep):
        from limits import full_research
        from test_backend import SelectionTests
        record=SelectionTests().record
        first=record(100000001,False)
        second=dict(record(123456789,False),nom_complet='Example Tours')
        page={'results':[record(100000000,True),first,first,second]}
        config=dict(DAILY_COMPANIES=2,EXA_API_KEY='x',GEMINI_API_KEY='y')
        with tempfile.TemporaryDirectory() as d,patch('backend.api',return_value=page),patch('backend.search',side_effect=[[],[],[dict(url='https://example.org/legal',text='Mentions légales. Éditeur : Example Tours SAS, RCS Nice 123456789')],[dict(url='https://example.org/book',text='Select your dates')],[]]) as search,patch('backend.registry',return_value=('https://example.org',[])),patch('backend.ai',side_effect=[dict(index=0,quote='Select your dates',Service='Self-service',Observed='Choose dates',Proposed_MCP_use='Return dates'),dict(pitch='Try a calendar?')]):
            config['DATABASE_URL']=d+'/test.db'
            for _ in range(2):
                stats={}
                rows=full_research(1,'79.12Z',config,lambda _:None,stats)
                self.assertEqual(rows[0]['SIREN'],'123456789')
                self.assertEqual(rows[0]['Draft_pitch'],'Try a calendar?')
                self.assertEqual(stats['skipped'],1)
                self.assertEqual(stats['blocked'],1)
                self.assertEqual(search.call_count,5)

    @patch('backend.time.sleep')
    def test_stop(self,sleep):
        from limits import full_research
        from test_backend import SelectionTests
        page={'results':[SelectionTests().record(100000000+i,False) for i in range(10)]}
        for cap,count in [(2,2),(10,4)]:
            with tempfile.TemporaryDirectory() as d,patch('backend.api',return_value=page),patch('backend.search',return_value=[]) as search:
                stats={}
                config=dict(DAILY_COMPANIES=cap,EXA_API_KEY='x',GEMINI_API_KEY='y',DATABASE_URL=d+'/test.db')
                self.assertEqual(full_research(1,'79.12Z',config,lambda _:None,stats),[])
                self.assertEqual(stats['skipped'],count)
                self.assertTrue(stats['stop'])
                self.assertEqual(search.call_count,2*count)
