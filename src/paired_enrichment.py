"""Compare observed marker persistence to within-group random pairing expectation."""
import argparse,json
from collections import Counter
from pathlib import Path
from analyze_discovery import INITIAL
import matplotlib.pyplot as plt
import numpy as np

def calc(rs,k):
    total=Counter(); expected=0;per=[]
    for r in rs:
        t=Counter(r['paired'])
        z={(i,j):t[f'transition|{k}|{i}|{j}'] for i in (0,1) for j in (0,1)}
        n=sum(z.values());n1=z[1,0]+z[1,1];n2=z[0,1]+z[1,1]
        exp=n1*n2/n if n else 0
        total.update(z);expected+=exp
        per.append({'path':r['path'],'n':n,'observed_both':z[1,1],'expected_both':exp})
    first=total[1,0]+total[1,1];absent=total[0,0]+total[0,1]
    return {'n':sum(total.values()),'first_n':first,'second_n':total[0,1]+total[1,1],
            'both':total[1,1],'expected_both_within_group':expected,
            'enrichment':total[1,1]/expected if expected else None,
            'second_given_first':total[1,1]/first if first else None,
            'second_given_absent':total[0,1]/absent if absent else None,
            'groups_positive':sum(r['observed_both']>r['expected_both'] for r in per),
            'per_group':per}

def main():
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,default=Path('results/discovery_audit.json'))
    p.add_argument('--out',type=Path,default=Path('results/discovery_paired_enrichment.json'))
    a=p.parse_args();x=json.loads(a.input.read_text());rs=[r for r in x['results'] if 'error' not in r]
    d={k:calc(rs,k) for k in INITIAL}
    a.out.write_text(json.dumps({'groups':len(rs),'complete':x['complete'],'contrasts':d,
       'note':'Random pairing expectation preserves first and second marker prevalence within each sampled group. Descriptive baseline, not inferential evidence; task continuity, style, template, length, conditioning on a returned English turn all remain.'},indent=2)+'\n')
    fig,ax=plt.subplots(figsize=(9,4.8))
    y=np.arange(len(INITIAL))
    ax.barh(y-.17,[d[k]['expected_both_within_group'] for k in INITIAL],height=.3,label='Expected if randomly paired within group',color='#b4bfc5')
    ax.barh(y+.17,[d[k]['both'] for k in INITIAL],height=.3,label='Observed in same conversation',color='#36758a')
    for i,k in enumerate(INITIAL):
        ax.text(d[k]['both']+2,i+.17,f"{d[k]['enrichment']:.1f}×",va='center',fontsize=9)
    ax.set(yticks=y,yticklabels=[k.replace('_',' ') for k in INITIAL],xlabel='Conversations with marker in both user turns',title=f'Language recurrence vs within-group random pairing (n={next(iter(d.values()))["n"]:,})')
    ax.invert_yaxis();ax.set_xlim(0,max(v['both'] for v in d.values())*1.2);ax.legend(frameon=False,loc='lower right',fontsize=8)
    ax.spines[['top','right']].set_visible(False);fig.tight_layout();fig.savefig(a.out.parent/'discovery_paired_enrichment.png',dpi=170);plt.close(fig)
    for k,v in d.items():print(k,{a:b for a,b in v.items() if a!='per_group'})
if __name__=='__main__':main()
