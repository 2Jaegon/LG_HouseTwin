"""Attach per-value provenance to existing canonical numbers via JSON pointers."""
from inspection_intake import R,read,write,sha
for item in read(R/'docs/modeling/inspection-models.json')['models']:
 sku=item['sku'];m=R/'models/lg/refrigerators'/sku;c=read(m/'metadata/inspection-contract.json');s=read(m/'metadata/parts-motion.json');p=read(m/'metadata/installation-policy.json');rows=[]
 def value(id,ref,unit,datum,category,source,operator='=',requirement='descriptive',applies=None):
  rows.append(dict(id=id,value_ref=ref,unit=unit,operator=operator,datum=datum,category=category,requirement=requirement,source=source,applies_to=applies or sku,checked_by='modeling source review',checked_at='2026-12-02',physical_tolerance=None,uncertainty=None,measured_by=None,measured_at=None))
 exact=dict(url=read(m/'references/inspection-v1/official-product.json').get('product_url'),file='references/inspection-v1/official-product.json',page_or_figure='크기/기본 사양',document_revision=None)
 for i,axis in enumerate(['width','height','depth']):value(axis,'metadata/inspection-contract.json#/nominal_whd_mm/'+str(i),'mm','manufacturer full outer product envelope; depth includes stated rear handles','official_spec',exact)
 for id,h in c['door_limits'].items():
  value(id+'_max','metadata/inspection-contract.json#/door_limits/'+id+'/official_max_deg','deg','relative main or outer door angle; not hidden hinge geometry','official_spec' if h['official_max_deg'] is not None else 'unknown',exact)
  value(id+'_software_cap','metadata/inspection-contract.json#/door_limits/'+id+'/software_max_deg','deg','software absolute clamp; physical stop unconfirmed unless separate official max','reconstructed_estimate',dict(file='metadata/parts-motion.json',page_or_figure=id))
  value(id+'_photo_pose','metadata/inspection-contract.json#/door_limits/'+id+'/photo_pose_deg','deg','photo comparison posture, not manufacturer angle measurement','reconstructed_estimate',dict(file='metadata/parts-motion.json',page_or_figure=id))
 for id in c['drawer_ranges']:value(id+'_travel','metadata/inspection-contract.json#/drawer_ranges/'+id+'/software_travel_mm','mm','modeled drawer translation, not measured runner travel/removal allowance','reconstructed_estimate',dict(file='metadata/parts-motion.json',page_or_figure=id))
 for id in c['datums']:value(id,'metadata/inspection-contract.json#/datums/'+id,'m','reconstructed mesh plane in GLB product local +Z; not verified manufacturer installation datum','reconstructed_estimate',dict(file='metadata/inspection-shapes.json',page_or_figure='actual geometry bounds'))
 for i,profile in enumerate(p['profiles']):
  for key,v in profile.get('values',{}).items():
   angle='angle' in key;recommended='recommended' in key;opened=key.startswith('opened_');thick='thickness' in key
   datum='published opened door pose, preserving illustrated start plane' if opened else 'illustrated upper door slab faces; applicability not established for lower/outer' if thick else 'manufacturer family-guide named product/cabinet/wall/door-top planes; excluded projections differ from full envelope'
   value(profile['id']+'/'+key,f'metadata/installation-policy.json#/profiles/{i}/values/{key}','deg' if angle else 'mm',datum,'official_spec',dict(url=profile['source'],file=profile['local_source'],page_or_figure=profile['section']+' / '+key,document_revision='family/year stated in profile; web revision not declared',applicability='family reference; do not automatically match unknown SKU/variant/datum'),'=' if angle or opened or thick or key.startswith(('plan_width','overall','handle_excluded')) else '>=','recommended' if recommended else 'diagram_reference' if angle or opened or thick else 'minimum',dict(sku=sku,profile_id=profile['id'],conditions=profile.get('conditions'),datum_mapping_verified=profile['datum_mapping_verified']))
 write(m/'metadata/inspection-values.json',dict(sku=sku,revision='inspection-v1',values=rows,canonical_numbers_not_duplicated=True,unknowns_remain_null=True,reference_categories=['official_spec','reconstructed_estimate','design','customer_measured','scan','field_confirmed','unknown']))
print('PER_VALUE_PROVENANCE_WRITTEN')
