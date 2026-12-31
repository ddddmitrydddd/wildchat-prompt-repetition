"""Local reviewer console; private text only, computed markers hidden."""
import argparse,json,random,re
from pathlib import Path
from semantic_sample import EXCLUDE, NAME

def ordered(v,panel):
    # Deterministic independent shuffle across all groups in completed private sample.
    r=[q for g in v['results'] if 'error' not in g for q in g[panel+'_panel']]
    rng=random.Random(v['seed']+(1 if panel=='source' else 2));rng.shuffle(r)
    return r

def scrub(s):
    # Additional conservative redaction; never claim anonymous or privacy guaranteed.
    s=re.sub(r'(?i)\b(?:sk|pk|ghp|gho|ghs|xox[baprs])[-_][a-z0-9_-]{10,}\b','[redacted key]',s)
    s=re.sub(r'(?i)\b(?:[0-9a-f]{24,}|[a-z0-9_+/=-]{40,})\b','[redacted string]',s)
    s=re.sub(r'\b(?:\d{1,3}\.){3}\d{1,3}\b','[redacted IP]',s)
    s=re.sub(r'\b(?:\d[ .-]?){7,}\d\b','[redacted number]',s)
    # refuse to display a screening mismatch
    if EXCLUDE.search(s) or NAME.search(s):return '[withheld: screening mismatch]'
    return s.replace('\r',' ').replace('\n',' ')

def main():
    p=argparse.ArgumentParser();p.add_argument('panel',choices=('source','paired'));p.add_argument('--sample',type=Path,default=Path('private/semantic_sample.json'));p.add_argument('--start',type=int,default=1);p.add_argument('--n',type=int,default=10);p.add_argument('--stage',choices=('opening','followup','answer','all'),default='opening');a=p.parse_args()
    v=json.loads(a.sample.read_text());r=ordered(v,a.panel)
    print(f'{a.panel}: {len(r)} items; COMPLETE {len(v["results"])==len(v["planned"])}')
    for i,q in enumerate(r[a.start-1:a.start-1+a.n],a.start):
        fields=('opening',) if a.panel=='source' or a.stage=='opening' else ('opening','next') if a.stage=='followup' else ('opening','answer') if a.stage=='answer' else ('opening','answer','next')
        print(i, ' | '.join(f'{k}: {scrub(q[k])}' for k in fields))
if __name__=='__main__':main()
