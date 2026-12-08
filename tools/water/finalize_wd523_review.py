from pathlib import Path
import json,hashlib,struct,shutil
R=Path(__file__).resolve().parents[2]; D=R/'docs/water/WD523VCT-review'
def read(p):return json.loads(p.read_text('utf8'))
def write(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2),'utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=R/'tools/water/fusion_wd523_photo_refine.py';p.write_text(p.read_text('utf8').replace('[98,85,174]','[98,84,174]'),'utf8')
p=R/'tools/water/water-site-controls.js';p.write_text(p.read_text('utf8').replace("kind:'site_confirmed'","kind:'site_verified'").replace('kind:result.service_access_source,','kind:result.service_access_source===\'site_confirmed\'?\'site_verified\':result.service_access_source,'),'utf8')
g=R/'models/lg/water-purifiers/WD523VCT/web/WD523VCT.glb';b=g.read_bytes();j=json.loads(b[20:20+struct.unpack_from('<I',b,12)[0]]);nodes=[n['name'] for n in j['nodes'] if n.get('name')]
grades=[.5,.5,.5,1,None,1,1,.5,.5,0,0,1,1,1,.5,.5,.5,.5,.5,.5]
reasons=['Front proportions improved; lower cover seam missing','Side outline retained; side cover and feet absent','Same general direction; camera elevation differs, seam and feet absent','Head width reduced using official photo ratio','Tray omitted in official comparison gallery; not verified','Head and control plate separated; approximate depth','Cream rectangular face matches photo outline','Chrome collar added; reflection and thickness still approximate','Cylinder replaces box; nozzle exposure appears short in oblique view','Official feet and plinth details missing','Side cover and lower front seam missing','Official gallery logo texture embedded','Official temperature and volume markings embedded','Official dispense icon texture embedded','Perspective crop and label placement approximate','Closer to official cream; lighting and white balance not calibrated','Roughness inferred from photographs','Metallic response approximate; not measured','Texture photograph includes lighting; contrast not independently calibrated','Side appearance broadly similar, cover boundary missing']
rubric=read(D/'rubric.json');items=[]
for (domain,keys) in rubric['domains'].items():
 for key in keys:
  i=len(items);items.append(dict(domain=domain,item=key,max_points=5,grade=grades[i],points=None if grades[i] is None else grades[i]*5,reason=reasons[i]))
score=sum(x['points'] or 0 for x in items)
review=dict(sku='WD523VCT',date='2026-12-08',score=score,denominator=100,unreviewed_points=5,status='below_threshold_incomplete_evidence',passed=False,items=items,glb_sha256=sha(g),rubric_sha256=sha(D/'rubric.json'),before_image='threequarter-before.png',before_after_camera_identical=False,comparison_views=[dict(view=v,official=v+'-official.png',render=v+'-after.png',official_sha256=sha(D/(v+'-official.png')),render_sha256=sha(D/(v+'-after.png'))) for v in ['front','side','threequarter']],physical_installation_verified=False)
write(D/'appearance-review.json',review)
skus=['WD523VCT','WD523VHT','WD520VCT','WD520VHT'];contracts={}
for sku in skus:
 p=R/'models/lg/water-purifiers'/sku/'metadata/contract.json';c=read(p)
 c['unknowns']=['연결점 좌표·확인된 실제 호스 경로·구간별 허용 길이','현장 배수·전원 연결 및 호스 눌림 확인','필터 교환·본체 인출 공간 실측; 숫자 여유 미공개','연결부·필수 외장품 전체 목록 및 상세 치수']
 if sku=='WD523VCT':
  c['asset']['glb_sha256']=sha(g);c['asset']['source_pipeline']='Fusion edited -> reopened STEP -> Blender -> GLB reimport';c['asset']['review_status']='scored_below_threshold'
  c['appearance']={'score':score,'denominator':100,'status':review['status'],'evidence':'docs/water/WD523VCT-review/appearance-review.json','unreviewed_points':5}
  c['finish']['render_hex_approx']='#e7e4dd';c['finish']['render_color_basis']='official photo approximation, not measured color'
  pm=R/'models/lg/water-purifiers'/sku/'metadata/parts-motion.json';m=read(pm);m['node_names']=nodes;m['glb_sha256']=sha(g);write(pm,m)
 write(p,c);contracts[sku]=c;write(R/'integration/water/catalog/water-purifiers'/f'{sku}.json',c)
p=R/'integration/water/catalog-delta.json';c=read(p);c['products']=[contracts.get(x['sku'],x) for x in c['products']];write(p,c)
p=R/'integration/water/index-delta.json';x=read(p);x['models']['WD523VCT'].update(parts=nodes,glb_sha256=sha(g),finish=contracts['WD523VCT']['finish']);write(p,x)
for p in (R/'integration/water/overlay').rglob('WD523VCT.glb'):shutil.copy2(g,p)
shutil.copy2(R/'tools/water/water-site-controls.js',R/'integration/water/overlay/dist/js/water-site-controls.js')
write(D/'editor-environment.json',dict(date='2026-12-08',server_command='python tools/water/serve_sync.py',cwd=str(R),reported_bind='127.0.0.1:4195',same_pc_http='WinError 10013',http_verified=False,browser='existing error page blocked by URL policy; stopped',first_failure='connect',classification='environment_blocked',editor_pass=False,security_settings_changed=False))
html=['<!doctype html><meta charset="utf-8"><title>WD523VCT review</title><style>body{font:16px sans-serif;max-width:1200px;margin:auto}img{width:48%}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:6px}</style>',f'<h1>WD523VCT: {score}/100 — not passed</h1><p>Missing evidence remains in the 100-point denominator. Photographic estimates are not certified installation dimensions. Left: official / right: final GLB. Camera and lighting are approximate. Tray hidden only for comparison renders.</p>']
for v in ['front','side','threequarter']:html.append(f'<h2>{v}</h2><img src="{v}-official.png"><img src="{v}-after.png">')
html.append('<h2>Before revision (different camera/lighting)</h2><img src="threequarter-before.png"><table><tr><th>Item</th><th>Points / 5</th><th>Reason</th></tr>')
for x in items:html.append(f"<tr><td>{x['item']}</td><td>{x['points']}</td><td>{x['reason']}</td></tr>")
html.append('</table><p>Final GLB SHA256: '+sha(g)+'</p>');(D/'comparison.html').write_text('\n'.join(html),'utf8')
print(json.dumps(dict(score=score,updated_skus=skus,glb_sha256=sha(g))))
