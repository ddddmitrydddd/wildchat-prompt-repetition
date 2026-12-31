"""Fresh non-overlapping row group per shard; template and recurrence sensitivity."""
import argparse, json, random, re, hashlib, threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.error import HTTPError
from cluster_audit import fetch_group
from pilot import derive
from discovery_audit import marks, ASSIST, INITIAL, model_family

# More specific wording, still not a semantic judgment.
EVIDENCE=re.compile(r"\b(?:cite (?:your|the|some|credible|reliable|academic|scientific) (?:sources?|references?|studies|research|papers)|cite (?:sources?|references?|studies|papers)|(?:provide|give|include|list|find|show|add) (?:me )?(?:(?:the|some|your|credible|reliable|academic|scientific|specific|actual|supporting|relevant|scholarly|peer.reviewed) ){0,3}(?:citations?|references?|sources?|evidence|research papers|studies)(?:\b)|(?:what|which) (?:are|is) (?:your|the) sources?\b|source for (?:this|that|your)\b|fact.check\b)",re.I)
CODE=re.compile(r"\b(?:source code|code source|open.source|source files?|source data|data source|reference variable|reference type|reference error|reference implementation|proof of concept|proofread)\b",re.I)
LENS=(100,250,500)
THRESHOLDS=(2,5,10)
KEYS=INITIAL+('evidence_wording','source_technical','final_q','inability')
STOP=threading.Event()

def select(shards,previous,seed):
    rng=random.Random(seed)
    out=[]
    for s in shards:
        excluded=previous.get(s['path'])
        allowed=[(i,n) for i,n in enumerate(s['row_group_rows']) if i!=excluded and n>0]
        i=rng.choices([i for i,n in allowed],weights=[n for i,n in allowed],k=1)[0]
        out.append((s,i))
    return out

def feat(text,d,prefix):
    x={k:d[prefix+k] for k in INITIAL}
    x['evidence_wording']=int(bool(EVIDENCE.search(text)))
    x['source_technical']=int(bool(CODE.search(text)))
    return x

def summarize(records):
    cnt=Counter(); obs=[]
    for r in records:
        cnt['rows']+=1; d=derive(r)
        if not d['valid']:continue
        cnt['valid']+=1; more=int(d['turns']>=2)
        cnt['valid_multi']+=more
        if not d['first_english'] or d['redacted'] or r['conversation'][1].get('language')!='English':continue
        c=r['conversation']; s=' '.join(c[0]['content'].lower().split())
        first=feat(c[0]['content'],d,'first_')
        first.update({'final_q':d['assistant_ends_question'],'inability':marks(c[1]['content'],ASSIST)['inability']})
        second=feat(c[2]['content'],d,'second_') if more and d['second_english'] else None
        obs.append({'hashes':{str(n):hashlib.sha256(s[:n].encode()).digest() if len(s)>=n else None for n in LENS}|{'exact':hashlib.sha256(s.encode()).digest()},
                    'first':first,'second':second,'model':model_family(d['model']),
                    'u':'short' if d['first_words']<25 else 'medium' if d['first_words']<100 else 'long',
                    'a':'short' if d['assistant_words']<100 else 'medium' if d['assistant_words']<300 else 'long',
                    'next':more,'month':d['month']})
    freqs={k:Counter(o['hashes'][k] for o in obs if o['hashes'][k] is not None) for k in (*map(str,LENS),'exact')}
    fam=Counter(); markers=Counter(); pair=Counter(); meta=Counter(); semantic=Counter()
    for o in obs:
        n=o['next'];cnt['eligible']+=1;cnt['eligible_multi']+=n;cnt['paired']+=int(o['second'] is not None)
        m=o['month'] if re.fullmatch(r'\d{4}-\d{2}',o['month']) else 'unknown'
        meta[(m,o['model'],'n')]+=1;meta[(m,o['model'],'next')]+=n
        size=freqs['250'][o['hashes']['250']] if o['hashes']['250'] is not None else 0
        for k,f in freqs.items():
            z=f[o['hashes'][k]] if o['hashes'][k] is not None else 0
            for threshold in THRESHOLDS:
                status='short' if z==0 else 'large' if z>=threshold else 'other'
                fam[(k,str(threshold),status,'n')]+=1;fam[(k,str(threshold),status,'next')]+=n
        subsets=['all']+(['exclude_250_5'] if size<5 else [])+(['large_250_5'] if size>=5 else [])
        for subset in subsets:
            for k,v in o['first'].items():
                for status in (('all',), (o['model'],o['u']), (o['model'],o['u'],o['a'])):
                    markers[(subset,k,str(v),*status,'n')]+=1
                    markers[(subset,k,str(v),*status,'next')]+=n
            # Explicit overlap between broad source marker, narrower evidence wording, and technical words.
            semantic[(subset,str(o['first']['source_request']),str(o['first']['evidence_wording']),str(o['first']['source_technical']),'n')]+=1
            semantic[(subset,str(o['first']['source_request']),str(o['first']['evidence_wording']),str(o['first']['source_technical']),'next')]+=n
            if o['second'] is not None:
                for k,v in o['second'].items():
                    pair[(subset,k,str(o['first'][k]),str(v))]+=1
    def enc(c):return {'|'.join(k):v for k,v in c.items()}
    return {'counts':dict(cnt),'families':enc(fam),'markers':enc(markers),'paired':enc(pair),'metadata':enc(meta),'semantic':enc(semantic),
            'largest_family_sizes':{k:sorted(f.values(),reverse=True)[:5] for k,f in freqs.items()}}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--frame',type=Path,default=Path('results/pinned_frame.json'));p.add_argument('--previous',type=Path,default=Path('results/discovery_audit.json'))
    p.add_argument('--out',type=Path,default=Path('results/replication_audit.json'));p.add_argument('--seed',type=int,default=2026122905);p.add_argument('--workers',type=int,default=4)
    a=p.parse_args();f=json.loads(a.frame.read_text());old=json.loads(a.previous.read_text())
    jobs=select(f['shards'],{r['path']:r['group'] for r in old['planned']},a.seed)
    base={'revision':f['revision'],'seed':a.seed,'design':'PPS row group per shard excluding discovery row group; fresh rows, not guaranteed unique people or templates',
          'planned':[{'path':s['path'],'group':i} for s,i in jobs]}
    results={}
    if a.out.exists():
        existing=json.loads(a.out.read_text())
        if any(existing.get(k)!=v for k,v in base.items()):raise ValueError('Checkpoint mismatch')
        results={r['path']:r for r in existing['results'] if 'error' not in r}
    def save():
        out=base|{'results':sorted(results.values(),key=lambda r:r['path']),'complete':len(results)==len(jobs) and all('error' not in r for r in results.values())}
        tmp=a.out.with_suffix('.tmp');tmp.write_text(json.dumps(out,indent=2)+'\n');tmp.replace(a.out)
    def run(s,g):
        if STOP.is_set():return {'path':s['path'],'group':g,'error':'rate_limit_stop'}
        try:return {'path':s['path'],**fetch_group(s,f['revision'],g,summarize)}
        except HTTPError as e:
            if e.code==429:STOP.set()
            return {'path':s['path'],'group':g,'error':'HTTPError','http_status':e.code}
        except Exception as e:return {'path':s['path'],'group':g,'error':type(e).__name__}
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for future in as_completed([pool.submit(run,s,g) for s,g in jobs if s['path'] not in results]):
            r=future.result();results[r['path']]=r;save();print(r['path'],r['group'],r.get('counts',r.get('error')),r.get('http_status',''),flush=True)
    save()
if __name__=='__main__':main()
