import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from pilot import blocks,derive,flags,words
def row(content,langs=None):
 langs=langs or ['English']*len(content)
 return {'model':'test','timestamp':'2023-01-01','language':'English','turn':len(content)//2,'redacted':False,
         'conversation':[{'role':'user' if i%2==0 else 'assistant','content':x,'language':langs[i]} for i,x in enumerate(content)]}
class AuditTests(unittest.TestCase):
 def test_sample_repeatable_and_nonoverlap(self):
  a=blocks(10000,30,50,13)
  self.assertEqual(a,blocks(10000,30,50,13))
  self.assertTrue(all(i*10000//30<=v and v+50<=(i+1)*10000//30 for i,v in enumerate(a)))
  self.assertTrue(all(y-x>=50 for x,y in zip(a,a[1:])))
 def test_valid_pair(self):
  v=derive(row(['Explain the idea please','Here is an idea.','Make it shorter','Sure.']))
  self.assertTrue(v['valid']);self.assertEqual(v['first_explanation'],1)
  self.assertEqual(v['second_revision'],1);self.assertEqual(v['second_words'],3)
 def test_single_exchange(self):
  v=derive(row(['Tell me a story','Want a story?']))
  self.assertTrue(v['valid']);self.assertEqual(v['assistant_ends_question'],1);self.assertNotIn('second_words',v)
 def test_empty_message(self):
  self.assertFalse(derive(row(['','Okay.']))['valid'])
 def test_roles_and_count(self):
  r=row(['Hello','Hi']);r['conversation'][1]['role']='user'
  self.assertFalse(derive(r)['valid'])
  r=row(['Hello','Hi']);r['turn']=3
  self.assertFalse(derive(r)['valid'])
 def test_language_at_turn_level(self):
  v=derive(row(['Hello','Bonjour','Merci','De rien'],['English','French','French','French']))
  self.assertTrue(v['first_english']);self.assertFalse(v['second_english'])
 def test_marker_is_literal(self):
  self.assertEqual(flags('No, I meant the other thing')['explicit_correction'],1)
  self.assertEqual(flags('You decide')['choice_handoff'],1)
  self.assertEqual(flags('The story includes please')['politeness'],1) # false positive for behavioral intent
  self.assertEqual(words('one, two!'),2)
if __name__=='__main__':unittest.main()
