"""Rerun into a new temporary directory, compare both main audits and summaries."""
import argparse, json, subprocess, sys, tempfile
from pathlib import Path
parser=argparse.ArgumentParser()
parser.add_argument('--fetch',action='store_true',help='read the original public Parquet groups')
args=parser.parse_args()
with tempfile.TemporaryDirectory() as tmp:
    for phase in ['discovery','replication']:
        audit=Path('results',phase+'_audit.json')
        output=Path(tmp,audit.name)
        if args.fetch:
            cmd=['discovery_audit.py','--model-mode','legacy'] if phase=='discovery' else ['replicate_template.py','--previous',str(Path(tmp,'discovery_audit.json'))]
            subprocess.run([sys.executable,'src/'+cmd[0],*cmd[1:],'--out',str(output)],check=True)
            if json.loads(output.read_text())!=json.loads(audit.read_text()):
                raise RuntimeError('Source extraction differs or is incomplete: '+phase)
        summary=Path('results',phase+'_summary.json')
        dest=Path(tmp,summary.name)
        subprocess.run([sys.executable,'src/analyze_'+phase+'.py','--input',str(output if args.fetch else audit),'--out',str(dest)],check=True,stdout=subprocess.DEVNULL)
        if json.loads(dest.read_text())!=json.loads(summary.read_text()):
            raise RuntimeError('Summary differs: '+phase)
        print(phase,'matched')
