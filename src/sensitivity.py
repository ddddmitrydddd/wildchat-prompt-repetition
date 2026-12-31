"""Sensitivity checks on the exploratory sample; no row-level data or p-values."""
import argparse,json
from collections import Counter
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from analyze_discovery import MARKERS,estimate,standardize

def rd(t,k):
    e=estimate(t,k)
    return None if e['1']['rate'] is None or e['0']['rate'] is None else e['1']['rate']-e['0']['rate']

def check(rs,k):
    ts=[Counter(r['markers']) for r in rs]
    t=sum(ts,Counter())
    # Pooled estimand on entire observed sample. Leave-one-group check is descriptive.
    loo=[rd(t-g,k) for g in ts]
    gstats=[]
    for r,g in zip(rs,ts):
        e=estimate(g,k); n=e['0']['n']+e['1']['n']
        gstats.append({'shard':r['path'],'marker_n':e['1']['n'],'total_n':n,
                       'marker_prevalence':e['1']['n']/n if n else None,
                       'present':e['1'],'absent':e['0'],'difference':rd(g,k)})
    def within(by_length,min_cell):
        cells=[]
        for g in ts:
            keys={tuple(x.split('|')[2:-1]) for x in g if x.startswith(k+'|') and len(x.split('|'))==6} if by_length else {()}
            for s in keys:
                suffix='|'.join(s)+'|' if s else ''
                ns=[g[f'{k}|{v}|{suffix}all'] for v in (0,1)]
                ys=[g[f'{k}|{v}|{suffix}next'] for v in (0,1)]
                if min(ns)>=min_cell:cells.append((ns,ys))
        n=sum(sum(ns) for ns,ys in cells)
        if not n:return {'n':0,'coverage':0,'difference':None,'raw_common_difference':None,'cells':0}
        # Standardize to pooled common-support cell distribution.
        rates=[sum(sum(ns)*ys[v]/ns[v] for ns,ys in cells)/n for v in (0,1)]
        raw=[sum(ys[v] for ns,ys in cells)/sum(ns[v] for ns,ys in cells) for v in (0,1)]
        return {'n':n,'coverage':n/sum(t[f'{k}|{v}|all'] for v in (0,1)),
                'difference':rates[1]-rates[0],'raw_common_difference':raw[1]-raw[0],'cells':len(cells)}
    return {'pooled':rd(t,k),'length_only':standardize(t,k),
            'within_group':within(False,10),'within_group_and_length':within(True,5),
            'within_group_and_length_strict':within(True,10),
            'leave_one_group_out':loo,'group_stats':gstats}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--input',type=Path,default=Path('results/discovery_audit.json'))
    p.add_argument('--out',type=Path,default=Path('results/discovery_sensitivity.json'))
    a=p.parse_args();aud=json.loads(a.input.read_text())
    rs=[r for r in aud['results'] if 'error' not in r]
    res={k:check(rs,k) for k in MARKERS}
    a.out.write_text(json.dumps({'groups':len(rs),'complete':aud['complete'],'markers':res,
        'interpretation':'Observed sample contrasts. Standardized estimates use different common-support subsets; compare raw vs standardized on same subset. Length is a response characteristic, not necessarily confounder. No causal or inferential interpretation.'},indent=2)+'\n')
    ks=[k for k in MARKERS if res[k]['within_group']['coverage']>=.3 and res[k]['length_only']['coverage']>=.3]
    if ks:
        fig,ax=plt.subplots(figsize=(10,5.5))
        for y,k in enumerate(ks):
            d=res[k]
            vals=[d['pooled'],d['length_only']['difference'],d['within_group']['difference'],d['within_group_and_length']['difference']]
            for j,v in enumerate(vals):
                if v is not None:ax.scatter(100*v,y+(j-1.5)*.13,s=45,color=['#32383b','#3f87a4','#cf8b46','#8f609e'][j],label=['Pooled','Length bins','Within group','Within group + length'][j] if y==0 else None)
        ax.axvline(0,color='#999',lw=1)
        ax.set(yticks=range(len(ks)),yticklabels=[k.replace('_',' ') for k in ks],xlabel='Difference in continuation rate (percentage points)',title='Sensitivity of exploratory marker associations')
        ax.invert_yaxis();ax.legend(frameon=False,loc='best',fontsize=8);ax.spines[['top','right']].set_visible(False)
        fig.tight_layout();fig.savefig(a.out.parent/'discovery_sensitivity.png',dpi=170);plt.close(fig)
    print('groups',len(rs))
    for k,d in res.items():
        vals=[d['pooled'],d['length_only']['difference'],d['within_group']['difference'],d['within_group_and_length']['difference']]
        print(k,[None if x is None else round(100*x,2) for x in vals], 'coverage', round(d['within_group_and_length']['coverage'],2))
if __name__=='__main__':main()
