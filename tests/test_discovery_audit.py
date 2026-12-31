import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from discovery_audit import summarize, model_family
def row(msgs):
    return {'conversation':[{'role':('user' if i%2==0 else 'assistant'),'content':x,'language':'English'} for i,x in enumerate(msgs)],
            'turn':len(msgs)//2,'model':'gpt-4','timestamp':'2024-01-01','redacted':False}
class TestDiscovery(unittest.TestCase):
    def test_model_family(self):
        self.assertEqual(model_family("gpt-4-1106-preview"),"gpt-4")
        self.assertEqual(model_family("gpt-3.5-turbo-0613"),"gpt-3.5-turbo")
        self.assertEqual(model_family("gpt-4o"),"other")
    def test_denom(self):
        r=summarize([row(['Explain this','I cannot answer. Let me know if you want more.','Continue','Okay']),
                     row(['Explain that','Answer.'])])
        self.assertEqual(r['counts']['eligible'],2)
        self.assertEqual(r['counts']['paired'],1)
        self.assertEqual(r['markers']['inability|1|next'],1)
        self.assertEqual(r['markers']['inability|0|next'],0)
        self.assertEqual(r['paired']['response|inability|1|continuation_cue|1'],1)
        self.assertNotIn('Explain this',str(r))
    def test_invalid_excluded(self):
        r=summarize([row(['','a'])])
        self.assertEqual(r['counts']['rows'],1)
        self.assertNotIn('valid',r['counts'])
