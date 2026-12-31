"""Private screening sample for qualitative feasibility. No transcripts in public results."""
import argparse,random,json,re,hashlib,os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from urllib.error import HTTPError
from cluster_audit import fetch_group
from pilot import derive
from replicate_template import EVIDENCE,CODE

# Deliberately narrow lower-risk technical/educational material. This is NOT a PII guarantee.
TOPIC=re.compile(r'\b(?:python|javascript|sql|html|css|programming|algorithm|function|array|variable|code|equation|math|matrix|statistics|physics|grammar|translation|translate|sentence|definition|explain|citation|references?|sources?|evidence|proof)\b',re.I)
EXCLUDE=re.compile(r'@|https?://|www\.|\b\d{3}[- .]\d{2,4}[- .]\d{4}\b|\b\d{9,}\b|\b(?:password|api.key|secret key|token|street address|social security|my name|my address|my phone|my email|my wife|my husband|my daughter|my son|my child|my patient|diagnos\w*|medication|suicid\w*|self.harm|sex\w*|porn\w*|nude|rape|kill\w*|murder\w*|terror\w*|weapon\w*|bomb\w*|drug\w*|lyrics?|song|copyright|celebrity|jailbreak|ignore previous|act as dan|credit card|bank account|patient|medical|disease|cancer|therapy|trauma|politic\w*|religio\w*)\b',re.I)
# Reject capitalized multi-word proper nouns (imperfect; still require reviewer scrutiny).
NAME=re.compile(r'\b[A-Z][a-z]{2,}\s+[A-Z][a-z]{2,}\b')
def safe(s,limit):
    return isinstance(s,str) and 3<=len(s)<=limit and len(s.split())>=2 and not EXCLUDE.search(s) and not NAME.search(s)

def collect(records,seed):
    rng=random.Random(seed); pos=[]; neg=[]; paired=[];counts=Counter();obs=[]
    for r in records:
        counts['rows']+=1;d=derive(r)
        if not d['valid'] or not d['first_english'] or d['redacted'] or r['conversation'][1].get('language')!='English':continue
        c=r['conversation'];counts['eligible']+=1
        s=c[0]['content'];normalized=' '.join(s.lower().split());digest=hashlib.sha256(normalized[:250].encode()).digest() if len(normalized)>=250 else None
        obs.append((d,c,digest))
    freq=Counter(o[2] for o in obs if o[2] is not None)
    for d,c,digest in obs:
        if digest is not None and freq[digest]>=5:continue
        counts['nonlarge']+=1
        s=c[0]['content']
        if not TOPIC.search(s) or not safe(s,600):continue
        counts['screened_opening']+=1
        rec={'opening':s,'broad':d['first_source_request'],'narrow':int(bool(EVIDENCE.search(s))),'technical':int(bool(CODE.search(s)))}
        (pos if rec['broad'] else neg).append(rec)
        if d['turns']>=2 and d['second_english'] and safe(c[1]['content'],900) and safe(c[2]['content'],450):
            paired.append({'opening':s,'answer':c[1]['content'],'next':c[2]['content'],
                'first_constraint':d['first_constraint'],'second_constraint':d['second_constraint'],
                'first_source':d['first_source_request'],'second_source':d['second_source_request'],
                'second_revision':d['second_revision'],'second_correction':d['second_explicit_correction']})
    counts.update({'source_pos_pool':len(pos),'source_neg_pool':len(neg),'paired_pool':len(paired)})
    # Separate panels; marker statuses hidden from initial semantic reviewer.
    selected_source=rng.sample(pos,min(8,len(pos)))+rng.sample(neg,min(8,len(neg)))
    rng.shuffle(selected_source)
    selected_pairs=rng.sample(paired,min(8,len(paired)))
    return {'screen_counts':dict(counts),'source_panel':selected_source,'paired_panel':selected_pairs}

def main():
    p=argparse.ArgumentParser();p.add_argument('--frame',type=Path,default=Path('results/pinned_frame.json'));p.add_argument('--replication',type=Path,default=Path('results/replication_audit.json'));p.add_argument('--out',type=Path,default=Path('private/semantic_sample.json'));p.add_argument('--seed',type=int,default=2026122906);a=p.parse_args()
    f=json.loads(a.frame.read_text());rep=json.loads(a.replication.read_text()); old={r['path']:r['group'] for r in rep['planned']}
    # Four time-stratified choices from the already-observed replication sample, deterministic.
    rng=random.Random(a.seed);idx=[rng.choice(list(range(lo,hi))) for lo,hi in ((0,3),(3,7),(7,10),(10,14))]
    a.out.parent.mkdir(parents=True,exist_ok=True);os.chmod(a.out.parent,0o700)
    base={'seed':a.seed,'revision':f['revision'],'planned':[{'path':f['shards'][i]['path'],'group':old[f['shards'][i]['path']]} for i in idx],'status':'private screening material. Do not archive or quote.'}
    results={}
    if a.out.exists():
        v=json.loads(a.out.read_text())
        if any(v.get(k)!=w for k,w in base.items()):raise ValueError('Checkpoint mismatch')
        results={r['path']:r for r in v['results'] if 'error' not in r}
    def run(i):
        s=f['shards'][i];g=old[s['path']]
        try:return {'path':s['path'],**fetch_group(s,f['revision'],g,lambda rows:collect(rows,a.seed+i))}
        except HTTPError as e:return {'path':s['path'],'group':g,'error':'HTTPError','http_status':e.code}
        except Exception as e:return {'path':s['path'],'group':g,'error':type(e).__name__}
    def save():
        private=base|{'results':sorted(results.values(),key=lambda r:r['path'])}
        tmp=a.out.with_suffix('.tmp')
        fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
        with os.fdopen(fd,'w') as h:json.dump(private,h)
        os.replace(tmp,a.out)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for done in as_completed([pool.submit(run,i) for i in idx if f['shards'][i]['path'] not in results]):
            r=done.result();results[r['path']]=r;save()
            print(r['path'],r.get('screen_counts',r.get('error')),r.get('http_status',''),flush=True)
    save()
if __name__=='__main__':main()
