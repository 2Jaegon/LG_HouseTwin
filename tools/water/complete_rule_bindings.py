from pathlib import Path
import json,struct
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers';D=R/'docs/water/completion-30'
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),'utf8')
refs={'WU523AWB':('turn506625266view2','180˚ 스윙 출수구'),'WU923AWB':('turn506625266view3','180˚ 듀얼 스윙 출수구'),'WU923ABB':('turn857954183view0','180˚ 듀얼 스윙 출수구'),'WU923ANB':('turn857954183view1','180˚ 듀얼 스윙 출수구'),'WU923AS':('turn857954183view2','180˚ 듀얼 스윙 출수구'),'WU823AS':('turn857954183view3','180˚ 듀얼 스윙 출수구')}
sales={r['sku']:r for r in json.loads((D/'sales-recheck.json').read_text('utf8'))};changes=[]
for p in sorted(M.glob('*/metadata/contract.json')):
 c=json.loads(p.read_text('utf8'));s=c['sku'];g=M/s/'web'/(s+'.glb');b=g.read_bytes();doc=json.loads(b[20:20+struct.unpack_from('<I',b,12)[0]]);names=[n.get('name') for n in doc.get('nodes',[])]
 c['sales']['page_text_recheck']=sales[s]
 if s in refs:
  assert 'WaterHeadPivot' in names
  f=dict(value=180,unit='degree',sku=s,installation='under_sink',source_url='https://www.lge.co.kr/product/water-purifiers/'+s.lower(),page=None,section=refs[s][1],datum='total angular travel only; mechanical zero/end stops and pivot coordinates unpublished',status='verified',checked_at='2026-12-08',evidence_ref=refs[s][0])
  c['rotation']=f;c['motion'].update(node='WaterHeadPivot',axis_web=[0,1,0],preview_range_deg=[0,180],preview_zero='illustrative front; not manufacturer datum',preview_only=True)
  changes.append(dict(sku=s,official_rotation=f,physical_collision_certified=False,secondary_control_enabled=False))
 if c['placement']!='under_sink' and c['motion'].get('preview_range_deg') is None:
  c['motion']['node']=None;c['motion']['axis_web']=None
  c['motion']['node_note']='No enabled rotary controller. Empty GLB nodes do not establish movement support.'
 if s in ['WD523VCT','WD523VHT']:
  c['installation_orientations']=dict(value=['lengthwise','crosswise'],status='verified_supported_types_only',source_url='https://www.lge.co.kr/product/water-purifiers/'+s.lower(),section='가로/세로 설치',sku=s,unit='enum',datum='Installer-selected configuration; reconfiguration is an installation service, not unrestricted head swivel',configuration_geometry_verified=False)
  c['motion']['vertical_movement']=dict(supported=True,enabled=False,travel_mm=None,node='DesktopOutletPivot',sku=s,source_url='https://www.lge.co.kr/product/water-purifiers/'+s.lower(),section='선택의 이유 / 자동 높낮이 조절',status='function_confirmed_numeric_travel_unknown',preview_only=True)
 save(p,c)
save(D/'new-motion-evidence.json',changes)
js=R/'tools/water/water-controls.js';text=js.read_text('utf8')
text=text.replace("if(data.contract.dual && data.contract.motion?.preview_range_deg){","if(data.contract.dual && data.contract.motion?.secondary_preview_range_deg){")
old='min="${data.contract.motion.preview_range_deg[0]}" max="${data.contract.motion.preview_range_deg[1]}" value="${data.state.wash_head_deg||0}"'
new='min="${data.contract.motion.secondary_preview_range_deg[0]}" max="${data.contract.motion.secondary_preview_range_deg[1]}" value="${data.state.wash_head_deg||0}"'
assert old in text;text=text.replace(old,new);js.write_text(text,'utf8')
print('30 contracts checked; 6 exact-SKU rotation facts connected; secondary control range separated')
