"""Analyze aggregate-only cluster discovery results; no corpus inference if incomplete."""
import argparse,json
from collections import Counter
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

MARKERS=('offer_help','inability','clarify_request','apology','final_q','explanation','source_request','constraint','politeness','revision')
INITIAL=('explanation','source_request','constraint','politeness','revision')
def rate(n,d):return n/d if d else None

def estimate(t,k):
    return {str(v):{'n':t[f'{k}|{v}|all'],'next':t[f'{k}|{v}|next'],'rate':rate(t[f'{k}|{v}|next'],t[f'{k}|{v}|all'])} for v in (0,1)}

def standardize(t,k,min_cell=10):
    # Pooled common-support cells; direct standardization with overlap weights.
    strata={tuple(x.split('|')[2:-1]) for x in t if x.startswith(k+'|') and len(x.split('|'))==6}
    good=[];n_total=sum(t[f'{k}|{v}|all'] for v in (0,1))
    for s in sorted(strata):
        key='|'.join(s)
        ns=[t[f'{k}|{v}|{key}|all'] for v in (0,1)]
        ys=[t[f'{k}|{v}|{key}|next'] for v in (0,1)]
        if min(ns)>=min_cell:good.append((ns,ys))
    total=sum(sum(ns) for ns,ys in good)
    if not total:return {'n_common':0,'coverage':0,'cells':0,'difference':None,'crude_common_difference':None}
    std=[sum(sum(ns)*ys[v]/ns[v] for ns,ys in good)/total for v in (0,1)]
    raw=[sum(ys[v] for ns,ys in good)/sum(ns[v] for ns,ys in good) for v in (0,1)]
    return {'n_common':total,'coverage':total/n_total,'cells':len(good),'difference':std[1]-std[0],
            'crude_common_difference':raw[1]-raw[0],'standardized_rates':std,
            'covariates':'observed model category and opening user/assistant word-count bins'}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--input',type=Path,default=Path('results/discovery_audit.json'))
    p.add_argument('--out',type=Path,default=Path('results/discovery_summary.json'))
    a=p.parse_args()
    v=json.loads(a.input.read_text()); rs=[r for r in v['results'] if 'error' not in r]
    if not rs:raise ValueError('No completed groups')
    counts=Counter();t=Counter();pairs=Counter();meta=Counter()
    for r in rs:
        counts.update(r['counts']);t.update(r['markers']);pairs.update(r['paired']);meta.update(r['metadata'])
    effects={}
    for k in MARKERS:
        e=estimate(t,k)
        e['difference']=e['1']['rate']-e['0']['rate'] if e['1']['rate'] is not None and e['0']['rate'] is not None else None
        e['standardized']=standardize(t,k)
        per=[]
        for r in rs:
            z=estimate(Counter(r['markers']),k)
            if min(z['0']['n'],z['1']['n'])>=10:
                per.append(z['1']['rate']-z['0']['rate'])
        e['groups_both_cells_at_least_10']=len(per);e['groups_positive']=sum(x>0 for x in per)
        effects[k]=e
    trans={}
    for k in INITIAL:
        z={(i,j):pairs[f'transition|{k}|{i}|{j}'] for i in (0,1) for j in (0,1)}
        n=sum(z.values())
        trans[k]={'n':n,'first_rate':rate(z[1,0]+z[1,1],n),'second_rate':rate(z[0,1]+z[1,1],n),'lost':z[1,0],'gained':z[0,1],'both':z[1,1]}
    responses={}
    for k in ('offer_help','inability','clarify_request','apology','final_q'):
        for z in ('explicit_negative','explicit_change','continuation_cue','explicit_praise'):
            stats={}
            for i in (0,1):
                n=sum(pairs[f'response|{k}|{i}|{z}|{j}'] for j in (0,1))
                yes=pairs[f'response|{k}|{i}|{z}|1']
                stats[str(i)]={'n':n,'yes':yes,'rate':rate(yes,n)}
            responses[f'{k}|{z}']=stats
    thirds={}
    for z in ('explicit_negative','explicit_change','continuation_cue','explicit_praise'):
        thirds[z]={str(i):{'n':pairs[f'second|{z}|{i}|all'],'third':pairs[f'second|{z}|{i}|third'],'rate':rate(pairs[f'second|{z}|{i}|third'],pairs[f'second|{z}|{i}|all'])} for i in (0,1)}
    for k in MARKERS:
        if sum(effects[k][str(i)]['n'] for i in (0,1))!=counts['eligible']:
            raise ValueError(f'Inconsistent marker denominator: {k}')
        if sum(effects[k][str(i)]['next'] for i in (0,1))!=counts['eligible_multi']:
            raise ValueError(f'Inconsistent continuation denominator: {k}')
    if any(x['n']!=counts['paired'] for x in trans.values()):
        raise ValueError('Paired denominator inconsistent')
    model_categories=sorted({k.split('|')[1] for k in meta if k.endswith('|valid')})
    if model_categories==['other']:
        for e in effects.values():
            e['standardized']['covariates']='opening user/assistant word-count bins only; versioned models collapsed into other'
    out={'observed_model_categories':model_categories,'complete':v['complete'],'groups':len(rs),'counts':dict(counts),'literal_markers':effects,'paired_turn_transitions':trans,
         'assistant_marker_and_next_user_marker_among_returners':responses,'second_user_marker_and_third_turn':thirds,
         'per_group':[{'shard':r['path'],'group':r['group'],'rows':r['rows'],'counts':r['counts'],
                       'continuation_rate':rate(r['counts'].get('multi',0),r['counts'].get('valid',0))} for r in rs],
         'limitations':'Unweighted observed row proportions (not corpus estimates), one group per shard, non-independent user/template clustering possible, no inferential p-values, literal markers unvalidated, continuation unobserved outside recorded exchange.'}
    a.out.write_text(json.dumps(out,indent=2)+'\n')
    root=a.out.parent
    fig,ax=plt.subplots(figsize=(9,4.5))
    labels=[str(int(r['path'].split('-')[1])+1) for r in rs]
    ys=[100*rate(r['counts'].get('multi',0),r['counts'].get('valid',0)) for r in rs]
    ax.bar(labels,ys,color='#38788b');ax.axhline(100*counts['multi']/counts['valid'],color='#c87941',ls='--',label='Pooled sample')
    ax.set(xlabel='Dataset shard (one sampled row group each)',ylabel='Multi-exchange records (%)',title=f'Continuation varies across sampled row groups (n={counts["valid"]:,})',ylim=(0,100))
    ax.legend(frameon=False);ax.spines[['top','right']].set_visible(False);fig.tight_layout();fig.savefig(root/'discovery_shard_variation.png',dpi=160);plt.close(fig)
    eligible=[k for k,e in effects.items() if min(e['0']['n'],e['1']['n'])>=20]
    if eligible:
        fig,ax=plt.subplots(figsize=(9,5))
        x=np.arange(len(eligible))
        for j,c in [(0,'#aebbc2'),(1,'#36758a')]:
            yy=[100*effects[k][str(j)]['rate'] for k in eligible]
            ax.barh(x+(j-.5)*.34,yy,height=.32,color=c,label='Marker present' if j else 'Marker absent')
        ax.set(yticks=x,yticklabels=[k.replace('_',' ') for k in eligible],xlabel='Recorded next user turn (%)',title='Literal text markers and recorded continuation')
        ax.invert_yaxis();ax.legend(frameon=False);ax.spines[['top','right']].set_visible(False)
        fig.tight_layout();fig.savefig(root/'discovery_marker_followup.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,4.8))
    x=np.arange(len(INITIAL))
    for j,k in [(0,'first_rate'),(1,'second_rate')]:
        ax.barh(x+(j-.5)*.34,[100*(trans[z][k] or 0) for z in INITIAL],height=.32,color=['#36758a','#c87941'][j],label=['First user message','Second user message'][j])
    ax.set(yticks=x,yticklabels=[k.replace('_',' ') for k in INITIAL],xlabel='Literal marker present (%)',title=f'Paired change among English-returning conversations (n={counts["paired"]:,})')
    ax.invert_yaxis();ax.legend(frameon=False);ax.spines[['top','right']].set_visible(False);fig.tight_layout();fig.savefig(root/'discovery_paired_markers.png',dpi=160);plt.close(fig)
    print(json.dumps({'groups':len(rs),'counts':dict(counts),'effects':{k:{'n1':e['1']['n'],'rate1':e['1']['rate'],'rate0':e['0']['rate'],'standardized':e['standardized'],'groups_positive':e['groups_positive'],'groups_eligible':e['groups_both_cells_at_least_10']} for k,e in effects.items()},'trans':trans},indent=2))
if __name__=='__main__':main()
