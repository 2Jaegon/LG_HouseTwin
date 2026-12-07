"""Run handoff regressions, preserving dated original proof files."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--service',action='store_true',help='Requires the existing sibling housetwin-redesign development environment.');args=parser.parse_args()
    (ROOT/'tmp').mkdir(exist_ok=True);out=ROOT/'docs/dishwashers/jiyeonson-20261207';out.mkdir(parents=True,exist_ok=True)
    cases=[('test_installation.py','installation-tests.json',34),('test_toe.py','toe-tests.json',58),('test_site_rules.py','site-rules-tests.json',77)]
    if args.service:cases.append(('test_service.py','service-tests.json',12))
    runs=[]
    for script,name,expected in cases:
        p=ROOT/'docs/dishwashers'/name;before=p.read_bytes()
        try:
            r=subprocess.run([sys.executable,'-X','utf8','-B',str(ROOT/'tools/dishwashers'/script)],cwd=ROOT,capture_output=True,text=True,encoding='utf8')
            (out/(script+'.log')).write_text(r.stdout+r.stderr,'utf8');assert r.returncode==0,r.stdout+r.stderr
            d=json.loads(p.read_text('utf8'));assert d['passed'];count=d['concurrent_pairs'] if script=='test_service.py' else d.get('case_count',len(d.get('cases',[])));assert count==expected,(script,count)
            (out/name).write_bytes(p.read_bytes());runs.append({'script':script,'passed':True,'cases_or_concurrent_pairs':count})
        finally:p.write_bytes(before)
    report={'passed':True,'date':'2026-12-07','runs':runs};(out/'tests.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8');print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
