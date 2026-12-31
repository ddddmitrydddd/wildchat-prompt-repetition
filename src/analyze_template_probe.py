"""Selected-group diagnostic; repeated prefixes are not verified automated workflows."""
import json
from pathlib import Path
from collections import Counter
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def main():
    root=Path('results');r=json.loads((root/'template_probe_high.json').read_text())['results'][0]
    if 'error' in r:raise ValueError('Probe failed')
    t=Counter(r['families']['prefix']['table'])
    types=('short_unclassified','singleton','repeat_2_4','repeat_5_plus')
    def calc(k,keep):
        return {str(m):{'n':sum(t[f'{g}|{k}|{m}|n'] for g in keep),'next':sum(t[f'{g}|{k}|{m}|next'] for g in keep)} for m in (0,1)}
    stats={}
    for k in ('politeness','constraint'):
        for name,keep in [('all',types),('exclude_5_plus',types[:3])]:
            z=calc(k,keep)
            rates=[z[str(m)]['next']/z[str(m)]['n'] for m in (0,1)]
            stats[f'{k}|{name}']={'cells':z,'rates':rates,'difference':rates[1]-rates[0]}
    groups=[]
    for g in types:
        v=calc('politeness',[g]);n=sum(x['n'] for x in v.values());nxt=sum(x['next'] for x in v.values())
        groups.append({'group':g,'n':n,'next':nxt,'rate':nxt/n if n else None})
    x={'selection': 'post-hoc August group only; not representative', 'groups':groups,'marker_sensitivity':stats}
    (root/'template_probe_summary.json').write_text(json.dumps(x,indent=2)+'\n')
    fig,axes=plt.subplots(1,2,figsize=(10,4.6))
    ax=axes[0]
    labels=['Short prompt','Unique prefix','Prefix repeats 2–4','Prefix repeats 5+']
    ax.barh(range(4),[100*q['rate'] for q in groups],color=['#6c98a4']*3+['#b27c43'])
    for i,g in enumerate(groups):ax.text(100*g['rate']+1,i,f"{g['next']}/{g['n']}",va='center',fontsize=9)
    ax.set(yticks=range(4),yticklabels=labels,xlabel='Recorded next turn (%)',xlim=(0,70),title='Continuation by prefix family size')
    ax.invert_yaxis()
    ax=axes[1]
    xx=[0,1];a=[100*stats[k+'|all']['difference'] for k in ('politeness','constraint')];b=[100*stats[k+'|exclude_5_plus']['difference'] for k in ('politeness','constraint')]
    ax.barh([i-.17 for i in xx],a,height=.32,color='#b27c43',label='All eligible')
    ax.barh([i+.17 for i in xx],b,height=.32,color='#6c98a4',label='Exclude families 5+')
    ax.set(yticks=xx,yticklabels=['Politeness words','Constraint words'],xlabel='Continuation difference (percentage points)',title='Effect of removing repeated prefixes')
    ax.axvline(0,color='#777',lw=.8);ax.invert_yaxis();ax.legend(frameon=False,fontsize=8)
    for ax in axes:ax.spines[['top','right']].set_visible(False)
    fig.suptitle('Post-hoc diagnostic: one August 2023 row group (n=589)',fontsize=13)
    fig.tight_layout();fig.savefig(root/'template_probe.png',dpi=180);plt.close(fig)
    print(json.dumps(x,indent=2))
if __name__=='__main__':main()
