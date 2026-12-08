"""Release legacy appearance revisions without adding new SKUs or enabling RG unit purchase."""
import json,copy
import release_expansion_r6 as release
from expansion_batch12 import ROOT,MODELS,QA,SKUS,dump,digest
def main():
 release.REVISION='r6-batch12';reviews=[];assess=json.loads((QA/'assessments.json').read_text(encoding='utf-8'));editor=json.loads((QA/'editor/results.json').read_text(encoding='utf-8'));assert editor['passed'] and not editor['errors'];rp=MODELS/'shared/asset-registry-r6.json';before=digest(rp);planpath=ROOT/'docs/laundry/expansion-60/PLAN-56.json';plan=json.loads(planpath.read_text(encoding='utf-8'))
 for s in SKUS:reviews.append(release.validate(s,assess[s],next(r for r in editor['rows'] if r['sku']==s)))
 for r in reviews:
  s=r['sku'];p=MODELS/s/'metadata/contract.json';c=json.loads(p.read_text(encoding='utf-8'));c['qa'].update(appearance_closed_score=r['closed']['total'],appearance_open_score=r['open']['total'],editor_verified=True,release_gate='appearance_and_editor_pass_installation_pending',appearance_review=(QA/'visual-review.json').relative_to(ROOT).as_posix());c['geometry_reuse'].update(approved=True,appearance_review_pending=False,scope='Existing separate FG/RG native families with local photo-display refinements. No new product geometry group, CAD duplicate, physical-motion or kit-coordinate equivalence.');c['commerce'].update(model_ready=True,purchase_catalog_visible=s!='RG20GN',new_purchase_eligible=s!='RG20GN');c['installation']['model_rules']={'file':'models/lg/laundry/shared/site-installation-rules.json','key':s,'scope':'Existing exact-model R4 official manual rules reused unchanged; unknown field/mechanical values remain pending.'};dump(p,c)
  row=next(x for rows in plan['selected'].values() for x in rows if x['sku']==s);row.update(asset_exists=True,appearance_approved=True,modeling_status='legacy_r6_appearance_editor_pass_installation_pending',physical_installation_approved=False)
 assert digest(rp)==before;assert len(json.loads(rp.read_text(encoding='utf-8'))['release_approved'])==51;dump(planpath,plan);dump(QA/'visual-review.json',reviews);print('LEGACY_TWO_RELEASED',[(r['sku'],r['closed']['total'],r['open']['total']) for r in reviews])
if __name__=='__main__':main()
