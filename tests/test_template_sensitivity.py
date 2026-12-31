import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from template_probe import summarize
from sensitivity import check
from test_discovery_audit import row
class Tests(unittest.TestCase):
    def test_duplicate_diagnostics(self):
        a='Please do this '+('some words '*30)
        b='Different instruction'
        x=summarize([row([a,'yes']),row([a,'yes','thanks','okay']),row([b,'yes'])])
        self.assertEqual(x['counts']['eligible'],3)
        self.assertEqual(x['families']['exact']['rows_in_repeated_families'],2)
        self.assertEqual(x['families']['prefix']['largest_family_sizes'],[2])
        self.assertNotIn(a,str(x))
    def test_group_contrast(self):
        # Simpson reversal: group baseline composition differs.
        def group(a,b,c,d):
            return {'path':'dummy','markers':{'inability|0|all':a,'inability|0|next':b,
                                               'inability|1|all':c,'inability|1|next':d}}
        x=check([group(10,9,100,80),group(100,20,10,1)],'inability')
        self.assertGreater(x['pooled'],0)
        self.assertLess(x['within_group']['difference'],0)

class EnrichmentTests(unittest.TestCase):
    def test_random_pair_expectation(self):
        from paired_enrichment import calc
        r={'path':'x','paired':{'transition|constraint|0|0':60,'transition|constraint|0|1':10,
                               'transition|constraint|1|0':10,'transition|constraint|1|1':20}}
        x=calc([r],'constraint')
        self.assertEqual(x['n'],100)
        self.assertEqual(x['expected_both_within_group'],9)
        self.assertAlmostEqual(x['enrichment'],20/9)
