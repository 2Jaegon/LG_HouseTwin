"""Identifier-only binding of common family QA/render/package utilities to W.
Does not run S generators/checkpoints/finalizers or inherit S scores.
"""
from pathlib import Path
import sys
ALLOWED={'verify_b053_sources.py','verify_b053_clearance.py','render_b053.py','verify_b053_http.py','package_b053_delivery.py','verify_b053_remote.py'}
def run_shared(name):
 assert name in ALLOWED,name
 p=Path(__file__).parent/name;code=p.read_text('utf8').replace('B053S14','B053W14').replace('B051S15','B051W15').replace('tmp/b053','tmp/b053w').replace('viewer/b053.html','viewer/b053w.html')
 scope={'__file__':str(p),'__name__':'b053w_bound_utility'};exec(compile(code,str(p)+'[W binding]','exec'),scope);return scope
def run(_context: str):run_shared('verify_b053_sources.py')['run'](_context)
if __name__=='__main__':
 args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:];name=args.pop(0);sys.argv=['utility','--',*args] if name.startswith('render') else ['utility',*args]
 scope=run_shared(name)
 if name=='verify_b053_sources.py':scope['blend']()
