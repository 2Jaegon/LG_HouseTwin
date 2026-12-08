from pathlib import Path
import json, hashlib, sys
R=Path(__file__).resolve().parents[2]
M=R/'models/lg/ovens';D=R/'docs/ovens-b2b';DATE='2026-12-04'
ORDER=['MZ385EBTAD','MZ941CLCATD']
BASES={'MZ385EBTAD':('MZ385EBTA','OV06','OV10'),'MZ941CLCATD':('MZ941CLCAT','OV05','OV11')}
def dump(p,v):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
