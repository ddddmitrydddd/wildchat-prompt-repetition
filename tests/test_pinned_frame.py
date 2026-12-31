import io
import struct
import unittest
from unittest.mock import patch
import pyarrow as pa
import pyarrow.parquet as pq
from src.pinned_frame import footer_length, locate, sample_rows, inspect_shard

class FrameTests(unittest.TestCase):
    def test_boundaries(self):
        shards = [{'rows':5,'row_group_rows':[2,3]}, {'rows':3,'row_group_rows':[1,2]}]
        self.assertEqual([locate(shards,i) for i in range(8)],[(0,0,0),(0,0,1),(0,1,0),(0,1,1),(0,1,2),(1,0,0),(1,1,0),(1,1,1)])
        with self.assertRaises(IndexError): locate(shards,8)
        self.assertEqual(sample_rows(shards,8,4), list(range(8)))
        self.assertEqual(sample_rows(shards,4,4),sample_rows(shards,4,4))
        self.assertEqual(len(set(sample_rows(shards,4,4))),4)

    def test_footer(self):
        self.assertEqual(footer_length(struct.pack('<I',20)+b'PAR1',100),20)
        for invalid in [b'bad', struct.pack('<I',100)+b'PAR1', struct.pack('<I',0)+b'PAR1']:
            with self.assertRaises(ValueError): footer_length(invalid,100)

    def test_metadata_only(self):
        sink = io.BytesIO()
        pq.write_table(pa.table({'content':['synthetic']*5,'turn':[1,2,3,4,5]}),sink,row_group_size=2)
        data = sink.getvalue()
        def fake(url,start,end,size):
            self.assertEqual(size,len(data))
            return data[start:end+1]
        with patch('src.pinned_frame.read_range',side_effect=fake) as reader:
            result = inspect_shard({'path':'dummy.parquet','size':len(data)},'synthetic')
        self.assertEqual(reader.call_count,2)
        self.assertEqual(result['rows'],5)
        self.assertEqual(result['row_group_rows'],[2,2,1])
        self.assertEqual(result['fields'],['content','turn'])
        self.assertNotIn('synthetic',str(result))

if __name__=='__main__': unittest.main()
