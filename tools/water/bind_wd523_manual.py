from pathlib import Path
import json,shutil
R=Path(__file__).resolve().parents[2];D=R/'docs/water/WD523VCT-review';url='https://gscs-b2c.lge.com/open/downloadFile?fileId=BZ1vEFoby00ykhfbMQV5A'
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),'utf8')
criteria={'silhouette_proportion':['front','side','threequarter','head_body_ratio','tray_configuration'],'outlet_parts':['moving_head','panel_outline','chrome_collar','nozzle','base_details','seams'],'controls_detail':['logo','temperature_volume_labels','dispense_icon','label_position'],'color_material':['body_color','roughness','chrome','print_contrast','side_material']}
write(D/'rubric.json',{'frozen_before_render_comparison':True,'points_per_criterion':5,'denominator':100,'domains':criteria,'grades':[0,.5,1,None],'null_is_not_full_credit':True,'pass_threshold':'strictly greater than 90; required multiview evidence present'})
for s in ['WD523VCT','WD523VHT','WD520VCT','WD520VHT']:
 p=R/'models/lg/water-purifiers'/s/'metadata/contract.json';c=json.loads(p.read_text('utf8'));facts=c.setdefault('installation_facts',{})
 for key,value,unit,datum in [('wall_gap_mm',100,'mm','제품 외면과 벽면 사이 최단 여유; 본체 중심 간 거리 아님'),('ambient_c',[5,35],'degC','설치 위치 주변 온도'),('water_pressure_kpa',[147,780],'kPa','연결 냉수 식수관 공급 수압')]:
  facts[key]={'value':value,'unit':unit,'datum':datum,'status':'verified','source_url':url,'page':24,'sku':s,'installation':'countertop','applicability':'p.32 WD523V*** / WD520V**'}
 c['manual_verified']=True;c['manual_review_scope']={'source_url':url,'pages':[4,7,21,22,24,32],'installation_full_verified':False}
 c['maintenance']={'required':True,'filter_access':'front cover pulls forward, filter head lifts and filter pulls outward','source_url':url,'pages':[21,22],'clearance_mm':None,'numeric_clearance_status':'not_published','external_filter':False}
 c['drainage']='sink_connection';c['drainage_evidence']={'sku':s,'source_url':url,'pages':[4,24],'condition':'배수 호스를 하수구에 고정; 온수 안전밸브 연결 관은 대기 개방·하향·동결 방지','route_limit_mm':None,'tray_is_drain':False}
 c['installation_checks']=[{'key':'cold_potable_supply','expected':True,'source_url':url,'page':24,'datum':'연결 원수관은 냉수 식수관'}, {'key':'grounding_confirmed','expected':True,'source_url':url,'page':24,'datum':'접지 또는 설명서에 따른 전문기술자 보호조치 확인'}, {'key':'exclusive_outlet','expected':True,'source_url':url,'page':24,'datum':'같은 콘센트에 다른 가전 동시 연결 없음; 전용 회로와 다름'}, {'key':'voltage_v','expected':220,'source_url':url,'page':24,'unit':'V','datum':'연결 콘센트 정격 전압'}]
 write(p,c)
shutil.copy2(R/'models/lg/water-purifiers/WD523VCT/qa/completion-30/threequarter.png',D/'threequarter-before.png')
print('Exact manual applicability: 4 SKU; no hose length or numeric filter clearance invented')
