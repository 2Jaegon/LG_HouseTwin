"""Preserve the refrigerator delivery conventions without copying its door rules."""
from pathlib import Path
import json,hashlib,shutil,struct
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers';D=R/'docs/water/fridge-baseline';D.mkdir(exist_ok=True)
changed=['WU923ACB','WS513SH','WD522MH','WD522MN']
def read(p):return json.loads(p.read_text('utf8'))
def write(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2),'utf8')
inventory=[]
for p in sorted(M.glob('*/metadata/contract.json')):
 c=read(p);sku=c['sku'];F=p.parents[1];g=F/'web'/(sku+'.glb');data=g.read_bytes();n=struct.unpack_from('<I',data,12)[0];gl= json.loads(data[20:20+n]);names=[x.get('name','') for x in gl.get('nodes',[])];assert len(names)==len(set(names)),sku
 for ext in ['f3d','step','blend']:assert (F/'source'/(sku+'.'+ext)).stat().st_size>0
 digest=hashlib.sha256(data).hexdigest()
 if sku in changed:
  c.setdefault('asset',{})['glb_sha256']=digest
  c['asset']['review_status']='source_modified_or_family_reused; appearance acceptance pending'
  if sku in ['WD522MH','WD522MN']:
   c['asset']['geometry_source_sku']='WD522MC';c['asset']['geometry_reuse_scope']='WD522M exterior family only; exact rear fittings not confirmed';c['asset']['geometry_source_urls']=['https://www.lge.co.kr/story/newsroom/236237','https://www.lge.co.kr/product/water-purifiers/'+sku.lower()]
  write(p,c)
  shutil.copy2(g,R/'integration/water/overlay/dist/models/products/water-purifiers'/(sku+'.glb'))
  for cp in [R/'integration/water/catalog/water-purifiers'/(sku+'.json')]:write(cp,c)
 motion=dict(sku=sku,coordinate_system=dict(CAD='mm Z-up -Y-front',BLEND='m Z-up -Y-front',GLB='m Y-up +Z-front',origin='upper fixed base center; LowerAssembly independent' if c['placement']=='under_sink' else 'selected countertop base center' if c['placement']=='countertop' else 'floor base center',scale=1),node_names=names,controls=c.get('motion',{}),binding='per placement clone; never use global scene.getObjectByName for selected instance',hidden_lower_remains_in_installation_checks=True,official_rotation=c.get('rotation'),physical_motion_path_verified=False,glb_sha256=digest)
 write(F/'metadata/parts-motion.json',motion)
 inventory.append(dict(sku=sku,placement=c['placement'],native_files_present=True,glb_present=True,action='수정/재출력' if sku in changed else '기존 원본 유지; 외관 검수 대기',glb_sha256=digest,appearance_pass=False,installation_full_verified=False,editor_pass=False))
catalog=read(R/'integration/water/catalog-delta.json')
catalog['products']=[read(M/x['sku']/'metadata/contract.json') if x['sku'] in changed else x for x in catalog['products']];write(R/'integration/water/catalog-delta.json',catalog)
write(D/'inventory.json',dict(total=30,counts={'countertop':20,'under_sink':8,'floor_standing':2},changed=changed,products=inventory))
write(D/'refrigerator-conventions.json',dict(reference='models/lg/refrigerators/G646GBB341.AKOR/metadata/parts-motion.json',index_reference='models/lg/refrigerators/G646GBB341.AKOR/integration/housetwin-index-entry.json',reused=['mm CAD','m BLEND/GLB','Z-up to Y-up','front -Y to +Z','per-clone controls','SKU-only index merge'],not_copied=['door hinge path','refrigerator clearances','drawer rules'],web_reference='https://lg-housetwin.pages.dev/#/new',production_modified=False))
(D/'README.md').write_text('''# 냉장고 방식 정수기 모델링 후속

사용자 정정 반영: 세탁기는 비교 기준에서 제외. G646GBB341의 단위/축, SKU별 인덱스 병합, 개별 인스턴스 제어 구조를 재사용.
기존 정수기 30종 F3D/STEP/BLEND/GLB를 유지. 30종이 외관 통과했다는 뜻이 아님.

이번 실제 수정: WU923ACB 인쇄(Blender), WS513SH 레버 2개 및 트레이 슬롯 32개(Fusion→STEP 재열기→Blender), WD522MH/MN WD522M 공용 외관 원본 재사용(Fusion 내 재열기/내보내기 및 SKU별 Blender 재질).
WS513SH 레버/슬롯 상세 치수는 공식 사진 비례 추정. 360×1257×462mm 외곽 유지. 다른 SKU의 설치값을 상속하지 않음.
WD522MH/MN 공식 PDP와 WD522M 뉴스룸 근거로 외관 형상군 재사용. 후면 연결부/정확한 가동 경로는 미확인. 색도 및 인쇄 색상별 정밀 비교는 미검수.
기존 WD325AS/AHB 높이 차이는 유지. 다른 가전 파일 수정 없음.

공통 전달: metadata/parts-motion.json은 최종 GLB 실제 노드와 해시를 기록. 기존 정수기 제어기를 보존하며 냉장고 문 규칙을 복사하지 않음.
적용은 정수기 SKU 항목과 GLB만 병합. 전체 viewer.js/remodel.js/인덱스 덮어쓰기 금지. 원격 푸시·운영 배포 안 함.

현재 외관 통과0/30 · 설치 근거 전체검증0/30 · 실제 편집기 통과0/30.
WU923ACB 세부 결과는 ../WU923ACB-review/. 배포 사이트는 샘플 편집기 진입 성공, 검수 GLB 미적용. 로컬4195 connect 실패는 별도 기록.
다음 작업: WD523VCT/VHT 및 WD525 계열의 기존 원본을 공식 사진과 대조하여 순차 수정. WS513SH 조작부 인쇄/후면, WD522MH/MN 색별 제어판 검수 미완료.
''','utf8')
print('30 native sets retained; four SKU web assets synced; per-clone node metadata verified')
