"""Bounded exploratory sample: one PPS row group per shard, aggregate-only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import random
import tempfile
import numpy as np
import pyarrow.parquet as pq
from pinned_frame import BASE, DATASET, read_range, footer_length
from pilot import derive

COLS = ('conversation','turn','model','timestamp','language','redacted')
MAX_PROJECTED = 32 * 1024 * 1024

def group_choice(shard, rng):
    local = rng.randrange(shard['rows'])
    for group, size in enumerate(shard['row_group_rows']):
        if local < size:
            return group
        local -= size
    raise ValueError('Invalid group sizes')

def projected_intervals(metadata, group):
    rg = metadata.row_group(group)
    spans = []
    for i in range(rg.num_columns):
        c = rg.column(i)
        if c.path_in_schema.split('.')[0] not in COLS:
            continue
        offset = min(x for x in (c.dictionary_page_offset,c.data_page_offset) if x is not None and x > 0)
        spans.append((offset,offset+c.total_compressed_size-1))
    if not spans:
        raise ValueError('No projected columns')
    merged=[]
    for start,end in sorted(spans):
        if merged and start <= merged[-1][1]+1:
            merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
        else:
            merged.append((start,end))
    if sum(b-a+1 for a,b in merged)>MAX_PROJECTED:
        raise ValueError('Projection exceeds transfer cap')
    return merged

def fetch_group(shard, revision, group, summarize=None):
    size=shard['bytes']
    url=f'{BASE}/datasets/{DATASET}/resolve/{revision}/{shard["path"]}'
    tail=read_range(url,size-8,size-1,size)
    n=footer_length(tail,size)
    footer=read_range(url,size-8-n,size-9,size)
    if hashlib.sha256(footer+tail).hexdigest()!=shard['footer_sha256']:
        raise ValueError('Footer changed')
    metadata=pq.read_metadata(io.BytesIO(b'PAR1'+footer+tail))
    spans=projected_intervals(metadata,group)
    # Anonymous temporary sparse file. Only selected column chunks and metadata.
    with tempfile.TemporaryFile() as f:
        f.truncate(size)
        f.write(b'PAR1')
        f.seek(size-8-n);f.write(footer+tail)
        transferred=n+8
        for start,end in spans:
            data=read_range(url,start,end,size)
            f.seek(start);f.write(data);transferred+=len(data)
        f.flush()
        pf=pq.ParquetFile(f,pre_buffer=False,buffer_size=0)
        table=pf.read_row_group(group,columns=list(COLS),use_threads=False)
        if table.num_rows!=shard['row_group_rows'][group]:
            raise ValueError('Unexpected group size')
        if summarize is not None:
            return {"group":group,"rows":table.num_rows,"transferred_bytes":transferred,**summarize(table.to_pylist())}
        # No raw conversation strings or row-level features returned/persisted.
        counts=Counter()
        cross=Counter()
        for record in table.to_pylist():
            d=derive(record)
            counts['rows']+=1
            if not d['valid']:continue
            counts['valid']+=1
            counts['multi']+=int(d['turns']>=2)
            if not d['first_english'] or d['redacted']:continue
            counts['english_nonredacted']+=1
            # Simple observable response feature: final question mark, not inferred invitation.
            q=d['assistant_ends_question']
            cross[(q,'all')]+=1
            cross[(q,'next')]+=int(d['turns']>=2)
            # Stratify by opening user length and answer length using explicit fixed bins.
            u='short' if d['first_words']<25 else 'medium' if d['first_words']<100 else 'long'
            a='short' if d['assistant_words']<100 else 'medium' if d['assistant_words']<300 else 'long'
            cross[(q,u,a,'all')]+=1
            cross[(q,u,a,'next')]+=int(d['turns']>=2)
    return {'group':group,'rows':counts['rows'],'transferred_bytes':transferred,
            'counts':dict(counts),'cross':{'|'.join(map(str,k)):v for k,v in cross.items()}}

def aggregate(shards, results):
    # Each selected group is PPS within its shard; shard row count * group proportion.
    # Ratio estimates; no standard errors (one PSU per stratum).
    totals=Counter(); cross=Counter()
    for s,r in zip(shards,results,strict=True):
        w=s['rows']/r['rows']
        for k,v in r['counts'].items(): totals[k]+=w*v
        for k,v in r['cross'].items(): cross[k]+=w*v
    def rate(q,suffix=''):
        key=f'{q}|{suffix}' if suffix else f'{q}|'
        n=cross[key+'all']
        return cross[key+'next']/n if n else None
    return {'weighted_estimated_counts':dict(totals),
            'weighted_question_marker':{str(q):{'estimated_support':cross[f'{q}|all'],'recorded_followup_rate':rate(q)} for q in (0,1)},
            'weighted_strata':{f'{u}|{a}':{str(q):{'estimated_support':cross[f'{q}|{u}|{a}|all'],'recorded_followup_rate':rate(q,f'{u}|{a}|')} for q in (0,1)} for u in ('short','medium','long') for a in ('short','medium','long')}}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--frame',type=Path,default=Path('results/pinned_frame.json'))
    p.add_argument('--out',type=Path,default=Path('results/cluster_audit.json'))
    p.add_argument('--seed',type=int,default=2026122902)
    p.add_argument('--shards',type=int,default=14,help='Limit shards for engineering test; not corpus-weighted if incomplete')
    a=p.parse_args()
    frame=json.loads(a.frame.read_text())
    rng=random.Random(a.seed)
    shards=frame['shards'][:a.shards]
    groups=[group_choice(s,rng) for s in shards]
    results=[]
    def run(pair):
        s,g=pair
        try:
            r=fetch_group(s,frame['revision'],g)
            print(s['path'],g,r['rows'],r['transferred_bytes'],flush=True)
            return r
        except Exception as e:
            # No exception strings: they may contain signed URLs or metadata.
            print(s['path'],g,type(e).__name__,flush=True)
            return {'group':g,'error':type(e).__name__}
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(run,zip(shards,groups)))
    out={'seed':a.seed,'revision':frame['revision'],'design':'One PPS row group per shard, projected columns; descriptive, one PSU per shard',
         'shards_requested':len(shards),'results':[{'path':s['path'],**r} for s,r in zip(shards,results)],
         'complete':len(shards)==len(frame['shards']) and all('error' not in r for r in results)}
    if out['complete']:
        out['aggregate']=aggregate(shards,results)
    a.out.write_text(json.dumps(out,indent=2)+'\n')
    print('Completed:',sum('error' not in r for r in results),'/',len(results),flush=True)
if __name__=='__main__':main()
