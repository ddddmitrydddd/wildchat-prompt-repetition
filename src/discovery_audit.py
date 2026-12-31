"""Open descriptive exploration of literal conversational actions. Aggregate outputs only."""
import argparse, json, random, re
from urllib.error import HTTPError
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from cluster_audit import group_choice, fetch_group
from pilot import derive, REGEX

# Narrow surface markers; not labels for emotions, satisfaction, skill, or intent.
PATS={
 'offer_help': r'\b(?:let me know if|feel free to ask|would you like (?:me to|more|some)|if you (?:have|need|want) (?:any|more|further)|can i help you with)\b',
 'inability': r"\b(?:i (?:cannot|can't|am unable to|don't have access to)|i am not able to|as an ai language model)\b",
 'clarify_request': r"\b(?:could you (?:clarify|provide more|specify|tell me more)|can you (?:clarify|provide more|specify|tell me more)|what (?:exactly|specifically) do you mean)\b",
 'apology': r"\b(?:i (?:am|'m) sorry|i apologize|my apologies)\b",
 'explicit_negative': r"\b(?:you (?:are|were) wrong|you misunderstood|that's (?:not what|wrong)|that is (?:not what|wrong)|you (?:didn't|did not) (?:follow|answer|include|understand)|not what i (?:asked|wanted|meant))\b",
 'continuation_cue': r"^(?:continue\b|go on\b|keep going\b|carry on\b|next\b)",
 'explicit_praise': r"^(?:thank(?:s| you)\b|great[!. ,]|perfect[!. ,]|excellent[!. ,])",
 'explicit_change': r"\b(?:instead of|change (?:it|this|that)|make (?:it|this|that)|rewrite|revise|rephrase|try again|redo)\b",
}
RX={k:re.compile(v,re.I) for k,v in PATS.items()}
ASSIST=('offer_help','inability','clarify_request','apology')
USER=('explicit_negative','continuation_cue','explicit_praise','explicit_change')
INITIAL=('explanation','source_request','constraint','politeness','revision')

def marks(s,keys):
    return {k:int(bool(RX[k].search(s.strip()))) for k in keys}

def model_family(name):
    if not isinstance(name,str):return 'other'
    if name=='gpt-3.5-turbo' or name.startswith('gpt-3.5-turbo-'):return 'gpt-3.5-turbo'
    if name=='gpt-4' or name.startswith('gpt-4-'):return 'gpt-4'
    return 'other'

def summarize(records, model_mode='legacy'):
    cnt=Counter(); tab=Counter(); pairs=Counter(); meta=Counter()
    for r in records:
        cnt['rows']+=1
        d=derive(r)
        if not d['valid']:continue
        cnt['valid']+=1
        more=d['turns']>=2
        cnt['multi']+=int(more)
        cnt['three_plus']+=int(d['turns']>=3)
        month=d['month'] if re.fullmatch(r'\d{4}-\d{2}',d['month']) else 'unknown'
        model=model_family(d['model']) if model_mode=='family' else d['model'] if d['model'] in ('gpt-3.5-turbo','gpt-4') else 'other'
        meta[(month,model,'valid')]+=1
        meta[(month,model,'multi')]+=int(more)
        if not d['first_english'] or d['redacted']:continue
        c=r['conversation']
        if c[1].get('language')!='English':continue
        cnt['eligible']+=1
        cnt['eligible_multi']+=int(more)
        u='short' if d['first_words']<25 else 'medium' if d['first_words']<100 else 'long'
        a='short' if d['assistant_words']<100 else 'medium' if d['assistant_words']<300 else 'long'
        am=marks(c[1]['content'],ASSIST)|{'final_q':d['assistant_ends_question']}
        um={k:d['first_'+k] for k in INITIAL}
        for k,v in (am|um).items():
            tab[(k,str(v),'all')]+=1
            tab[(k,str(v),'next')]+=int(more)
            tab[(k,str(v),model,u,a,'all')]+=1
            tab[(k,str(v),model,u,a,'next')]+=int(more)
        if not more or not d['second_english']:continue
        cnt['paired']+=1
        sm=marks(c[2]['content'],USER)|{k:d['second_'+k] for k in INITIAL}
        for k,v in sm.items():
            cnt['second_'+k]+=v
            pairs[('second',k,str(v),'all')]+=1
            pairs[('second',k,str(v),'third')]+=int(d['turns']>=3)
        for k in INITIAL:
            pairs[('transition',k,str(um[k]),str(sm[k]))]+=1
        for k,v in am.items():
            for z,w in sm.items():
                pairs[('response',k,str(v),z,str(w))]+=1
    def enc(x):return {'|'.join(k):v for k,v in x.items()}
    return {'counts':dict(cnt),'markers':enc(tab),'paired':enc(pairs),'metadata':enc(meta)}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--frame',type=Path,default=Path('results/pinned_frame.json'))
    p.add_argument('--out',type=Path,default=Path('results/discovery_audit.json'))
    p.add_argument('--seed',type=int,default=2026122903)
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--model-mode',choices=('legacy','family'),default='legacy',help='Use family for fresh runs; legacy reproduces original audit')
    a=p.parse_args()
    frame=json.loads(a.frame.read_text()); shards=frame['shards']; rng=random.Random(a.seed)
    jobs=[(s,group_choice(s,rng)) for s in shards]
    base={'seed':a.seed,'revision':frame['revision'],'design':'one PPS group per shard; development only','planned':[{ 'path':s['path'],'group':g} for s,g in jobs]}
    if a.model_mode!='legacy':base['model_mode']=a.model_mode
    results={}
    if a.out.exists():
        old=json.loads(a.out.read_text())
        if old.get('model_mode','legacy')!=a.model_mode or any(old.get(k)!=base[k] for k in base):raise ValueError('Checkpoint design mismatch')
        results={r['path']:r for r in old['results'] if 'error' not in r}
    def save():
        v=base|{'results':sorted(results.values(),key=lambda r:r['path']),'complete':len(results)==len(jobs) and all('error' not in r for r in results.values())}
        tmp=a.out.with_suffix('.tmp');tmp.write_text(json.dumps(v,indent=2)+'\n');tmp.replace(a.out)
    def run(s,g):
        try: return {'path':s['path'],**fetch_group(s,frame['revision'],g,lambda records:summarize(records,a.model_mode))}
        except HTTPError as e:return {'path':s['path'],'group':g,'error':type(e).__name__,'http_status':e.code}
        except Exception as e:return {'path':s['path'],'group':g,'error':type(e).__name__}
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        futures=[pool.submit(run,s,g) for s,g in jobs if s['path'] not in results]
        for f in as_completed(futures):
            r=f.result();results[r['path']]=r;save()
            print(r['path'],r['group'],r.get('counts',r.get('error')),flush=True)
    save()
    print('done',sum('error' not in r for r in results.values()),'/',len(jobs),flush=True)
if __name__=='__main__':main()
