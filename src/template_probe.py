"""Diagnostic of template concentration in selected discovery groups; no text or hashes stored."""
import argparse,hashlib,json,re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from cluster_audit import fetch_group
from pilot import derive

def summarize(records):
    observations=[]
    for record in records:
        d=derive(record)
        if not d['valid'] or not d['first_english'] or d['redacted'] or record['conversation'][1].get('language')!='English':continue
        s=' '.join(record['conversation'][0]['content'].lower().split())
        # Exact normalization and fixed-prefix diagnostics, not identity or automation labels.
        exact=hashlib.sha256(s.encode()).digest()
        prefix=hashlib.sha256(s[:250].encode()).digest() if len(s)>=250 else None
        observations.append({'exact':exact,'prefix':prefix,'next':int(d['turns']>=2),
                             'politeness':d['first_politeness'],'constraint':d['first_constraint']})
    counts=Counter(); details={}
    for key in ('exact','prefix'):
        freqs=Counter(r[key] for r in observations if r[key] is not None)
        table=Counter()
        for r in observations:
            n=freqs[r[key]] if r[key] is not None else 0
            kind='short_unclassified' if n==0 else 'singleton' if n==1 else 'repeat_2_4' if n<5 else 'repeat_5_plus'
            for tag in ('politeness','constraint'):
                mark=r[tag]
                table[(kind,tag,str(mark),'n')]+=1
                table[(kind,tag,str(mark),'next')]+=r['next']
        details[key]={'distinct_keys':len(freqs),'largest_family_sizes':sorted(freqs.values(),reverse=True)[:5],
                      'rows_in_repeated_families':sum(n for n in freqs.values() if n>=2),
                      'rows_in_families_5_plus':sum(n for n in freqs.values() if n>=5),
                      'table':{'|'.join(k):v for k,v in table.items()}}
    counts['eligible']=len(observations)
    counts['multi']=sum(r['next'] for r in observations)
    counts['politeness']=sum(r['politeness'] for r in observations)
    counts['constraint']=sum(r['constraint'] for r in observations)
    counts['both_markers']=sum(r['politeness'] and r['constraint'] for r in observations)
    return {'counts':dict(counts),'families':details}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--frame',type=Path,default=Path('results/pinned_frame.json'))
    p.add_argument('--out',type=Path,default=Path('results/template_probe.json'))
    p.add_argument('--single',type=int,choices=(1,5),help='Run only one of two planned diagnostic groups')
    a=p.parse_args();frame=json.loads(a.frame.read_text())
    # Deliberately selected high-politeness group 5 and comparison group 1; not a probability sample.
    jobs=[(5,55),(1,43)]
    if a.single is not None:jobs=[j for j in jobs if j[0]==a.single]
    def run(job):
        i,g=job;s=frame['shards'][i]
        try:return {'path':s['path'],**fetch_group(s,frame['revision'],g,summarize)}
        except HTTPError as e:return {'path':s['path'],'group':g,'error':type(e).__name__,'http_status':e.code}
        except Exception as e:return {'path':s['path'],'group':g,'error':type(e).__name__}
    with ThreadPoolExecutor(max_workers=1) as pool:
        results=list(pool.map(run,jobs))
    a.out.write_text(json.dumps({'selection':'post-hoc diagnostic comparison; no prevalence inference','results':results},indent=2)+'\n')
    for r in results:
        print(r['path'],r.get('counts',r.get('error')),flush=True)
if __name__=='__main__':main()
