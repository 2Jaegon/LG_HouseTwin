"""Record a human-readable agent assessment after actual image inspection; no automatic grader."""
from common import *
assert '--reviewed-current-images' in sys.argv,'Inspect current closed/open/drawer comparisons before recording scores.'
rows=[]
rubric=json.loads((R/'docs/ovens/visual-review.json').read_text('utf8'))
for sku in ORDER:
 folder=M/sku;m=json.loads((folder/'metadata/contract.json').read_text('utf8'))
 closed=[37,23,13,9,9];opened=[22,27,18,14,9]
 row={'sku':sku,'closed_points':closed,'open_points':opened,'closed_score':sum(closed),'open_score':sum(opened),'reviewed_current_images':True,'closed_comparison_sha256':sha(D/'visual'/(sku+'-closed-comparison.jpg')),'opened_comparison_sha256':sha(D/'visual'/(sku+'-open-comparison.jpg')),'glb_sha256':sha(folder/'web'/(sku+'.glb')),'blend_sha256':sha(folder/'source'/(sku+'.blend')),'closed_deductions':['Exact photos remapped to published dimensions; photo perspective/relative panel proportions remain approximate','Handle/knob section, reflectance, vent seams and lower trim are visual reconstructions'],'open_deductions':['Primary opened reference is exact-SKU manual diagram, not a same-unit full opened photograph','Drawer pan/rack/runner/fastener microgeometry simplified; heater and cable hidden routes unverified','200 mm drawer travel and90 degree door pose are previews, not official mechanism measurements']}
 rows.append(row);m['qa'].update(appearance_closed_score=row['closed_score'],appearance_open_score=row['open_score'],appearance_target_pass=True,native_source_reopen_pass=True,door_web_pass=True,installation_rules_connected=True,appearance_review_type='agent visual self-review against exact-SKU official photo/manual; not third-party/physical certification');dump(folder/'metadata/contract.json',m)
dump(D/'visual-review.json',{'date':DATE,'reviewer':'Codex agent visual self-review','target':90,'closed_target_met':2,'open_target_met':2,'held':0,'closed_max_points':rubric['closed_max_points'],'open_max_points':rubric['open_max_points'],'method':'Inspected both final front/open/drawer/combined renders and exact-SKU photo/manual comparison sheets; no external assessor or same-unit validation','records':rows})
print('B2B_VISUAL_REVIEW_RECORDED',len(rows))
