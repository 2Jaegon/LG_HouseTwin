"""Synchronize reviewed assets without replacing shared editor files."""
from pathlib import Path
import json,hashlib,struct,shutil,zipfile
R=Path(__file__).resolve().parents[2]; D=R/'docs/water/completion-30'; I=R/'integration/water'
def read(p):return json.loads(p.read_text('utf8'))
def write(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2),'utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
audit=read(D/'native-audit.json'); assert audit['complete'] and audit['count']==30
materials=read(D/'material-results.json'); assert len(materials)==30
index=read(I/'index-delta.json');catalog=read(I/'catalog-delta.json');contracts=[];rows=[]
for result in materials:
 s=result['sku'];F=R/'models/lg/water-purifiers'/s;c=read(F/'metadata/contract.json');g=F/'web'/(s+'.glb');h=sha(g);assert h==result['glb_sha256']
 c.setdefault('asset',{})['glb_sha256']=h;c['asset']['review_status']='native_reopened; GLB_reimported; appearance_acceptance_pending'
 write(F/'metadata/contract.json',c);write(I/'catalog/water-purifiers'/(s+'.json'),c);contracts.append(c)
 p=F/'metadata/parts-motion.json';motion=read(p);motion.update(controls=c['motion'],glb_sha256=h,physical_motion_path_verified=False);write(p,motion)
 dest=I/'overlay/dist/models/products/water-purifiers'/(s+'.glb');shutil.copy2(g,dest)
 entry=index['models'][s];m=c['motion'];v=m.get('vertical_movement',{})
 entry['glb_sha256']=h;entry['water_motion']={'rotation':{'node':m.get('node'),'axis':m.get('axis'),'range_deg':m.get('preview_range_deg'),'enabled':bool(m.get('preview_range_deg'))},'vertical':v,'lower':{'node':'LowerAssembly','enabled':c['placement']=='under_sink'},'preview_only':True,'use_for_installation_pass':False};entry['appearance_verified']=False
 rows.append({'sku':s,'placement':c['placement'],'source_reopened':True,'material_modified':bool(result['material_edits']),'geometry_modified_this_batch':False,'appearance_score':47.5 if s=='WU923ACB' else None,'appearance_pass':False,'installation_full_verified':False,'editor_pass':False,'status':['설치 데이터 보완','웹 연결 보완','근거 대기']+(['재질 수정'] if result['material_edits'] else ['형상·재질 유지']),'glb_sha256':h,'remaining':['공식 동일 방향 다면 사진 대조','후면 연결부·회전축 및 정비 공간 근거','최종 GLB를 실제 개발 편집기에서 검수']})
 write(F/'qa/completion-30/handoff-status.json',rows[-1])
catalog['products']=contracts;write(I/'catalog-delta.json',catalog);write(I/'index-delta.json',index)
for p in (R/'tools/water').glob('water-*.js'):shutil.copy2(p,I/'overlay/dist/js'/p.name)
base=R.parent/'housetwin-redesign/dist';checks=[]
for r in read(I/'base-files.json'):
 p=base/r['path'];checks.append({'path':r['path'],'expected':r['base_sha256'],'actual':sha(p) if p.exists() else None,'matches':p.exists() and sha(p)==r['base_sha256']})
write(D/'patch-base-check.json',checks)
write(D/'inventory.json',{'denominator':30,'material_modified':sum(r['material_modified'] for r in rows),'native_reopened':30,'appearance_pass':0,'installation_full_verified':0,'actual_editor_pass':0,'products':rows})
write(D/'editor-result.json',{'status':'environment_blocked','browser_pass':False,'tested_asset_build':None,'fail_stage':'connect/browser tool initialization','details':'Current browser createBrowserTab timed out and reset; prior isolated localhost:4195 connect timeout. Supplied production refrigerator catalog was previously visible but does not contain this reviewed asset build. No editor pass inferred from node or service tests.','security_settings_changed':False})
readme='''# HouseTwin 정수기 30종 원본·웹 변경분

대상: 데스크형 20 / 빌트인형 8 / 바닥형 2. 냉장고 G646GBB341의 단위·축·SKU 연결·인스턴스 제어 형식 재사용.
이번 작업은 30종 Fusion F3D와 STEP 재열기, Blender/최종 GLB 재가져오기, 25종 sRGB→선형 재질 입력 수정입니다. 형상과 부품 경계는 보존했습니다. 5종 재질은 유지했습니다. 렌더는 최종 GLB에서 생성했습니다.
이 전달본은 외관·설치·실제 편집기 전체 검수 완료본이 아닙니다. 외관 통과 0/30, 설치 근거 전체 검증 0/30, 실제 편집기 통과 0/30. WU923ACB는 확인 점수 47.5/100, 미검수 15점으로 불합격입니다. 나머지는 필수 공식 비교 사진이 부족해 총점을 부여하지 않았습니다. 단순한 조작부·후면 형상은 추후 공식 사진 대조와 수정이 필요합니다.

## 적용
기존 파일과 프로젝트를 백업하십시오. GLB는 index-delta.json의 file 경로에 복사하고, index/catalog는 SKU 키별로 병합하십시오. 전체 인덱스를 교체하지 마십시오. metadata의 GLB SHA-256을 확인하십시오. 단위 m, GLB Y-up, 전면 +Z를 유지합니다.
integration/water/patches는 공유 viewer/remodel에 필요한 변경분입니다. docs/water/completion-30/patch-base-check.json과 base-files.json의 기준 해시를 비교하여 일치할 때만 적용하십시오. 다르면 문맥을 비교해 정수기 변경만 병합하십시오. ZIP에는 전체 viewer.js/remodel.js를 넣지 않았습니다.
tools/water의 서비스·규칙·제어 모듈은 정수기 전용입니다. 실행 환경은 기존 tools/water/serve_sync.py 및 setup_editor.py를 참고하십시오. setup_editor.py는 격리 사본 생성용이며 현재 풍부한 index-delta를 다시 생성할 때 덮어쓰지 않도록 주의하십시오. 배포/병합은 수행하지 않았습니다.
기존 GLB 노드를 그대로 유지합니다. 상부와 LowerAssembly를 한 SKU 상태로 저장하고 하부만 독립 이동합니다. 숨김은 표시만 바꾸며 설치 검사 입력은 유지합니다. 실제 선택 상판 또는 바닥으로 높이를 정하고 기본 850mm를 설치 기준으로 쓰지 마십시오.

## 판정과 동작
WU923ACB 싱크볼 Ø28/링 Ø52/하부 고정 여유 102×70은 별개 항목입니다. 101×70, 102×69 불가 / 102×70은 해당 항목만 통과합니다. 급수·전원·배수·정비·실경로는 별개입니다. 숫자가 없는 교체 공간을 추정해 통과시키지 않습니다.
추가 6개 빌트인 SKU의 공식 전체 180°와 WD523VCT 최대 70mm 상하 이동을 연결했습니다. 영점·실제 축/궤적이 검증되지 않아 동작 미리보기이며 설치 간섭 통과 증거가 아닙니다. 세척수 회전은 음용부 범위를 상속하지 않습니다. WD523VHT에 70mm를 복사하지 않았습니다.
수도 연결·저장 방식·배수는 별도 데이터입니다. 핀/실제 호스 경로 미확인은 확인 필요입니다. 상판형/바닥형에는 빌트인 타공 검사를 강요하지 않습니다. 구매 버튼 텍스트 재확인은 캐시 가능성이 있으며 주문 완료나 재고 보증이 아닙니다.

## 검수와 복원
python -m unittest discover -s tools/water -p "test_*.py"
node tools/water/test_actual_glb_controls.mjs
python tools/water/test_all_sku_service.py
자동 검사는 실제 편집기 통과와 별개입니다. 실제 개발 편집기에서 카탈로그→배치→선택 인스턴스 제어→하부 이동/숨김→판정→저장/새로고침을 캡처와 빌드 해시로 확인해야 합니다. 현재 브라우저 접속 장애로 미검수입니다.
되돌리기: 이번 30개 SKU 항목/GLB와 정수기 전용 모듈만 백업으로 복원하고 적용한 공유 파일 패치만 역적용하십시오. 다른 가전은 건드리지 않습니다.
재출력: 형상 변경은 기존 F3D 수정→STEP 출력·재열기→Blender 재질/축/가동부→GLB 재가져오기. 재질만 변경하면 Blender에서 수정합니다. 소스와 웹 ZIP의 manifest.json은 각 파일 SHA-256을 제공합니다.
'''
(D/'README.md').write_text(readme,'utf8')
(D/'PROGRESS.md').write_text('# 30종 체크포인트\n\n이전 커밋 8b5e46f6. 이번 실제 수정: 재질 25/30, 형상 0/30. F3D/STEP 재열기 30/30, BLEND/GLB 재열기 30/30.\n외관 통과 0/30 · 설치 근거 전체 검증 0/30 · 실제 편집기 통과 0/30.\n다음 시작 SKU WD523VCT: 공식 다면 사진과 조작부 인쇄 확보 후 현재 단순 형상 수정. WD325AS/AHB 치수 기준점 차이 유지. WU923ACB 미검수 하부 외관·후면·축 근거 확보.\n30 SKU 상세는 inventory.json, 자동 검사 결과는 service-tests.json 및 glb-controller-tests.json 참조. 원격 푸시·운영 배포 없음.\n','utf8')
print('Synchronized 30 contracts, node metadata, catalog deltas and GLBs; preserved shared editor files')
