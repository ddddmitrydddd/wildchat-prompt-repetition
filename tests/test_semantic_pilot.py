import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from semantic_sample import collect,safe
from semantic_review import ordered,scrub
from test_discovery_audit import row
class SemanticTests(unittest.TestCase):
    def test_filter(self):
        self.assertFalse(safe('My email is x@example.com',600))
        self.assertTrue(safe('Can you explain this equation?',600))
        self.assertNotIn('1234567890123456789012',scrub('1234567890123456789012'))
    def test_sample(self):
        records=[row(['Please cite sources for this claim','I can outline evidence.','Please explain the sources','Okay']),
                 row(['Explain the equation','A concise solution.','How does the equation work?','Okay'])]
        r=collect(records,1)
        self.assertEqual(r['screen_counts']['screened_opening'],2)
        self.assertEqual(r['screen_counts']['source_pos_pool'],1)
        self.assertEqual(r['screen_counts']['source_neg_pool'],1)
        self.assertEqual(len(r['paired_panel']),2)
        v={'seed':1,'results':[r]}
        self.assertEqual(len(ordered(v,'source')),2)
