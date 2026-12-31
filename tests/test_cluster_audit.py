import io
import sys
from pathlib import Path
import random
import unittest
import pyarrow as pa
import pyarrow.parquet as pq
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from cluster_audit import group_choice, projected_intervals, aggregate

class ClusterTests(unittest.TestCase):
    def test_group(self):
        self.assertEqual(group_choice({'rows':1,'row_group_rows':[1]},random.Random(0)),0)
    def test_projection(self):
        sink=io.BytesIO()
        pq.write_table(pa.table({'conversation':['synthetic'], 'hashed_ip':['synthetic'], 'turn':[1]}),sink)
        m=pq.read_metadata(io.BytesIO(sink.getvalue()))
        spans=projected_intervals(m,0)
        ip=m.row_group(0).column(1)
        start=min(x for x in (ip.data_page_offset,ip.dictionary_page_offset) if x is not None)
        self.assertTrue(all(not a<=start<=b for a,b in spans))
    def test_weighted(self):
        shards=[{'rows':100},{'rows':300}]
        results=[{'rows':10,'counts':{'rows':10},'cross':{'0|all':10,'0|next':5}},
                 {'rows':10,'counts':{'rows':10},'cross':{'0|all':10,'0|next':10}}]
        r=aggregate(shards,results)
        self.assertEqual(r['weighted_estimated_counts']['rows'],400)
        self.assertAlmostEqual(r['weighted_question_marker']['0']['recorded_followup_rate'],.875)
