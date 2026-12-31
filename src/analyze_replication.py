"""Aggregate fresh-group replication and predeclared directional checks."""
import argparse,json,math
from collections import Counter
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

KEYS=('politeness','constraint','source_request','evidence_wording','source_technical','explanation','revision','inability','final_q')
PAIR_KEYS=('politeness','constraint','source_request','evidence_wording','source_technical','explanation','revision')

def rate(y,n):return y/n if n else None
def csum(rs,key):return sum((Counter(r[key]) for r in rs),Counter())
def sign_result(diffs):
    vals=[v for v in diffs if v is not None and abs(v)>1e-12]
    n=len(vals); pos=sum(v>0 for v in vals)
    return {'qualifying_non_tie_groups':n,'positive_groups':pos,'negative_groups':n-pos,
            'one_sided_sign_p':sum(math.comb(n,j) for j in range(pos,n+1))/2**n if n>=6 else None}

def holm(tests):
    order=sorted(tests,key=lambda k:tests[k]['one_sided_sign_p'] if tests[k]['one_sided_sign_p'] is not None else 1)
    prev=0
    for i,k in enumerate(order):
        p=tests[k]['one_sided_sign_p']
        adj=min(1,max(prev,(len(order)-i)*(p if p is not None else 1)))
        tests[k]['holm_p']=adj if p is not None else None
        prev=adj

def fam_cells(t,k,threshold):
    return {z:{'n':t[f'{k}|{threshold}|{z}|n'],'next':t[f'{k}|{threshold}|{z}|next'],
               'rate':rate(t[f'{k}|{threshold}|{z}|next'],t[f'{k}|{threshold}|{z}|n'])} for z in ('short','large','other')}
def marker_cells(t,subset,k,suffix='all'):
    return {str(v):{'n':t[f'{subset}|{k}|{v}|{suffix}|n'],'next':t[f'{subset}|{k}|{v}|{suffix}|next'],
                    'rate':rate(t[f'{subset}|{k}|{v}|{suffix}|next'],t[f'{subset}|{k}|{v}|{suffix}|n'])} for v in (0,1)}
def contrast(c,min_n=1):
    return c['1']['rate']-c['0']['rate'] if min(c['1']['n'],c['0']['n'])>=min_n else None

def standardize(rs,subset,k,adjust_answer=False,min_n=5):
    # Group + model + user length, optionally assistant length. Pooled cell weighting.
    cells=[];total=0
    for r in rs:
        t=Counter(r['markers']);cc=marker_cells(t,subset,k);total+=sum(z['n'] for z in cc.values())
        size=7 if adjust_answer else 6
        keys={tuple(q.split('|')[3:-1]) for q in t if q.startswith(subset+'|'+k+'|') and len(q.split('|'))==size}
        for key in keys:
            c=marker_cells(t,subset,k,'|'.join(key))
            if min(z['n'] for z in c.values())>=min_n:cells.append(c)
    counts=[sum(c[str(v)]['n'] for c in cells) for v in (0,1)];n=sum(counts)
    if not n:return {'n':0,'coverage':0,'difference':None,'raw_common_difference':None}
    raw=[sum(c[str(v)]['next'] for c in cells)/counts[v] for v in (0,1)]
    rates=[sum(sum(q['n'] for q in c.values())*c[str(v)]['rate'] for c in cells)/n for v in (0,1)]
    return {'n':n,'coverage':n/total if total else None,'difference':rates[1]-rates[0],'raw_common_difference':raw[1]-raw[0],'cells':len(cells)}

def pairing(t,subset,k):
    z={(i,j):t[f'{subset}|{k}|{i}|{j}'] for i in (0,1) for j in (0,1)}
    n=sum(z.values());first=z[1,0]+z[1,1];second=z[0,1]+z[1,1]
    return {'n':n,'first':first,'second':second,'both':z[1,1],'expected':first*second/n if n else 0}

def main():
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,default=Path('results/replication_audit.json'));p.add_argument('--out',type=Path,default=Path('results/replication_summary.json'));a=p.parse_args()
    x=json.loads(a.input.read_text());rs=[r for r in x['results'] if 'error' not in r]
    if not rs:raise ValueError('No successful groups')
    cnt=csum(rs,'counts');f=csum(rs,'families');m=csum(rs,'markers');sem=csum(rs,'semantic')
    family={f'{k}|{h}':fam_cells(f,k,str(h)) for k in ('100','250','500','exact') for h in (2,5,10)}
    marker={}
    for subset in ('all','exclude_250_5','large_250_5'):
        for k in KEYS:
            c=marker_cells(m,subset,k)
            marker[f'{subset}|{k}']={'cells':c,'difference':contrast(c),
                'group_model_user_length':standardize(rs,subset,k),
                'group_model_user_answer_length':standardize(rs,subset,k,True)}
    pairs={}
    for subset in ('all','exclude_250_5','large_250_5'):
        for k in PAIR_KEYS:
            groups=[pairing(Counter(r['paired']),subset,k) for r in rs]
            combined={q:sum(z[q] for z in groups) for q in ('n','first','second','both','expected')}
            combined['enrichment']=combined['both']/combined['expected'] if combined['expected'] else None
            combined['per_group']=groups
            pairs[f'{subset}|{k}']=combined
    groups=[];d1=[];d2=[];d3=[]
    for r in rs:
        fc=fam_cells(Counter(r['families']),'250','5');mc=marker_cells(Counter(r['markers']),'exclude_250_5','source_request');pc=pairing(Counter(r['paired']),'exclude_250_5','source_request')
        v1=fc['other']['rate']-fc['large']['rate'] if min(fc['other']['n'],fc['large']['n'])>=10 else None
        v2=contrast(mc,10);v3=pc['both']-pc['expected'] if pc['n']>=20 and pc['expected']>=.5 else None
        d1.append(v1);d2.append(v2);d3.append(v3)
        groups.append({'path':r['path'],'group':r['group'],'family':fc,'source':mc,'source_pair':pc,'directional_differences':[v1,v2,v3]})
    tests={'large_prefix_lower_continuation':sign_result(d1),'source_higher_continuation_without_large':sign_result(d2),'source_recurrence_without_large':sign_result(d3)}
    holm(tests)
    out={'complete':x['complete'],'groups':len(rs),'counts':dict(cnt),'families':family,'markers':marker,'paired':pairs,'direction_checks':tests if x['complete'] else None,
         'per_group':groups,'semantic_overlap':dict(sem),'notes':'Sample contrasts; no causal or person-level inference. Full-sample sign tests only; assumptions in docs/replication_plan.md.'}
    a.out.write_text(json.dumps(out,indent=2)+'\n')
    # Charts based on actual aggregates. Prefix length and size thresholds distinguish the sensitivity.
    fig,ax=plt.subplots(figsize=(10,5))
    ids=[str(int(g['path'].split('-')[1])+1) for g in groups]
    for status,label,col in [('large','Family 5+','#b47e45'),('other','Other classified prefix','#38788b'),('short','Short, unclassified','#8a969c')]:
        y=[100*g['family'][status]['rate'] if g['family'][status]['rate'] is not None else float('nan') for g in groups]
        ax.plot(ids,y,marker='o',label=label,color=col)
    ax.set(xlabel='Fresh sampled row group by shard',ylabel='Recorded continuation (%)',title='Repeated-prefix diagnostic on disjoint row groups',ylim=(0,100))
    ax.legend(frameon=False);ax.spines[['top','right']].set_visible(False);fig.tight_layout();fig.savefig(a.out.parent/'replication_template_by_group.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,5));import numpy as np
    yy=np.arange(len(KEYS))
    for j,(subset,label,col) in enumerate([('all','All eligible','#b47e45'),('exclude_250_5','Exclude families 5+','#38788b')]):
        vals=[100*marker[f'{subset}|{k}']['difference'] if marker[f'{subset}|{k}']['difference'] is not None else float('nan') for k in KEYS]
        ax.barh(yy+(j-.5)*.34,vals,height=.3,label=label,color=col)
    ax.set(yticks=yy,yticklabels=[k.replace('_',' ') for k in KEYS],xlabel='Continuation difference (percentage points)',title='How literal-marker contrasts change after template exclusion')
    ax.axvline(0,color='#888',lw=1);ax.invert_yaxis();ax.legend(frameon=False);ax.spines[['top','right']].set_visible(False);fig.tight_layout();fig.savefig(a.out.parent/'replication_marker_sensitivity.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,4.8))
    y=np.arange(len(PAIR_KEYS))
    z=[pairs['exclude_250_5|'+k] for k in PAIR_KEYS]
    ax.barh(y-.17,[v['expected'] for v in z],height=.3,color='#b4bfc5',label='Within-group random pairing expectation')
    ax.barh(y+.17,[v['both'] for v in z],height=.3,color='#38788b',label='Observed same-conversation pairing')
    ax.set(yticks=y,yticklabels=[k.replace('_',' ') for k in PAIR_KEYS],xlabel='Number of pairs with marker both times',title='Language recurrence after excluding large prefix families')
    ax.invert_yaxis();ax.legend(frameon=False);ax.spines[['top','right']].set_visible(False);fig.tight_layout();fig.savefig(a.out.parent/'replication_recurrence.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,4.9))
    for key,label,col in [('100','100 chars','#8d9ba2'),('250','250 chars','#38788b'),('500','500 chars','#80689f'),('exact','Exact normalized prompt','#b47e45')]:
        diffs=[]
        for h in (2,5,10):
            q=family[f'{key}|{h}'];diffs.append(100*(q['large']['rate']-q['other']['rate']) if q['large']['rate'] is not None and q['other']['rate'] is not None else float('nan'))
        ax.plot(['2+','5+','10+'],diffs,marker='o',label=label,color=col)
    ax.set(xlabel='Minimum family size',ylabel='Large minus other continuation (percentage points)',title='Repeated-family association across matching definitions')
    ax.axhline(0,color='#888',lw=1);ax.legend(frameon=False);ax.spines[['top','right']].set_visible(False);fig.tight_layout();fig.savefig(a.out.parent/'replication_prefix_threshold.png',dpi=160);plt.close(fig)
    print(json.dumps({'complete':x['complete'],'groups':len(rs),'counts':dict(cnt),'family_250_5':family['250|5'],'tests':out['direction_checks'],
                      'selected_markers':{k:marker[k] for k in ('all|source_request','exclude_250_5|source_request','exclude_250_5|evidence_wording','all|constraint','exclude_250_5|constraint','all|politeness','exclude_250_5|politeness')},
                      'source_pair':{k:v for k,v in pairs['exclude_250_5|source_request'].items() if k!='per_group'}},indent=2))
if __name__=='__main__':main()
