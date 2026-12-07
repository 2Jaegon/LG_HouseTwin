from pathlib import Path
import json,hashlib,sys
R=Path(__file__).resolve().parents[2];D=R/'docs/ovens-installation';M=R/'models/lg/ovens'
OUT=R.parent/'output/lg-ovens-installation-20261204'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n','utf8')
def read(p):return json.loads(p.read_text('utf8'))
