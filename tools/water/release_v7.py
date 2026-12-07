"""Scoped reproducible handoff. Preserves previous preview ZIP and all CAD."""
import json,hashlib,zipfile,struct,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers';D=R/'docs/water';I=R/'integration/water';BASE=R.parent/'housetwin-redesign';version='v7-20261207'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2),'utf8')
old=R.parent/'HouseTwin-water-30-preview.zip';oldsha=sha(old);rows=[];delta={};contracts=[];groups=set();all_assets=[]
with zipfile.ZipFile(old) as z:
 for p in sorted(M.glob('*/metadata/contract.json')):
  m=json.loads(p.read_text('utf8'));sku=m['sku'];folder=p.parent.parent;groups.add(m.get('family',m['geometry_group']));contracts.append(m)
  unchanged=True
  for rel in [f'source/{sku}.f3d',f'source/{sku}.step',f'source/{sku}.blend',f'web/{sku}.glb']:
   f=folder/rel;key=f.relative_to(R).as_posix();assert f.exists();unchanged &= hashlib.sha256(z.read(key)).hexdigest()==sha(f);all_assets.append(dict(path=key,bytes=f.stat().st_size,sha256=sha(f)))
  glb=(folder/'web'/(sku+'.glb')).read_bytes();n=struct.unpack_from('<I',glb,12)[0];g=json.loads(glb[20:20+n]);nodes=[o.get('name') for o in g['nodes']]
  motion=m['motion'];rotation=motion.get('preview_range_deg');vertical=motion.get('vertical_movement',{})
  delta[sku]=dict(file=m['asset']['file'],catalog='catalog/water-purifiers/'+sku+'.json',size_m=[v/1000 for v in ([48,264,188] if m['placement']=='under_sink' else m.get('geometry_envelope_whd_mm',m['dimensions']['value']))],units='m',up='+Y',front='+Z',origin=m['asset']['origin'],geometry_group=m.get('family',m['geometry_group']),finish=m['finish'],water_motion=dict(rotation=dict(node='WaterHeadPivot',axis=[0,1,0],range_deg=rotation,enabled=bool(rotation)),vertical=dict(node='DesktopOutletPivot',travel_mm=vertical.get('travel_mm'),enabled=bool(vertical.get('enabled'))),lower=dict(node='LowerAssembly',enabled=m['placement']=='under_sink'),preview_only=True,use_for_installation_pass=False),parts=nodes,appearance_verified=False)
  rows.append(dict(sku=sku,family=m.get('family',m['geometry_group']),placement=m['placement'],native_geometry='유지' if unchanged else '형상 수정',installation='설치 데이터 보완',web='웹 연결 보완',evidence='근거 대기',appearance_over_90=False,notes='공식 부품·설치 상세 및 방향별 외관 평가 미완료',native_unchanged_vs_preview=unchanged))
 dump(D/'inventory-v7.json',dict(sku_count=len(rows),family_group_candidates=len(groups),verified_unique_geometry_count=None,rows=rows,old_zip_sha256=oldsha,scope='existing 30 only; no new SKU'))
dump(I/'index-delta.json',dict(merge_key='models',models=delta));dump(I/'catalog-delta.json',dict(products=contracts,merge_policy='only listed purifier keys; preserve other products'))
for m in contracts:dump(I/'catalog/water-purifiers'/(m['sku']+'.json'),m)
table=['# SKU별 진행표','', '| SKU | 형상군 후보 | 원본 | 설치 | 웹 | 근거 |','|---|---|---|---|---|---|']
table += ['|'+ '|'.join([r['sku'],r['family'],r['native_geometry'],r['installation'],r['web'],r['evidence']])+'|' for r in rows]
table+=['','형상군 후보 수는 고유 형상 검증 완료 수가 아니다. 색상별 동일성 근거 대조 전에는 단일 형상으로 인증하지 않는다.','기존 원본 30종 유지. 이번 수정은 설치면 선택 및 메타데이터·전달 포맷 보완이며 외관 합격은 0/30.','브라우저: 개발 서버 실행 후 127.0.0.1과 localhost 접속 모두 ERR_CONNECTION_TIMED_OUT. UI 검수 0/30.','대표 최종 GLB 렌더: WD522MC, WU523ACB, WU923ACB, WS511SH, WD325AS. 원본 재생성이 아닌 읽기 전용 검수.','설치 규칙 엔진 자동 검사와 SKU별 공식 설치 조건 완전 검증은 구분한다. 공식 조건 완전 검증 0/30.']
(D/'PROGRESS-v7.md').write_text('\n'.join(table),'utf8')
checkpoint=D/'progress-commits-v7.json'
if checkpoint.exists():
 with (D/'PROGRESS-v7.md').open('a',encoding='utf8') as f:f.write('\n\n## Local commit checkpoint\n\n```json\n'+checkpoint.read_text('utf8')+'\n```\n')
dump(D/'browser-qa-v7.json',dict(status='blocked',browser_ui_verified=False,verified_skus=[],attempts=['http://127.0.0.1:4195/#/c/local-water-qa','http://localhost:4195/#/c/local-water-qa'],server='serve_sync reported listening',error='ERR_CONNECTION_TIMED_OUT',screenshots=[],production_deployed=False))
dump(D/'sales-recheck-v7.json',dict(checked_at='2026-12-07',scope='shortfall recheck; not new checkout',floor_purchase_url='https://www.lge.co.kr/category/water-purifiers?SUB_CATE_ID_PARAM=CT50000095&lineupId=CD00000224',floor_purchase_observed=['WS513SH','WS511SH'],dual_purchase_url='https://www.lge.co.kr/category/water-purifiers?SUB_CATE_ID_PARAM=CT50000096&lineupId=CD00000027',dual_groups_observed=['WU923ACB','WU923AS','WU823AS'],single_url='https://www.lge.co.kr/category/water-purifiers?lineupId=CD00000222',single_observed=['WU523ACB','WU523AWB'],new_eligible_skus=[],shortfall=dict(under_sink=12,floor_standing=18),note='No fabricated/B2B/subscription-only filler. Color counts remain existing SKU evidence.'))
readme='''# HouseTwin 정수기 v7 개발 인계

기준은 기존 30 SKU(데스크20/빌트인8/바닥2). 이전 HouseTwin-water-30-preview.zip은 보존한다. 외관 90점 초과 및 공식 설치 완전 검증은 0/30, 실제 브라우저 검수도 0/30이다. 현재 전달본은 검수 보완 개발본이며 전체 완료본이 아니다.

## 기존 가전과의 비교

G646GBB341.AKOR의 index entry/models merge와 checklist의 sum(weight*fulfillment), 식기세척기의 size_m/origin/front/geometry_group 및 preview motion 구분, 오븐의 products catalog와 base-files/patch 방식을 확인했다. 정수기는 같은 연결 구조에 water_motion과 실물 검증 상태를 분리한다. 문·랙 규칙은 가져오지 않는다.

기존 web index의 file/source만 있던 항목에 catalog,size_m,units,up,front,origin,geometry_group,finish,water_motion,parts를 추가했다. 이전 file 경로와 GLB 노드 이름은 유지한다. 850mm는 미리보기 기본값이며 설치 기준이 아니다. 선택 설치면은 site.selected_surface={id,kind,top_y_mm,bounds_xz_mm:[minX,minZ,maxX,maxZ],evidence}로 저장한다. kind=countertop/floor, evidence=measured/site_verified/scan/unknown. 스캔만으로 설치 통과시키지 않는다.

## 기준 웹과 적용

현재 접근 가능한 개발 편집기는 sibling housetwin-redesign이다. 이 폴더는 Git 저장소가 아니므로 최신 개발 브랜치와 동일하다고 확인할 수 없다. 정확한 기준 파일 SHA256은 integration/water/base-files.json에 기록했다. 다른 브랜치에 무조건 덮어쓰지 않는다.

1. 대상 dist/js/viewer.js 및 remodel.js 해시와 base-files.json을 비교한다. 다르면 자동 적용을 중단하고 정수기 변경만 수동 재배치한다.
2. 백업/작업 브랜치를 확보하고 dist를 작업 디렉터리로 하여 각 patches/*.patch에 git apply --check를 실행한 뒤 적용한다. 전체 viewer.js/remodel.js는 이 웹 ZIP에 포함하지 않는다.
3. web/models/products/water-purifiers/*.glb 및 web/js/water-*.js를 각각 대응 dist 경로로 복사한다. catalog/water-purifiers도 복사한다.
4. index-delta.json의 models 키와 catalog-delta.json의 products를 SKU 기준으로만 병합한다. 다른 가전과 기존 인덱스를 유지한다.
5. 서버의 기존 서비스에 tools/water/water_service.py 및 판정 모듈을 연결한다. serve.py/serve_sync.py는 기존 편집기를 읽는 개발용 진입점이며 운영 배포용 서버 교체 파일이 아니다. HOUSETWIN_BASE로 기존 개발 편집기 경로를 지정한다.
6. 카탈로그 선택, 설치면 적용, 이동, 동작, 결과, 저장/새로고침과 빌트인 숨김·본체 이동을 실제 편집기에서 검수한다. 브라우저 연결 실패 때문에 본 전달본은 해당 검수를 완료 처리하지 않았다.

## 되돌리기

적용 커밋을 되돌리거나 적용 전 백업을 사용한다. patch를 역적용하기 전 git apply -R --check로 후속 변경과 충돌 여부를 확인한다. 제거 대상은 이 패키지가 추가한 정수기 SKU와 water 전용 파일뿐이다. 공유 viewer/remodel이나 전체 인덱스를 이전 버전으로 덮지 않는다.

## 원본과 재출력

원본 ZIP은 models/lg/water-purifiers/<SKU>/source의 F3D/STEP/BLEND와 생성 코드 및 부품 recipe를 보관한다. 개선된 WD325AS는 유지했다. CAD 치수 수정은 기존 F3D를 열어 수정 후 STEP을 내보내고 Blender에서 부품·재질·원점을 보존하여 GLB로 내보낸다. 생성 스크립트는 재현 참고이며 전체 모델을 재생성하라는 지시가 아니다. prepare/expand 일괄 실행은 수동 수정 메타데이터를 덮을 수 있어 피한다.

GLB m / +Y up / +Z front. 빌트인은 상부 기준점과 LowerAssembly 오프셋을 별도 관리한다. 숨김은 렌더링만 바꾸며 판정은 유지한다. 회전축이 추정인 동작은 설치 통과 근거가 아니다.

## QA와 한계

inventory-v7.json 및 PROGRESS-v7.md: SKU별 작업 구분. geometry family는 검증된 고유 형상 수가 아닌 후보 분류다. final-glb-representatives-v7.json: 실제 GLB 입력으로 생성한 5종 방향별 렌더. 점수는 미검수 항목이 있어 null 유지. dimension-audit.json과 공식 출처는 치수 기준점을 별도로 기록한다. WD325AS의 419/460mm는 본체/전체 기준이고 AHB에는 근거 없이 상속하지 않는다.

surface-tests-v7.json 및 기존 자동 검사: 코드 동작 검증. browser-qa-v7.json: 접속 차단. 실물 검증 없음. 공간 적합은 검사한 항목 범위이며 공사 허용만으로 적합으로 승격하지 않는다. 모델별 호스·필수 외장품·정비 치수 등 근거가 없는 값은 계속 확인 필요다.
'''
readme+='\n## v7 confirmed code fixes\n\nDesktopOutletPivot now moves without requiring a built-in WaterHeadPivot. Desktop instance isolation and saved-pose restoration are tested using the actual desktop node layout. Unrelated appliance groups remain untouched. Rotation controls use each contract motion range rather than two hard-coded SKU names. Surface selection is currently manual entry of the actual surface ID and measured boundaries; scene-object picking is not implemented or claimed. Packaged backend loads catalog/water-purifiers when native source folders are absent.\n'
(D/'README-v7.md').write_text(readme,'utf8')
dump(D/'preview-preservation-v7.json',dict(path=str(old),sha256_before=oldsha,sha256_after=sha(old),unchanged=sha(old)==oldsha,source_asset_records=all_assets))
def make_zip(name,items):
 out=R.parent/name;manifest=[]
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for f,rel in sorted(items,key=lambda x:x[1]):
   if not f.is_file():continue
   z.write(f,rel);manifest.append(dict(path=rel,bytes=f.stat().st_size,sha256=sha(f)))
  z.writestr('MANIFEST-SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
 with zipfile.ZipFile(out) as z:assert z.testzip() is None
 return dict(path=str(out),bytes=out.stat().st_size,sha256=sha(out),files=len(manifest))
web=[];sources=[]
for f in (R/'tools/water').glob('*'):
 if f.suffix=='.js':web.append((f,'web/js/'+f.name))
 elif f.suffix=='.py' and not any(k in f.name for k in ['blender','fusion','prepare','expand','refine','package','release','finalize']):web.append((f,'tools/water/'+f.name))
 if f.suffix=='.mjs':web.append((f,'tools/water/'+f.name))
 if f.suffix in ['.py','.js','.mjs']:sources.append((f,'tools/water/'+f.name))
for p in M.glob('*/metadata/contract.json'):
 sku=p.parent.parent.name;web += [(p,'catalog/water-purifiers/'+sku+'.json'),(M/sku/'web'/(sku+'.glb'),'web/models/products/water-purifiers/'+sku+'.glb')]
 sources.append((p,'models/lg/water-purifiers/'+sku+'/metadata/contract.json'))
 for ext in ['.f3d','.step','.blend']:sources.append((M/sku/'source'/(sku+ext),'models/lg/water-purifiers/'+sku+'/source/'+sku+ext))
 for f in (M/sku/'source').glob('*.json'):sources.append((f,'models/lg/water-purifiers/'+sku+'/source/'+f.name))
 for f in (M/sku/'qa').rglob('*'):
  if f.is_file() and f.suffix in ['.json','.png']:web.append((f,f.relative_to(R).as_posix()))
for f in D.rglob('*'):
 if f.is_file() and f.suffix in ['.md','.json'] and f.name!='delivery-v7.json':web.append((f,f.relative_to(R).as_posix()))
for f in [I/'index-delta.json',I/'catalog-delta.json',I/'base-files.json',*(I/'patches').glob('*.patch')]:web.append((f,f.relative_to(R).as_posix()))
sources += [(D/'README-v7.md','README.md'),(M/'shared/expansion-manifest.json','models/lg/water-purifiers/shared/expansion-manifest.json')]
result=dict(version=version,web=make_zip('HouseTwin-water-web-'+version+'.zip',web),source=make_zip('HouseTwin-water-source-'+version+'.zip',sources),native_geometry_unchanged=sum(r['native_unchanged_vs_preview'] for r in rows),metadata_and_web_updated=30,appearance_passed=0,complete_official_installation_verified=0,browser_verified=0,denominator=30,preview_preserved=sha(old)==oldsha)
dump(D/'delivery-v7.json',result);print(json.dumps(result))
