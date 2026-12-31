"""Independent numerical checks from group counts. Run from the repository root."""
import json
from collections import Counter
from math import comb
from statistics import median

def read(name):
    with open('results/'+name+'.json') as data:
        return json.load(data)
d,r = map(read,['discovery_audit','replication_audit'])
assert d['revision']==r['revision']==read('pinned_frame')['revision']
positions=set()
for audit, eligible in [(d,7503),(r,7485)]:
    groups=audit['results']
    assert audit['complete'] and len({g['path'] for g in groups})==len(groups)==14
    assert sum(g['counts']['eligible'] for g in groups)==eligible
    assert sorted((g['path'],g['group']) for g in groups)==sorted((g['path'],g['group']) for g in audit['planned'])
    for g in groups:
        assert g['rows']==1000
        positions.add((g['path'],g['group']))
assert len(positions)==28
def cells(g,field,key):
    return tuple(g[field].get(key+'|'+s,0) for s in ('next','n'))
def gap(a,b):
    return 100*(a[0]/a[1]-b[0]/b[1])
def pool(field,k,skip=None):
    return tuple(map(sum,zip(*(cells(g,field,k) for i,g in enumerate(groups) if i!=skip))))
diffs=[]
for g in groups:
    a,b=[cells(g,'families','250|5|'+k) for k in ['large','other']]
    assert min(a[1],b[1])>=10
    diffs.append(gap(a,b))
assert sum(t<0 for t in diffs)==12 and all(diffs)
p=sum(comb(14,i) for i in (12,13,14))/2**14
assert 3*p==read('replication_summary')['direction_checks']['large_prefix_lower_continuation']['holm_p']
print('Group gaps (pp)',*[round(t,2) for t in diffs])
print('median',median(diffs),'sign p',p,'Holm',3*p)
for rule in ['100','250','500','exact']:
    for size in [2,5,10]:
        a,b=[pool('families',f'{rule}|{size}|'+k) for k in ['large','other']]
        assert gap(a,b)<0
        print(rule,size,a,b,gap(a,b))
for marker in ['politeness','constraint','source_request']:
    for sub in ['all','exclude_250_5','large_250_5']:
        key=sub+'|'+marker+'|'
        def contrast(i):
            return gap(*(pool('markers',key+k+'|all',i) for k in ['1','0']))
        values=list(map(contrast,range(14)))
        print(marker,sub,contrast(None),'leave-one-group-out',min(values),max(values))
directions=[]
overlaps=[]
for g in groups:
    yes,no=[cells(g,'markers','exclude_250_5|source_request|'+k+'|all') for k in ['1','0']]
    if min(yes[1],no[1])>=10:
        directions.append(gap(yes,no))
    neither,second,first,both=[g['paired'].get('exclude_250_5|source_request|'+k,0) for k in ['0|0','0|1','1|0','1|1']]
    n=neither+first+second+both
    expected=(first+both)*(second+both)/n
    overlaps.append((n,both,expected))
assert len(directions)==11 and all(directions) and sum(t>0 for t in directions)==6
assert sum(comb(11,i) for i in range(6,12))/2**11==.5
assert sum(n for n,b,e in overlaps)==1850 and sum(b for n,b,e in overlaps)==44
assert round(sum(e for n,b,e in overlaps),2)==5.65
usable=[b-e for n,b,e in overlaps if n>=20 and e>=.5]
assert len(usable)==4 and min(usable)>0
print('Source marker checks passed.')
for sub in ['all','exclude_250_5','large_250_5']:
    print(sub, [pool('markers',sub+'|politeness|'+k+'|all') for k in ['1','0']])
probe=read('template_probe_summary')['groups']
assert sum(g['n'] for g in probe)==589
assert [(g['n'],g['next']) for g in probe if g['group']=='repeat_5_plus']==[(322,0)]
print('Selected discovery diagnostic matched.')
