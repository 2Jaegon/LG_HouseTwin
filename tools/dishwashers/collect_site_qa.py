"""Tie actual editor logs, final served modules, executable rules and unchanged assets."""
from research import *
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    read=lambda rel:json.loads((ROOT/rel).read_text('utf8'))
    browser=read('docs/dishwashers/web-qa/browser-results.json');toe=read('docs/dishwashers/web-qa/toe-20261204/results.json');site=read('docs/dishwashers/web-qa/site-20261204/results.json')
    assert browser['completed_skus']==21 and not browser['errors'] and not browser['failed_requests']
    assert len(re.findall(r'^WEB_QA_PASSED ',(ROOT/'tmp/dishwasher-21-web-final.log').read_text('utf8'),re.M))==21
    assert toe['passed'] and toe['case_count']==24 and site['passed'] and site['case_count']==30
    assert len(re.findall(r'^TOE_WEB_QA_PASSED ',(ROOT/'tmp/dishwasher-toe-browser.log').read_text('utf8'),re.M))==3
    datum=read('docs/dishwashers/web-qa/datum-ui-20261204.json');assert datum['passed'] and datum['case_count']==2
    assert len(re.findall(r'^SITE_RULES_WEB_PASSED ',(ROOT/'tmp/dishwasher-site-web-final.log').read_text('utf8'),re.M))==2
    modules={'installation.py':'tools/dishwasher_installation.py','dishwasher_toe.py':'tools/dishwasher_toe.py','dishwasher_site_rules.py':'tools/dishwasher_site_rules.py','dishwasher_rules.json':'tools/dishwasher_rules.json','dishwasher_service.py':'tools/dishwasher_service.py','dishwasher-controls.js':'dist/js/dishwasher-controls.js','dishwasher-site-controls.js':'dist/js/dishwasher-site-controls.js'}
    served=[]
    for src,dest in modules.items():
        p=ROOT/'tools/dishwashers'/src;q=WORK/'housetwin-redesign'/dest;assert sha(p)==sha(q),(src,dest);served.append({'source':p.relative_to(ROOT).as_posix(),'served':dest,'sha256':sha(p)})
    for sku in ORDER:
        m=read(f'models/lg/dishwashers/{sku}/metadata/contract.json')
        assert all(m['motion'][k]['value'] is None for k in ['axis','max_angle_deg','rack_travel_mm','auto_angle_deg'])
    for name in ['installation-tests.json','toe-tests.json','site-rules-tests.json','service-tests.json','site-fact-audit.json','web-qa/datum-ui-20261204.json']:assert read('docs/dishwashers/'+name)['passed']
    proofs=['web-qa/browser-results.json','web-qa/toe-20261204/results.json','web-qa/site-20261204/results.json','installation-tests.json','toe-tests.json','site-rules-tests.json','service-tests.json','site-fact-audit.json','web-qa/datum-ui-20261204.json']
    out={'passed':True,'date':'2026-12-04','actual_editor_skus':21,'toe_web_skus':3,'toe_web_cases':24,'site_web_skus':2,'site_web_cases':30,'cabinet_datum_web_cases':2,'installation_cases':len(read('docs/dishwashers/installation-tests.json')['cases']),'toe_boundary_cases':read('docs/dishwashers/toe-tests.json')['case_count'],'site_boundary_unknown_cases':read('docs/dishwashers/site-rules-tests.json')['case_count'],'physical_motion_unknown_skus':21,'production_deployed':False,'final_served_modules_match':served,'proofs':[{'file':'docs/dishwashers/'+n,'sha256':sha(ROOT/'docs/dishwashers'/n)} for n in proofs],'notes':['Whole 21-SKU motion/editor regression retained. Final local changes to missing-input handling, socket violation handling and height-card deduplication were covered by final toe/site UI runs and executable boundary tests.','Visual/native asset verification reused with unchanged-file audit; no appearance points added from installation tests.']}
    dump(ROOT/'docs/dishwashers/site-release-audit.json',out);print(json.dumps({k:v for k,v in out.items() if k not in ['proofs','final_served_modules_match','notes']},ensure_ascii=False))
if __name__=='__main__':main()
