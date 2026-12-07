"""Facts read in exact-model support-linked official HTML manuals on 2026-12-04."""
from prepare import M,R,dump
import json
def main():
 for sku in ['WD522MC','WU523ACB','WU923ACB']:
  path=M/sku/'metadata/contract.json';m=json.loads(path.read_text('utf8'));desk=sku=='WD522MC'
  doc='MFL05897501' if desk else 'MFL71729103';base=f'https://gscs-manual.lge.com/CWZ/{doc}/ko-kr/main.html'
  def f(value,unit,topic,datum,status='verified'):
   return dict(value=value,unit=unit,sku=sku,installation=m['placement'],source_url=base+'#'+topic,page=None,section=topic,datum=datum,status=status,checked_at='2026-12-04')
  m['manual']=dict(id=doc,version='00' if desk else '06',support_url='https://www.lge.co.kr/support/product-'+sku,source_url=base,applicability='WD522M*' if desk else 'WU923A** / WU823AS / WU523A** / WU524A**',sections_reviewed=['topic_30','topic_31'] if desk else ['topic_19','topic_20','topic_25','topic_30','topic_31','topic_32'],review_complete=False)
  m['installation_facts']={
   'water_pressure_kpa':f([147,780],'kPa','topic_31','cold potable inlet pressure'),
   'supply_type':f('cold_potable_mains','enum','topic_31','supply connection; hot line prohibited'),
   'ambient_c':f([5,35],'C','topic_30','ambient at installed product'),
   'wall_gap_mm':f(100 if desk else 10,'mm','topic_30','product surface to wall','verified' if desk else 'conflicting_datum'),
   'relief_discharge':f('open_to_atmosphere_downward_frostfree','enum','topic_31','hot-water safety-valve pipe; sink endpoint not specified')}
  if not desk:
   m['installation_facts']['side_rear_gap_mm']=f(100,'mm','topic_30','side/rear surface to obstruction')
   m['installation_facts']['power_supply']=f(dict(volts=220,dedicated=True,grounded=True),'electrical','topic_32','outlet')
   m['installation_facts']['clearance_conflict']=f(['wall 10 mm','side/rear 100 mm'],'text','topic_30','wall direction unspecified; confirmation needed','conflict')
   m['external_components']['items']=[dict(id='outlet_support',name='출수구 지지대',required='installation_specific_confirmation',dimensions_mm=None,source=f('listed','enum','topic_20','accessory item 3'),geometry_status='unknown'),dict(id='holder_screw',name='홀더·나사',required='installation_specific_confirmation',dimensions_mm=None,source=f('listed','enum','topic_20','accessory item 5'),geometry_status='unknown'),dict(id='rubber_packing',name='고무패킹',required='installation_specific_confirmation',dimensions_mm=None,source=f('listed','enum','topic_20','accessory item 6'),geometry_status='unknown')]
   m['internal_components']=[dict(id='filters',external=False,note='Manual accessory figure shows two replacement filters; not modeled as external tanks')]
  if sku=='WU923ACB':
   m['rotation']=f(180,'degree','topic_25','maximum total rotation; left/right datum not specified')
   m['motion']['preview_range_deg']=[0,180];m['motion']['secondary_node']='WashHeadPivot'
   m['motion']['secondary_preview_range_deg']=[0,180]
   m['motion']['secondary_evidence']=f('manual left/right movement; do not exceed 180 degrees','text','topic_25','washing outlet; pivot and dimensions estimated')
  m['unknowns']=[u for u in m['unknowns'] if '설명서' not in u]+['설명서 세부 설치도·연결 포트·옵션 치수 미확인']
  dump(path,m)
 dump(R/'integration/water/catalog-delta.json',dict(products=[json.loads(p.read_text('utf8')) for p in M.glob('*/metadata/contract.json')],merge_policy='only three target keys; do not overwrite other appliances'))
if __name__=='__main__':main()
