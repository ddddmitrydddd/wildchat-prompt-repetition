"""Build a pinned public Parquet row sampling frame without reading transcripts."""
import argparse
from bisect import bisect_right
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import random
import re
import struct
import urllib.request

import pyarrow
import pyarrow.parquet as pq

DATASET = 'allenai/WildChat-1M'
REVISION = 'f12f35c1a0a6084770f68fa40a6167d36b1984e1'
BASE = 'https://huggingface.co'
MAX_FOOTER = 16 * 1024 * 1024


def read_range(url, start, end, size):
    """Require exact partial response; never silently download entire shard."""
    if not 0 <= start <= end < size:
        raise ValueError('Invalid byte range')
    req = urllib.request.Request(url, headers={
        'Range': f'bytes={start}-{end}', 'Accept-Encoding': 'identity'})
    with urllib.request.urlopen(req, timeout=60) as response:
        if response.status != 206 or response.headers.get('Content-Range') != f'bytes {start}-{end}/{size}':
            raise RuntimeError('Server did not honor exact range')
        data = response.read(end-start+2)
    if len(data) != end-start+1:
        raise RuntimeError('Incomplete or oversized byte range')
    return data


def footer_length(tail, size):
    if len(tail) != 8 or tail[4:] != b'PAR1':
        raise ValueError('Invalid Parquet footer')
    n = struct.unpack('<I', tail[:4])[0]
    if not 0 < n <= min(size-12, MAX_FOOTER):
        raise ValueError('Unexpected footer length')
    return n


def inspect_shard(item, revision):
    path, size = item['path'], item['size']
    url = f'{BASE}/datasets/{DATASET}/resolve/{revision}/{path}'
    tail = read_range(url, size-8, size-1, size)
    n = footer_length(tail, size)
    footer = read_range(url, size-8-n, size-9, size)
    # Metadata parser only. Footer may contain text statistics: never log or persist it.
    metadata = pq.read_metadata(io.BytesIO(b'PAR1' + footer + tail))
    groups = [metadata.row_group(i).num_rows for i in range(metadata.num_row_groups)]
    if any(x <= 0 for x in groups) or sum(groups) != metadata.num_rows:
        raise ValueError('Inconsistent row group counts')
    return {'path': path, 'bytes': size, 'lfs_sha256': item.get('lfs', {}).get('oid'),
            'footer_sha256': hashlib.sha256(footer + tail).hexdigest(),
            'footer_bytes_fetched': n+8, 'rows': metadata.num_rows, 'row_group_rows': groups,
            'fields': list(metadata.schema.to_arrow_schema().names)}


def locate(shards, index):
    counts = []
    total = 0
    for s in shards:
        total += s['rows']
        counts.append(total)
    if not 0 <= index < total:
        raise IndexError(index)
    i = bisect_right(counts, index)
    local = index - (counts[i-1] if i else 0)
    residual = local
    for group, n in enumerate(shards[i]['row_group_rows']):
        if residual < n:
            return i, group, residual
        residual -= n
    raise ValueError('Invalid row group frame')


def sample_rows(shards, n, seed):
    """Uniform sample of row positions, not users or unique conversations."""
    total = sum(s['rows'] for s in shards)
    return sorted(random.Random(seed).sample(range(total), n))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--revision', default=REVISION)
    parser.add_argument('--seed', type=int, default=2026122901)
    parser.add_argument('--n', type=int, default=150)
    parser.add_argument('--out', type=Path, default=Path('results/pinned_frame.json'))
    a = parser.parse_args()
    if not re.fullmatch('[0-9a-f]{40}', a.revision):
        parser.error('Use a full immutable revision hash')
    url = f'{BASE}/api/datasets/{DATASET}/tree/{a.revision}/data'
    with urllib.request.urlopen(url, timeout=45) as response:
        items = json.load(response)
    items = sorted((x for x in items if re.fullmatch(r'data/train-\d+-of-\d+\.parquet', x['path'])), key=lambda x:x['path'])
    if not items:
        raise RuntimeError('No pinned training shards')
    denominators={int(x['path'].split('-of-')[1].split('.')[0]) for x in items}
    ordinals=[int(x['path'].split('-')[1]) for x in items]
    if denominators != {len(items)} or ordinals != list(range(len(items))):
        raise RuntimeError('Incomplete/noncontiguous shard manifest')
    with ThreadPoolExecutor(max_workers=3) as pool:
        shards = list(pool.map(lambda x:inspect_shard(x, a.revision), items))
    if any(s['fields'] != shards[0]['fields'] for s in shards):
        raise RuntimeError('Shard field names differ')
    # Record only the allocation, not row indices or text.
    positions = sample_rows(shards, a.n, a.seed)
    locations = [locate(shards, i) for i in positions]
    result = {'dataset': DATASET, 'revision': a.revision, 'python': __import__('sys').version.split()[0],
              'pyarrow': pyarrow.__version__, 'total_rows': sum(s['rows'] for s in shards),
              'total_shard_bytes': sum(s['bytes'] for s in shards),
              'footer_bytes_fetched': sum(s['footer_bytes_fetched'] for s in shards),
              'total_row_groups': sum(len(s['row_group_rows']) for s in shards),
              'fields': shards[0]['fields'], 'shards': shards,
              'discovery_sample_design': {'seed': a.seed, 'n': a.n,
                 'method': 'Uniform sample without replacement from global shard-ordered row positions',
                 'selected_row_groups': len(set((s,g) for s,g,_ in locations)),
                 'counts_by_shard': dict(sorted(Counter(shards[s]['path'] for s,_,_ in locations).items())),
                 'status': 'positions generated in memory; no transcripts fetched or annotated'}}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='shards'},indent=2))


if __name__ == '__main__':
    main()
