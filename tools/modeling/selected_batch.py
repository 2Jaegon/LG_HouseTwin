"""Explicit user-selected batch ledger. Existing completed models are preserved."""
from pathlib import Path
import json,re,hashlib
R=Path(__file__).resolve().parents[2];QUEUE=json.loads((R/'docs/modeling/priority-20261202.json').read_text('utf8'))['items'][3:]
def read(p):return json.loads(p.read_text('utf8'))
def write(p,q):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def config(sku):
 m=R/'models/lg/refrigerators'/sku;q=read(m/'references/official-product.json');f={(x['section'],x['label']):x['value'] for x in q['fields']};v=lambda label:next((x['value'] for x in q['fields'] if x['label']==label),None)
 whd=[int(x.replace(',','')) for x in re.findall(r'\d[\d,]*',v('제품 크기 (WxHxD, mm)'))];angle=v('문열림 각도');magic=v('매직스페이스') or 'X';fold=v('접이식 선반') or 'X'
 return dict(sku=sku,model=sku.split('.')[0],whd=whd,upper_official_max_deg=int(re.search(r'\d+',angle)[0]) if angle else None,magic_count=2 if '더블' in magic else 0 if magic=='X' else 1,fold=fold!='X',finish=v('도어스타일/재질'),color=v('색상'),metal_back=v('메탈 프레시')=='O',product_url=q['product_url'],gallery=[x['path'] for x in read(m/'references/sources.json')['gallery']])
def freeze():
 for item in QUEUE:
  c=config(item['sku']);m=R/'models/lg/refrigerators'/c['sku'];write(m/'metadata/model-configuration.json',c)
  kind='side-by-side two main doors' if c['model'].startswith('S8') else 'two stacked hinged doors' if c['model'].startswith('Q') else 'two upper hinges and two main pullout drawers' if c['model'].startswith('D') else 'four main hinged doors'
  closed=[['official width','official height','official total depth','own closed silhouette'],['correct '+kind,'photo splits and center seams','own hidden grips and feet','top/side/rear details'],['opaque face and frame separation','no unlisted KnockOn/dispenser','exact material family','closed file geometry datum'],['official color photo reconstruction','gloss/roughness contrast','metal/plastic/seal distinction','unbaked PBR lighting']]
  opened=[['exact shelf layout; fold='+str(c['fold']),'crisper/storage shapes and count','freezer bins and partition layout','ice tray and feature-specific small parts'],['white inner liners','exact door basket placement','continuous seals and molded profiles','MagicSpace independent carriers='+str(c['magic_count'])],['bounded official/temporary angle labels','individual main/outer door controls','attached children and drawer stow','reset and root rotation'],['interior wall/filter finish','glass/clear/smoky materials','lighting and display','fine molding and graphics']]
  p=m/'qa/frozen-criteria.json'
  if not p.exists():
   rows=[]
   for state,groups,weights in [('closed',closed,[25,30,20,25]),('open',opened,[40,25,20,15])]:
    for i,(group,w) in enumerate(zip(groups,weights)):
     for j,text in enumerate(group):rows.append(dict(id=f'{state}_{i+1}_{j+1}',state=state,criterion=text,weight=w/4,source=c['gallery'],score=None))
   write(p,dict(sku=c['sku'],frozen_before_revision=True,criteria=rows,physical_accuracy_percent=None))
  write(m/'metadata/evidence-ledger.json',dict(sku=c['sku'],official_spec=dict(nominal_whd_mm=c['whd'],upper_refrigerator_max_deg=c['upper_official_max_deg'],features=c,source=c['product_url'],local_file='references/official-product.json'),measured=[],related_model_reference=[],visualization_estimate=dict(hinge_axes_and_path='not manufacturer verified; see parts-motion.json',freezer_and_outer_door_max_deg=None,drawer_travel_mm=None,internal_profiles_RGB_roughness='photo reconstruction, not measured'),installation_sweep=dict(status='needs_verification',label='확인 필요',use_visualization_for_verdict=False),engineering_gaps=[c['sku']+' model-specific hinge plan or measured top-view video','Body-side maximum door/handle projection and whole physical sweep','Independent freezer/outer-door maximum and measured drawer/removal clearance']))
  s=read(m/'references/sources.json')
  for x in s['gallery']:x['review_status']='exact gallery contact sheet and applicable empty interiors visually reviewed; summary-image filename alone not applicability proof'
  s['gallery_review_complete']=True;s['manual_review_status']='PDF text extracted and targeted diagrams pending final recorded review';write(m/'references/sources.json',s)
 print('FROZEN',len(QUEUE))
if __name__=='__main__':freeze()
