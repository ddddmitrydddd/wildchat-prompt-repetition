import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from replicate_template import summarize, select
from analyze_replication import fam_cells, marker_cells, pairing, sign_result, holm, standardize
from collections import Counter
from test_discovery_audit import row
class FreshReplicationTests(unittest.TestCase):
    def test_exclusion_and_recurrence(self):
        prefix='Please provide sources '+('a ' * 150)
        records=[row([prefix+str(i),'okay']) for i in range(5)]
        records += [row(['Please provide sources','okay','Give sources','yes'])]
        d=summarize(records)
        self.assertEqual(d['counts']['eligible'],6)
        f=fam_cells(Counter(d['families']),'250','5')
        self.assertEqual(f['large']['n'],5)
        self.assertEqual(f['short']['next'],1)
        m=marker_cells(Counter(d['markers']),'exclude_250_5','source_request')
        self.assertEqual(m['1']['n'],1)
        self.assertEqual(m['1']['next'],1)
        self.assertEqual(pairing(Counter(d['paired']),'exclude_250_5','source_request')['both'],1)
        self.assertNotIn(prefix,str(d))
    def test_independent_group_selection(self):
        s=[{'path':'a','row_group_rows':[1,100]}]
        self.assertEqual(select(s,{'a':1},1)[0][1],0)
    def test_sign_and_holm(self):
        r=sign_result([1]*6)
        self.assertEqual(r['one_sided_sign_p'],1/64)
        h={'a':r,'b':sign_result([-1]*6),'c':sign_result([1])}
        holm(h)
        self.assertEqual(h['a']['holm_p'],3/64)
        self.assertIsNone(h['c']['holm_p'])
    def test_standardization(self):
        m={}
        for v,n,y in [(0,10,2),(1,10,5)]:
            for suffix in ('all','gpt-4|short','gpt-4|short|medium'):
                m[f'all|source_request|{v}|{suffix}|n']=n
                m[f'all|source_request|{v}|{suffix}|next']=y
        for ans in (False,True):
            s=standardize([{'markers':m}],'all','source_request',ans)
            self.assertAlmostEqual(s['difference'],.3)
            self.assertEqual(s['coverage'],1)
