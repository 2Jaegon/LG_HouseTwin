"""Apply reviewed facts only. Unpublished engineering limits remain null."""
from pathlib import Path
import json,hashlib,re,collections
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/installation-20261204';V=D/'site-assessment-v2';TMP=R/'tmp/type-review-five'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
def write(p,v):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('w',encoding='utf8',newline='\n') as f:f.write(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def main():
 cache=TMP/'official-candidates.json'
 if not cache.exists():write(cache,read(V/'official-candidates.json'))
 rows=read(cache)['models'];types=[];water_counts=collections.Counter()
 for row in rows:
  sku=row['sku'];m=R/('models/lg/kimchi-refrigerators/' if sku.startswith(('K','Z')) else 'models/lg/refrigerators/')/sku;p=row['product'];pages=row['manual_pages'];mo=read(m/'metadata/parts-motion.json')
  def source(page):return {k:v for k,v in page.items() if k!='text'}
  def product_source(label):return dict(category='official_exact_product_spec',url=p['url'],file=(m/'references/installation-20261204/site-product.json').relative_to(R).as_posix(),html_sha256=p['html_sha256'],section=next((f['section'] for f in p['fields'] if f['label']==label),None),field=label)
  fields={x['label']:x['value'] for x in p['fields']};water=None;water_src=[];pressure=None;pressure_source=None
  if sku.startswith(('M876GBB582.','P606GBB092.')):
   water=True;target=32 if sku.startswith('M876') else 33
   page=next(x for x in pages if x['page']==target and '138' in x['text'] and '827' in x['text'])
   pressure=[138,827];pressure_source=source(page);pressure_source['render']='docs/modeling/installation-20261204/site-assessment-v2/pages/'+sku.split('.')[0]+'-'+str(target)+'.png';water_src=[product_source('아이스메이커'),pressure_source]
  elif fields.get('디스펜서')=='X' and (fields.get('아이스메이커')=='X' or '트레이' in fields.get('아이스메이커','')):
   water=False;water_src=[product_source('디스펜서'),product_source('아이스메이커')]
  else:
   # A generic safety reference to a hose or "applicable models only" does not
   # establish that this exact SKU has a water connection.
   water_src=[dict(category='official_exact_product_spec',url=p['url'],file=(m/'references/installation-20261204/site-product.json').relative_to(R).as_posix(),finding='External water supply requirement not explicitly established by reviewed exact fields. No route assessment until applicability is known.')]
  voltage=re.fullmatch(r'\s*(\d+)\s*V\s*/\s*(\d+)\s*Hz\s*',fields.get('정격전압 (V/Hz)',''))
  ground=next((x for x in pages if re.search(r'반드시\s*접지',x['text'])),None)
  dedicated=next((x for x in pages if '다른 가전제품을 동시에' in x['text']),None)
  level=next((x for x in pages if re.search('제품 수평 조절|수평 조절하기|수평조절 레그',x['text'])),None)
  actions=list(mo.get('nodes',mo.get('hinges',{})))
  if not actions and mo.get('door'):actions=[mo['door']['node']]
  actions+=list(mo.get('drawers',{}))
  if sku.startswith(('K','Z')):actions.append('kimchi_container_extraction')
  rules=dict(schema='housetwin.site-requirements/1',sku=sku,revision='2026-12-04-v2',
   ventilation=dict(continuous_inlet_outlet_path_required=True,minimum_inlet_area_cm2=None,minimum_outlet_area_cm2=None,area_source=None,source_note='Rear-gap compliance alone is insufficient; exact ventilation openings/route and current cabinet conditions must be verified.'),
   water=dict(required=water,required_for='published ice/water features' if water else None,sources=water_src,pressure_kpa=pressure,pressure_source=pressure_source,upper_pressure_boundary_warning=bool(pressure),maximum_hose_length_mm=None,minimum_bend_radius_mm=None,approved_hose_length_source=None,unknown=['manufacturer maximum hose length/bend rule unless subsequently sourced','current full connection-to-inlet route, penetrations, crossing and isolated island']),
   electrical=dict(voltage_v=int(voltage[1]) if voltage else None,frequency_hz=int(voltage[2]) if voltage else None,source=product_source('정격전압 (V/Hz)'),grounding_required=True if ground else None,grounding_source=source(ground) if ground else None,dedicated_socket_required=True if dedicated else None,dedicated_socket_source=source(dedicated) if dedicated else None,minimum_circuit_current_a=None,cord_length_mm=None),
   floor=dict(adjustable_leg_extension_range_mm=None,maximum_floor_step_mm=None,maximum_slope_degrees=None,source=source(level) if level else None,note='Door-height adjustment and leg extension are distinct; no numeric leg travel is invented.'),
   motion=dict(required_actions=sorted(set(actions)),whole_continuous_path_required=True,physical_model_path_verified=False,physical_path_source=None,required_obstacle_categories=['wall_molding','furniture_toe_kick','adjacent_appliance','adjacent_furniture']),
   delivery=dict(packed_or_disassembled_envelope_whd_mm=None,source=None,turns_and_full_route_required=True),maintenance=dict(minimum_extraction_mm=None,source=None),physical_installation='needs_verification')
  write(m/'metadata/site-requirements.json',rules);water_counts[str(water)]+=1
  if (m/'references/installation-20261204/type-review.json').exists():types.append(read(m/'references/installation-20261204/type-review.json'))
 write(V/'type-review-summary.json',dict(date='2026-12-04',reviewed_models=types,confirmed_freestanding=len(types),product_spec_field_absent_but_official_filtered_listing_verified=True,not_assumed_from_small_size_or_generic_FAQ=True))
 write(V/'rules-summary.json',dict(model_count=47,water_required_counts=dict(water_counts),numeric_water_pressure_review=dict(models=['M876GBB582.AKOR','P606GBB092.CKOR'],range_kpa=[138,827],boundary_warning='At 827kPa the manual also warns; return needs_verification at that exact upper boundary.'),unpublished_leg_travel_hose_limit_vent_area_preserved_null=True,physical_installation='needs_verification'))
 # Keep only the source/page index in Git, not repeated whole manual paragraphs.
 write(V/'official-candidates.json',dict(date='2026-12-04',models=[dict(sku=r['sku'],product=r['product'],manual_pages=[{k:v for k,v in p.items() if k!='text'} for p in r['manual_pages']]) for r in rows],review_scope='Source/page index. Extracted candidate text is an ignored working cache.'))
 print('RULES',len(rows),'TYPE_REVIEW',len(types),'WATER',dict(water_counts),flush=True)
if __name__=='__main__':main()
