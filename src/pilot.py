"""Privacy-minimizing descriptive pilot. No transcript or identifier is written."""
import argparse, concurrent.futures, json, random, re, time, urllib.parse, urllib.request, urllib.error, threading
from pathlib import Path
from collections import Counter
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

DATASET='allenai/WildChat-1M'
BASE='https://datasets-server.huggingface.co/'
API='https://huggingface.co/api/datasets/'+DATASET
PARAMS={'dataset':DATASET,'config':'default','split':'train'}
RATE_LIMITED=threading.Event()
PATTERNS={
 'explanation':r'\b(?:explain|why|how does|how do|teach me|step.by.step|walk me through)\b',
 'source_request':r'\b(?:cite|citations?|sources?|references?|evidence|verify|fact.check|proof)\b',
 'revision':r'\b(?:rewrite|revise|rephrase|change it|make it|try again|redo|modify|shorter|longer)\b',
 'explicit_correction':r'^(?:no[,.! ]|actually[,. ]|that(?: is|\x27s) (?:wrong|not)|you (?:misunderstood|are wrong|made a mistake)|incorrect[,.! ])',
 'choice_handoff':r'\b(?:choose for me|decide for me|you (?:choose|decide|pick)|pick (?:one|for me)|your choice|up to you)\b',
 'acknowledgment':r'^(?:thanks\b|thank you\b|great[!. ,]|perfect[!. ,]|okay[!. ,]|ok[!. ,])',
 'constraint':r'\b(?:must|do not|don\x27t|only|without|at least|at most|no more than|less than|instead of)\b',
 'politeness':r'\b(?:please|thank you|thanks)\b',
}
REGEX={k:re.compile(v,re.I) for k,v in PATTERNS.items()}
def get(url):
 for i in range(3):
  if RATE_LIMITED.is_set():raise RuntimeError('Viewer rate limit; stop requests and use pinned Parquet')
  try:
   with urllib.request.urlopen(url,timeout=45) as r:
    return json.load(r)
  except urllib.error.HTTPError as e:
   if e.code==429:
    RATE_LIMITED.set();raise
   if i==2 or 400<=e.code<500:raise
   time.sleep(1+i)
  except Exception:
   if i==2: raise
   time.sleep(1+i)
def endpoint(name,**kwargs):
 return get(BASE+name+'?'+urllib.parse.urlencode(PARAMS|kwargs))
def blocks(n,k,width,seed):
 rng=random.Random(seed)
 # Random complete block from each equal-sized row stratum. Nonoverlapping.
 return [rng.randint(i*n//k,(i+1)*n//k-width) for i in range(k)]
def flags(s): return {k:int(bool(p.search(s.strip()))) for k,p in REGEX.items()}
def words(s): return len(re.findall(r"\b\w+\b",s))
def derive(r):
 c=r.get('conversation'); result={'model':r.get('model'),'month':str(r.get('timestamp',''))[:7],
    'language':r.get('language'),'turns':r.get('turn'),'redacted':bool(r.get('redacted')),
    'valid':False}
 if not isinstance(c,list) or not c or len(c)%2: return result
 if any(not isinstance(x,dict) or x.get('role')!=('user' if i%2==0 else 'assistant') or not isinstance(x.get('content'),str) for i,x in enumerate(c)):return result
 if r.get('turn')!=len(c)//2:return result
 if any(not x['content'].strip() for x in c):return result
 result['valid']=True
 result['all_english']=all(x.get('language')=='English' for x in c)
 result['first_english']=c[0].get('language')=='English'
 result['first_words']=words(c[0]['content'])
 result['assistant_words']=words(c[1]['content'])
 result['assistant_ends_question']=int(c[1]['content'].rstrip().endswith('?'))
 result.update({'first_'+k:v for k,v in flags(c[0]['content']).items()})
 if len(c)>=4:
  result['second_english']=c[2].get('language')=='English'
  result['second_words']=words(c[2]['content'])
  result.update({'second_'+k:v for k,v in flags(c[2]['content']).items()})
 return result
def main():
 p=argparse.ArgumentParser();p.add_argument('--blocks',type=int,default=30);p.add_argument('--width',type=int,default=50);p.add_argument('--seed',type=int,default=20261228);p.add_argument('--out',type=Path,default=Path('results'));a=p.parse_args()
 if not 1<=a.width<=100 or a.blocks<1: p.error('width must be 1-100, blocks positive')
 a.out.mkdir(parents=True,exist_ok=True)
 sha=get(API).get('sha'); version=endpoint('size')['size']['splits'][0]; n=version['num_rows']
 offsets=blocks(n,a.blocks,a.width,a.seed); failures=[]; records=[]; seen=set(); duplicates=0; trunc=0; complete=0
 def fetch(offset):return endpoint('rows',offset=offset,length=a.width)
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  futures={o:pool.submit(fetch,o) for o in offsets}
  for offset,f in futures.items():
   try:
    d=f.result()
    if d.get('num_rows_total')!=n or len(d['rows'])!=a.width: raise ValueError('Unexpected dataset size or page length')
    if [x['row_idx'] for x in d['rows']]!=list(range(offset,offset+a.width)):raise ValueError('Unexpected offsets')
   except Exception as e:
    failures.append({'offset':offset,'error':type(e).__name__}); continue
   complete+=1
   for item in d['rows']:
    r=item['row']
    if 'conversation' in (item.get('truncated_cells') or []):trunc+=1;continue
    h=r.get('conversation_hash')
    if h and h in seen:duplicates+=1;continue
    if h:seen.add(h)
    v=derive(r);v['block']=offset;records.append(v)
 print(f'Pages {complete}/{len(offsets)}; rows {len(records)}',flush=True)
 if RATE_LIMITED.is_set():
  (a.out/'incomplete_run.json').write_text(json.dumps({'offsets':offsets,'pages_complete':complete,'failures':failures,'reason':'HTTP 429; stopped, no result claimed'},indent=2)+'\n')
  raise RuntimeError('HTTP 429, audit incomplete; stop and use pinned Parquet')
 if sha!=get(API).get('sha'):raise RuntimeError('Dataset revision changed during audit')
 if not records:raise RuntimeError('No records processed')
 df=pd.DataFrame(records); valid=df[df.valid].copy()
 if valid.empty:raise RuntimeError('No valid rows')
 english=valid[(valid.first_english==True)&(~valid.redacted)].copy()
 multi=english[(english.turns>=2)&(english.second_english==True)].copy()
 def describe(x):return {'n':len(x),'median':float(x.median()) if len(x) else None,'q25':float(x.quantile(.25)) if len(x) else None,'q75':float(x.quantile(.75)) if len(x) else None}
 summary={'dataset':DATASET,'repository_sha_before_after':sha,'dataset_rows':n,'dataset_parquet_bytes':version['num_bytes_parquet_files'],'seed':a.seed,'offsets':offsets,'width':a.width,'pages_complete':complete,'failures':failures,'truncated_conversations':trunc,'sample_duplicate_hashes':duplicates,'retained_rows':len(df),'valid_rows':len(valid),'first_english_nonredacted':len(english),'matched_english_first_second_nonredacted':len(multi),'valid_multi_turn':int((valid.turns>=2).sum()),'turns':describe(valid.turns),'first_user_words':describe(english.first_words),'second_user_words':describe(multi.second_words),'paired_first_words':describe(multi.first_words),'language_counts':valid.language.value_counts().to_dict(),'model_counts':valid.model.value_counts().to_dict(),'month_counts':valid.month.value_counts().sort_index().to_dict()}
 if len(multi):
  summary['paired_second_shorter_count']=int((multi.second_words<multi.first_words).sum())
  summary['paired_second_longer_count']=int((multi.second_words>multi.first_words).sum())
  summary['paired_equal_count']=int((multi.second_words==multi.first_words).sum())
 summary['markers']={k:{'first_all_count':int(english['first_'+k].sum()),'first_paired_count':int(multi['first_'+k].sum()),'second_paired_count':int(multi['second_'+k].sum())} for k in PATTERNS}
 summary['question_marker']={str(int(q)):{'n':len(g),'next_turn':int((g.turns>=2).sum())} for q,g in english.groupby('assistant_ends_question')}
 (a.out/'pilot_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
 # Only aggregated tables are written. No rows, texts, IPs or identifiers.
 turnbins=pd.cut(valid.turns,[0,1,2,3,5,10,float('inf')],labels=['1','2','3','4–5','6–10','11+']).value_counts().sort_index()
 turnbins.rename('conversations').rename_axis('exchanges').to_csv(a.out/'turn_counts.csv')
 fig,ax=plt.subplots(figsize=(8,4.3)); bars=ax.bar(turnbins.index,turnbins.values,color='#39758b')
 ax.bar_label(bars,padding=3);ax.set(title=f'Conversation depth in the exploratory sample (n={len(valid):,})',xlabel='User–assistant exchanges',ylabel='Conversations');ax.spines[['top','right']].set_visible(False);fig.tight_layout();fig.savefig(a.out/'conversation_depth.png',dpi=160);plt.close(fig)
 if len(multi):
  items=list(PATTERNS);m=summary['markers'];x=range(len(items))
  fig,ax=plt.subplots(figsize=(9,5.2));ax.barh([i+.18 for i in x],[100*m[k]['first_paired_count']/len(multi) for k in items],height=.34,label='First user message',color='#39758b');ax.barh([i-.18 for i in x],[100*m[k]['second_paired_count']/len(multi) for k in items],height=.34,label='Second user message',color='#d38c4b');ax.set_yticks(list(x),[k.replace('_',' ') for k in items]);ax.invert_yaxis();ax.set(xlabel='% of paired conversations with literal marker',title=f'Unvalidated language markers (paired n={len(multi):,})');ax.legend();ax.spines[['top','right']].set_visible(False);fig.tight_layout();fig.savefig(a.out/'marker_comparison.png',dpi=160);plt.close(fig)
 print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
