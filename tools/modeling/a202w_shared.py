"""Reuse common-family QA/render utilities with identifier-only W binding.

No source assets or scores are copied. These utilities always open W files.
Only whitelisted read/QA/render/package jobs can be rebound; never S generators
or checkpoint/finalization scripts. Run in Blender, Fusion, or Python as needed.
"""
from pathlib import Path
import sys
ALLOWED={'verify_a202_blend.py','verify_a202_fusion.py','verify_a202_clearance.py','render_a202_qa.py','render_a202_details.py','verify_a202_http.py','package_a202_delivery.py','verify_a202_remote.py'}
def run_shared(name):
 assert name in ALLOWED,name
 p=Path(__file__).parent/name
 code=p.read_text('utf8').replace('A202S','A202W').replace('a202s','a202w').replace('tmp/a202','tmp/a202w').replace('viewer/a202.html','viewer/a202w.html')
 scope={'__file__':str(p),'__name__':'a202w_bound_utility'}
 exec(compile(code,str(p)+'[A202W binding]','exec'),scope)
 return scope
def run(_context: str):
 run_shared('verify_a202_fusion.py')['run'](_context)
if __name__=='__main__':
 args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
 name=args.pop(0)
 sys.argv=['utility','--',*args] if name.startswith('render_') else ['utility',*args]
 run_shared(name)
