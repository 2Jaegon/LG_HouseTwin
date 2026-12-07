from pathlib import Path
import json,hashlib,sys
R=Path(__file__).resolve().parents[2];M=R/'models/lg/ovens';D=R/'docs/ovens-conditions';OUT=R.parent/'output/lg-ovens-conditions-20261204'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf8'))
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n','utf8')
