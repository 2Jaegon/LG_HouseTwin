"""Save exact-model official angular evidence and correction-specific QA state."""
from pathlib import Path
import json,hashlib,re
repo=Path(__file__).resolve().parents[2]
m=repo/'models/lg/refrigerators/G646GBB341.AKOR'
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n','utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
raw=repo/'tmp/G646GBB341-official-product.html'
html=raw.read_text('utf-8')
fragment=re.search(r'<li><strong>크기</strong><dl>.*?</dl></li>',html,re.S).group()
assert '110˚ (냉장칸 기준)' in fragment
excerpt=m/'references/door-opening-spec.html'
excerpt.write_text('<!doctype html><meta charset="utf-8"><title>G646GBB341 official dimension specification excerpt</title><p>Source: https://www.lge.co.kr/product/refrigerators/g646gbb341 (2026-11-30)</p>'+fragment+'\n','utf-8')
evidence={'url':'https://www.lge.co.kr/product/refrigerators/g646gbb341','accessed':'2026-11-30','original_html_sha256':sha(raw),'excerpt_file':'references/door-opening-spec.html','excerpt_sha256':sha(excerpt),'field':'문열림 각도','value':'110˚ (냉장칸 기준)','official_scope':'upper refrigerator compartment only','lower_freezer_maximum_deg':None,'lower_control_cap_deg':110,'lower_cap_is_official':False,'manual':'MFL05882501 Rev.01_060226','manual_review':{'pdf_pages_text_searched':44,'hinge_installation_pages_visually_reviewed':[12,26,27,28,29,30],'numeric_opening_limit_found_in_manual':False,'numeric_limit_source':'exact-model official product specification, not the manual'},'online_manual_archive_review':'102 topic/chapter/section HTML files searched; numerical lower opening limit not found. Unrelated 110 V electrical references excluded.','searches':['site:lge.co.kr G646GBB341 opening angle','site:lge.co.kr G646 110 freezer','site:lge.co.kr Fit & Max freezer door opening','site:gscs-b2c.lge.com G646 110'],'not_claimed':'Exact compound Zero Clearance hinge trajectory or physical installation clearance'}
dump(m/'references/door-opening-evidence.json',evidence)
sources=json.loads((m/'references/sources.json').read_text('utf-8'))
sources['door_opening_review']=evidence
sources['manual']['visually_reviewed_pages']=sorted(set(sources['manual']['visually_reviewed_pages']+[27,28,29,30]))
sources['not_resolved']=[x for x in sources['not_resolved'] if x!='Maximum opening angles and compound hinge trajectory']
for issue in ['Lower freezer door actual maximum opening angle','Compound Zero Clearance hinge trajectory; upper110 angular limit is confirmed']:
 if issue not in sources['not_resolved']:sources['not_resolved'].append(issue)
dump(m/'references/sources.json',sources)
review={'status':'Door direction/limits corrected; visual model remains WIP','root_cause':'Viewer applied an extra minus sign after Blender Z-up to GLB Y-up conversion. The serialized GLB and viewer rotated in opposite directions.','prior_qa_correction':'Previous viewer audit did not compare viewer control transforms with actual GLB animation transforms; its direction claim is superseded.','fix':['Shared absolute-angle helper preserves source/GLB rotation sign','Every door input is clamped to 0..110 degrees; repeated input does not accumulate','Upper110 comes from exact-model official specification','Lower110 is a labeled provisional software cap, not a claimed official maximum','Mullion folding sign also made consistent with GLB','Static GLB switching synchronizes displayed control angles','Viewer menu no longer obscures open doors'],'automated':'qa/viewer-door-regression.json: actual GLB, four doors, negative/360/720 inputs, 100 repeated inputs, animation parity, three static exports','blender':'qa/reimport-motion.json: 14 exported door/drawer clips and three hollow-body rays','cad':'qa/fusion-door-limits.json: revised archive reopened and all four metadata limits inspected; STEP geometry unchanged','browser_observed':['All four doors open outward at 55 degrees','All four doors stop at 110 degrees','Five repeated full-open clicks keep 110 degrees','End then ArrowRight remains 110; Home then ArrowLeft remains 0','One upper-left door closes independently while other doors remain open','Reset returns all doors to zero','Switching open and interactive GLBs is functional'],'official_lower_maximum_confirmed':False,'scope_limit':'A bounded display hinge is not a validated multi-link Zero Clearance mechanism.'}
dump(m/'qa/door-opening-fix.json',review)
dump(m/'qa/viewer-review.json',{'date':'2026-11-30','url':'http://127.0.0.1:8766/tools/modeling/viewer/','engine':'Three.js 0.180.0 with actual local GLB','observed':review['browser_observed'],'new_regression':'qa/viewer-door-regression.json','prior_direction_audit_superseded':True,'other_feature_checks':'Earlier KnockOn/drawer checks retained as historical results; this correction concentrates on door direction and limits','not_claimed':[review['scope_limit'],'Official lower door maximum']})
progress=json.loads((repo/'docs/modeling/progress.json').read_text('utf-8'))
p=progress['models']['G646GBB341.AKOR']
p['status']='WIP: reverse door direction fixed; upper official110 enforced; lower maximum remains unconfirmed'
p['last_completed_stage']='Official opening-angle review, actual-file direction correction and regression'
p['door_opening']={'upper_official_deg':[0,110],'lower_software_deg':[0,110],'lower_official_max_deg':None,'viewer_glb_direction_parity':True,'input_clamped':True,'repeated_input_accumulates':False}
p['verified_operations']=review['browser_observed']
p['next_resume']='Resolve lower official maximum and compound hinge path; then improve glass/basket transmission and remaining internal detail.'
for item in ['Lower freezer official maximum still unconfirmed; 110 is only a software cap','Actual Zero Clearance translation path remains reconstructed']:
 if item not in p['remaining']:p['remaining'].append(item)
dump(repo/'docs/modeling/progress.json',progress)
nextfile=repo/'docs/modeling/NEXT.md'
body=nextfile.read_text('utf-8')
notice='''## Door correction checkpoint

Reverse viewer direction was fixed. Upper doors are bounded to the exact-model
official 0..110 degrees. Lower doors are bounded to a clearly labeled temporary
0..110 software range; do not claim their actual maximum is confirmed. The old
126-degree estimate is superseded. Compound Zero Clearance motion remains unknown.

First read `references/door-opening-evidence.json` and `qa/door-opening-fix.json`.
Run `node tools/modeling/viewer/verify-door-motion.mjs` after any viewer/GLB change.
This tests the actual export against the same helper used by the viewer, including
outward direction, negative/over-limit values and repeated input. Never add a
second axis-sign inversion in Three.js.

'''
if '## Door correction checkpoint' not in body:nextfile.write_text(body.replace('# Resume G646GBB341.AKOR\n','# Resume G646GBB341.AKOR\n\n'+notice,1),'utf-8')
print('Saved official upper110 evidence; lower maximum explicitly unconfirmed.')
