"""Two portable, independently hashed archives. Never includes user databases or settings."""
from research import *
from zipfile import ZipFile,ZIP_DEFLATED
import subprocess
BUILD_DATE='2026-12-04'
BUILD_TAG='20261204'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    final=ROOT.parent/('output/lg-dishwashers-'+BUILD_TAG);final.mkdir(parents=True,exist_ok=True)
    inv=json.loads((ROOT/'docs/dishwashers/inventory.json').read_text('utf8'))
    browser=json.loads((ROOT/'docs/dishwashers/web-qa/browser-results.json').read_text('utf8'))
    glb=json.loads((ROOT/'docs/dishwashers/glb-tests.json').read_text('utf8'))
    assert browser['completed_skus']==21 and len(browser['records'])==21 and all(x['passed'] for x in browser['records'])
    assert glb['passed'] and glb['glb_count']==63
    toe=json.loads((ROOT/'docs/dishwashers/web-qa/toe-20261204/results.json').read_text('utf8'));site=json.loads((ROOT/'docs/dishwashers/web-qa/site-20261204/results.json').read_text('utf8'));unit=json.loads((ROOT/'docs/dishwashers/site-rules-tests.json').read_text('utf8'))
    assert toe['passed'] and toe['case_count']==24 and site['passed'] and site['case_count']==30 and unit['passed']
    preservation=json.loads((ROOT/'docs/dishwashers/site-fact-audit.json').read_text('utf8'));assert preservation['passed'] and preservation['contracts']==21 and preservation['glbs']==63
    release=json.loads((ROOT/'docs/dishwashers/site-release-audit.json').read_text('utf8'));assert release['passed'] and release['actual_editor_skus']==21
    assert not browser['errors'] and not browser['failed_requests']
    groups=json.loads((OUT/'shared/geometry-groups.json').read_text('utf8'))
    visual=json.loads((ROOT/'docs/dishwashers/visual-review.json').read_text('utf8'))
    assert visual['open_interior_gate_passed'] and visual['open_target_met_skus']==21
    optimization=json.loads((ROOT/'docs/dishwashers/optimization-tests.json').read_text('utf8'))
    assert optimization['passed'] and optimization['glb_count']==63 and not optimization['geometry_decimated']
    for row in optimization['records']:assert sha(OUT/row['sku']/'web'/f"{row['sku']}-{row['kind']}.glb")==row['sha256']
    for row in browser['records']:assert sha(OUT/row['sku']/'web'/f"{row['sku']}-interactive.glb")==row['final_served_interactive_glb_sha256']
    facts=json.loads((ROOT/'docs/dishwashers/interior-fact-audit.json').read_text('utf8'))
    assert facts['passed'] and facts['installation_fact_changes']==0 and facts['physical_unknowns_filled']==0
    for row in facts['records']:assert sha(OUT/row['sku']/'metadata/contract.json')==row['contract_sha256']
    native=json.loads((ROOT/'docs/dishwashers/native-source-tests.json').read_text('utf8'))
    assert native['passed'] and native['native_reopens']==28
    for row in native['records']:assert sha(ROOT/row['file'])==row['sha256']
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    summary={'date':DATE,'git_HEAD_at_packaging':head,'branch':'dishwasher/21-skus-20261202','registered_skus':21,'asset_modified_skus':inv['modified'],'asset_new_skus':inv['new'],'unmodified_skus':inv['unmodified'],'held_product_evidence_skus':0,'held_physical_motion_or_complete_installation_skus':21,'source_assembly_groups':len(groups),'unique_visual_geometry_count':glb.get('unique_geometry_count'),'manufacturer_unique_geometries':None,'door_and_rack_web_qa_skus':21,'official_rules_linked_skus':21,'actual_housetwin_editor_qa_skus':21,'live_hownee_chat_verified_skus':0,'hownee_shared_result_adapter_tested':True,'visual_target_status':'See visual-review.json; a working preview is not automatic 90-point appearance approval.','production_deployed':False,'pushed':False,'merged':False}
    summary.update(date=BUILD_DATE,evidence_snapshot_date=DATE,closed_visual_target_met_skus=visual['closed_target_met_skus'],open_visual_target_met_skus=visual['open_target_met_skus'],both_visual_target_met_skus=visual['both_target_met_skus'],held_visual_90_point_target_skus=21-visual['both_target_met_skus'],overall_status=f"interactive web preview delivered; open appearance target {visual['open_target_met_skus']}/21; physical installation needs verification")
    summary.update(site_rules_date=BUILD_DATE,site_rule_cases=unit['case_count'],toe_web_cases=toe['case_count'],site_web_cases=site['case_count'],toe_web_skus=3,site_web_skus=2,actual_hinge_verified_skus=0,cabinet_datum_web_cases=2)
    dump(ROOT/'docs/dishwashers/delivery-summary.json',summary)
    readme=f'''# LG 빌트인 식기세척기 21종 웹 전달 작업본

{BUILD_DATE} 제작 / 제품 스펙·순위 기준 {DATE} / 설치 자료 추가 확인 {BUILD_DATE} / 브랜치 `{summary['branch']}` / 패키징 기준 커밋 `{head}`.
냉장고 전달 구조를 따라 웹 ZIP과 편집 원본 ZIP을 분리했다. 운영 배포·푸시·병합은 하지 않았다.

## 집계와 실제 검수 범위

- 등록 21 SKU / 기존 자산 수정 {inv['modified']} / 신규 {inv['new']} / 그대로 0 / 제품 자료 보류 0.
- 편집 원본 조립 그룹 {len(groups)} / 재질·메타데이터를 제외한 고유 시각화 형상 {glb.get('unique_geometry_count')} / 제조사 실제 고유 형상 수 미확인.
- 문·래크 실제 웹 검수 21 / 개별 공식 규칙 연결 21 / 실제 HouseTwin 편집기 검수 21.
- 실물 힌지·최대각·랙 이동·완전한 현장 설치 확정은 21종 모두 확인 필요. 실물 설치 보증이 아니다.
- 하우니용 어댑터, 배치/맞춤장, Service.results의 같은 판정 결과는 코드로 비교했다. 실제 하우니 대화 UI는 현재 로컬 편집기에 없어 대화 연동 완료로 집계하지 않았다.
- 닫힘 외관 90점 이상 {visual['closed_target_met_skus']}/21, 열림 외관 90점 이상 {visual['open_target_met_skus']}/21. 사진 대조에 대한 정성 평가이며 제조사 승인·실물 정확도 비율이 아니다. 점수·감점은 `docs/dishwashers/visual-review.json`, 공식 정면/열림 대조와 개선 전후 이미지는 `docs/dishwashers/visual/`를 읽는다.

## 12월 4일 현장 설치 판정 추가

벽 몰딩과 하부장 걸레받이, 다리 높임 후 재검사, 급수/배수 연결점·경유 경로·길이/연장·높이, 콘센트 점유/회로 공유, 상부 인덕션 부속·환기, 래크·정비 인출·구간별 반입을 실제 입력과 실행 판정에 연결했다. 공사 허용 범위만으로 적합 처리하지 않는다. 항목별 공간 적합/추가 작업 필요/현재 조건 불가/확인 필요와 입력 근거·비교값·사유·실측 지점·선행 작업을 반환한다.

실제 힌지 축·각도별 경로는 추가 검토한 LG 자료에서 확인하지 못해 null을 유지했다. 도표 절단 판독과 실제 궤적 승인을 구분했다. 모델별 호스/연장/연결 높이와 전용 회로 필수 여부도 근거 없이 채우지 않았다.

일반형·낮은형 걸레받이 웹 {toe['case_count']}사례/3 SKU, 추가 현장 조건 웹 {site['case_count']}사례/2 SKU, 새 경계·미확인 단위 검증 {unit['case_count']}사례. 상세 근거·입력·판정 계약은 `docs/dishwashers/INSTALLATION-HANDOFF-20261204-KO.md`, 실행 규칙은 `tools/dishwashers/dishwasher_rules.json`, 샘플은 `docs/dishwashers/site-samples.json`을 읽는다. 기존 21종 개폐 웹 회귀도 최종 웹에서 다시 확인했다. GLB·편집 원본과 계약 사실은 이전 전달 커밋과 같으며 `site-fact-audit.json`으로 검증했다.

## 기존 열린 내부 보완

DUE4BGL1E의 공식 빈 내부·측면·인출 사진부터 대조했다. 평평한 문 안쪽을 프레스된 오목 면으로 바꾸고 중앙 세제/린스 모듈, 잠금부, 스팀 적용 모델의 4개 노즐을 분리했다. 바스켓은 굴곡 바닥·성긴 측벽 와이어·플레이트 지지대·휠과 포크·중앙 또는 넓은 손잡이·높이 조절부를 구성했다. 2단 수저통, 3단 수저 선반, 컵 선반, 사이드랙, 글라이드·조명 차이를 유지했다. 내통 프레스 면·롤드 입구·상단 분사부·하단 로터·필터도 추가했다.

문과 하단 래크의 열린 지지 높이는 사진 기반 미리보기로 보완했다. 실제 축과 경로를 알아낸 것이 아니다. motion.preview 안의 값만 바뀌었으며, 사실/설치 필드·출처·null은 이전 전달 커밋과 동일함을 interior-fact-audit.json으로 확인했다. 문 하단이 축 아래로 내려오는 부분과 래크 손잡이·수저통·분사부까지 미리보기 검사 외곽에 포함했다.

공식 열린 정면과 현재 원근 정면, 개선 전후 사선 이미지를 함께 제공한다. 평가한 렌더와 공식 사진의 SHA-256을 interior-assessments.json에 연결해 이미지가 바뀌면 다시 평가해야 한다. 닫힘의 기존 미달 2종(DUB61TBE 88점, DUE6PFL3E 89점)은 이번에도 이전 점수를 유지했다.

## 웹 ZIP 구성

`models/lg/dishwashers/<SKU>/web/`: 닫힘·인터랙티브·실제 열린 상태 GLB 각 1개, 총 63개.
`metadata/contract.json`: 정확 판매코드·색상·형상 그룹·동작·공식 설치 규칙·문서 버전/페이지·불확실성.
`shared/references/`: 고객지원에서 실제 연결된 PDF 설명서 원본, 설치 가이드, 기준면을 확인한 도면. 동영상 등을 포함한 대용량 오프라인 설명서 ZIP은 원본 저장소에 보존하며 웹 ZIP에서는 제외했다. 해당 URL·파일 해시는 SKU 출처 기록과 source-availability.json에 남겼다.
`integration/dishwashers/index-delta.json`: 대상 21개 키만 담은 인덱스 병합분.
`integration/dishwashers/patches/`: 실제 로더·편집기·선택 패널·로컬 서버 수정분.
`tools/dishwashers/`: 제어 모듈·판정 함수·로컬 서비스 어댑터·적용/되돌리기·검수 코드.
`docs/dishwashers/`: 테스트·실제 웹 스크린샷·외관 평가·이 문서.
`SHA256-MANIFEST.json`: ZIP 안 실제 파일의 SHA-256. LFS 포인터는 포함하지 않았다.

## 개발자 적용

기존 `housetwin-redesign` 개발 체크아웃을 대상으로 한다. 기존 Python 가상환경, 로컬 백엔드와 Three.js 0.160.0을 사용한다. 패키지 설치나 환경 설정 변경을 자동 실행하지 않는다.

1. 웹 ZIP을 새 작업 디렉터리에 푼다. 원본 ZIP은 필요할 때 같은 루트에 푼다.
2. 실행 중인 개발 서버를 종료하고, 웹 ZIP 루트에서 다음 명령을 실행한다.

```powershell
python -X utf8 tools/dishwashers/apply_local.py --web-root "C:\\작업경로\\housetwin-redesign"
```

기존 `models/products/index.json`의 대상 키만 병합한다. DUE6BGE 키와 기존 다른 제품 키는 보존하며, 전체 카탈로그 JSON을 덮어쓰지 않는다. 냉장고·인덕션 파일을 복사하거나 수정하지 않는다. 원래 `DUE6BGE.glb`도 남겨 둔다. 새 정적 경로는 `models/products/lg-dishwashers/<SKU>-interactive.glb`이다.
코드 앵커 또는 적용 이후 파일 해시가 다르면 해당 파일을 임의 덮어쓰지 않고 중단한다. 새 서버 모듈은 원래 LocalService의 좁은 확장이고 모든 상태 저장은 Service 메서드에서 처리한다.

3. 대상 개발 체크아웃에서 기존 `start-local.ps1`로 서버를 실행한다. 기존 `.env.local`의 호스트/포트를 사용한다. 이번 실제 검수 주소는 `http://127.0.0.1:4190/#/c/local-dishwasher-qa`이며 합성 도면이다. 사용자의 실제 주방이 아니다.
4. 제품을 배치하고 선택 패널에서 문·래크, 현장 입력, 통합 설치 결과 네 구역을 확인한다.

## 되돌리기

적용한 ZIP 루트의 `tmp/dishwasher-web-backup/`과 `docs/dishwashers/local-apply.json`은 해당 적용에서 새로 생성되므로 보존한다.

```powershell
python -X utf8 tools/dishwashers/apply_local.py --web-root "C:\\작업경로\\housetwin-redesign" --rollback
```

이번 적용 이후 외부 수정이 없는 파일만 복원하고 대상 인덱스 키만 되돌린다. 다른 팀원이 수정한 파일은 해시 충돌로 남겨 수동 검토하도록 표시한다. 전체 디렉터리 삭제나 카탈로그 교체를 하지 않는다.

## 단위·좌표·개폐

Fusion 표시·공식 파라미터는 mm(API 내부는 cm), X 오른쪽 / -Y 앞 / Z 위. 현재 Fusion STEP 내보내기는 cm로 단위를 선언하며 Fusion에서 다시 열어 같은 실제 크기를 확인했다. STEP 숫자에 임의로 0.001을 곱하지 않는다. 실제 웹 변환은 mm로 내보낸 Fusion OBJ를 Blender에서 0.001로 단 한 번 변환한다. glTF는 m / +Y 위 / +Z 앞 / 바닥 중앙 원점이다. 웹에서 재축척하지 않는다. 공식 닫힌 외형은 모두 598×815×567mm이며 핸들 포함/다리 초기 상태의 세부 기준은 확인 필요이다.
평면 yaw=0은 +X 정면, yaw=PI/2는 +Z 정면. 기존 HouseTwin 규약 `rotationY=PI/2-yaw`를 유지한다. 문은 하단 X축으로 앞으로 내려온다. 냉장고 축이나 좌우 반전 규칙을 사용하지 않았다.
`DoorHinge`, `Rack_lower`, `Rack_upper`, 해당 SKU의 `Rack_cutlery`를 개별 제어한다. GLB 애니메이션 DoorOpen/Rack_* 및 해당 SKU의 AutoDry를 포함한다. 기본 미리보기 90°, 랙 잠금 해제 85°, 자동 건조 10°와 인출량은 **시각화 추정**이다. 공식 실제값은 null이며 설치 통과의 근거가 아니다. 자동 건조가 없는 DUB61TBE에는 AutoDry가 없다.
문 각도·각 랙·모드는 placement_id별로 저장한다. 두 대를 놓아도 상태를 공유하지 않는다. 이동·회전·저장·새로고침 복원을 실제 편집기에서 확인했다. 동시 상태/위치 쓰기는 직렬화하여 이전 위치 덮어쓰기를 방지한다. 문·래크 슬라이더에 포커스가 있거나 저장이 진행 중이면 주기 갱신을 보류하고 새 입력보다 오래된 응답을 적용하지 않는다. 2.3초 조작 중지 후 값·포커스 보존도 검사했다.

웹용 GLB는 같은 조립부·재질의 강체 메시만 묶었다. 편집 BLEND의 개별 파트는 유지했다. 삼각형·정점 수, 월드 정점 위치, 저장 후 재열기의 모든 정점/법선, 문·래크 클립을 확인했다. 형상을 줄이는 간소화는 하지 않았다. optimization-tests.json에 파일별 전후 메시 수·해시·최대 정점 오차를 남겼다.

## 판정 규칙과 적용 순서

`tools/dishwashers/installation.py` 한 함수가 화면 배치 / 문·래크 간섭 / 설치 조건 / 반입을 나눈다. 배치와 맞춤장은 이 결과를 읽으며 하우니 어댑터도 같은 결과를 반환한다. LLM이 새 판정을 만들지 않는다.
확인된 필수 위반은 불가, 근거·실측 누락은 확인 필요, 공식 허용 조치는 조건부, 확인된 검사 통과는 검사한 항목 기준 적합이다.
표준 도면 600~605 / 815~880 / 깊이 최소600mm를 각 SKU에 연결된 설명서의 실제 페이지로 보존했다. 598~600 폭과 532~600 깊이의 계열 가이드는 별도 대체 시공 조건이다. 600은 표준 우선, 598은 좁은 폭 조건, 567은 호스 주의 구간 우선이다. 550은 일괄 불가/적합으로 처리하지 않는다. 정확 SKU의 대체 시공 근거, 실제 호스 경로와 필요한 사전 동의가 없으면 확인 필요이다.
낮은 타입의 걸레받이120+다리20→최소835mm는 해당 예시 구성에서만 적용한다. 전면선 후퇴·두께로 걸레받이 외곽을 만들고 현재 제품 좌표로 변환해 미리보기 문 경로와 비교한다. 랙도 전체 선형 인출 외곽을 비교한다. 실제 기구 경로가 없으면 충돌이 보이지 않아도 적합으로 바꾸지 않는다.
590mm는 공통 측면 도면의 제품 전면 수직선부터 열린 문 최전단 점선까지의 문 공간이다. 모든 SKU의 실제 손잡이·랙·사람 공간 한계로 복사하지 않았다.
양측 나사 고정과 측판·상판 상태를 독립 입력으로 받는다. 호스는 경유점을 이은 실제 경로 길이로 계산한다. 5m 정책은 기본 호스 길이에 가산하거나 급수에 복사하지 않는다. 수압과 전원은 개별 설명서의 해당 페이지 값만 연결한다. 포장·반입·인덕션 상부 조합·가려진 설비는 자료 누락 시 확인 필요이다.

## 편집 원본과 재실행

원본 ZIP의 `models/lg/dishwashers/groups/DW-*/source/`에 그룹별 실제 F3D·STEP·BLEND 및 mm OBJ가 있다. `shared/geometry-groups.json`과 SKU 계약으로 연결한다.
Fusion 문서의 W/H/D는 공식값 파라미터로 기록했다. 재구성 솔리드의 외형을 자동 구동하는 공장용 설계는 아니다. 치수 변경은 recipe를 수정해 Fusion 스크립트로 다시 만들거나 Fusion에서 개별 솔리드를 편집한다. 기존 파일의 원본은 이 작업에서 수정하지 않았다.
Fusion 연결 도구에서 `tools/dishwashers/fusion_build.py`의 run을 실행해 F3D/STEP/mm OBJ를 생성한다. 사용자의 기존 문서는 수정하지 않고 새 문서를 만들며 이 작업 문서만 닫는다.

```powershell
& "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b --python tools/dishwashers/blender_build.py
python -X utf8 tools/dishwashers/test_installation.py
node tools/dishwashers/optimize_web.mjs
node tools/dishwashers/verify_glb.mjs
```

원본과 GLB를 함께 다시 검수한다. 웹 회귀 스크립트의 `local-dishwasher-qa`는 전용 합성 검수 도면이며 실제 프로젝트를 지우거나 바꾸지 않는다. 비교 이미지/로그는 실제 도구 실행 산출물이다. Blender의 사용자 썸네일 캐시 저장 오류는 있었으나 전달 BLEND·GLB 저장과 재열기 검수에는 통과했다. 원본 프로그램 설치·설정 변경은 하지 않았다.
'''
    (ROOT/'docs/dishwashers/README-KO.md').write_text(readme,'utf8')
    for sku in ORDER:
        m=json.loads((OUT/sku/'metadata/contract.json').read_text('utf8'))
        txt=f"# {sku}\n\n{m['full_model_code']} / {m['finish']['name']} / {m['outer_dimensions_mm']} mm.\n\n형상 {m['geometry_group']}, 원본 ../groups/{m['geometry_group']}/source/ (SKU 폴더에서 shared 맵 참조).\n공식 자료 {m['sources']['product']['url']}\n\n문·래크 실제 경로와 최대각은 미확인. metadata/contract.json의 null·사유·다음 확인 방법을 읽는다. 웹 GLB의 동작은 시각화 추정이며 설치 적합 근거가 아니다. 전체 적용·되돌리기·QA는 docs/dishwashers/README-KO.md를 읽는다.\n"
        (OUT/sku/'README-KO.md').write_text(txt,'utf8')
    web=[];source=[]
    for p in OUT.rglob('*'):
        if not p.is_file() or p.name.startswith('.') or p.suffix in ['.blend1','.blend2']:continue
        rel=p.relative_to(OUT)
        if 'manuals' in rel.parts and any(q.is_dir() and p.is_relative_to(q) for q in (OUT/'shared/references/manuals').iterdir()):continue
        if 'groups'==rel.parts[0]:
            if 'source' in rel.parts or p.name=='recipe.json':source.append(p)
            elif 'qa' in rel.parts and p.suffix in ['.json','.png']:web.append(p)
        elif rel.parts[0]=='shared':
            if p.suffix=='.zip':continue
            web.append(p)
            if p.name=='geometry-groups.json':source.append(p)
        else:
            web.append(p)
            if 'metadata' in rel.parts or p.name in ['README-KO.md','evidence.json']:source.append(p)
    for p in (ROOT/'tools/dishwashers').glob('*'):
        if p.is_file() and p.suffix in ['.py','.js','.cjs','.mjs','.json']:web.append(p);source.append(p)
    web.extend(p for p in (ROOT/'integration/dishwashers').rglob('*') if p.is_file())
    web.extend(p for p in (ROOT/'docs/dishwashers').rglob('*') if p.is_file() and p.name not in ['local-apply.json','packages.json','portable-smoke.json'] and p.suffix not in ['.html','.txt'] and not p.name.startswith(('.','editor-','failure')))
    source.extend(ROOT/'docs/dishwashers'/name for name in ['README-KO.md','inventory.json','service-tests.json','interior-fact-audit.json','interior-assessments.json','visual-review.json','INSTALLATION-HANDOFF-20261204-KO.md','site-samples.json','site-rules-tests.json','toe-tests.json','site-fact-audit.json','site-release-audit.json'])
    availability=[]
    for p in (OUT/'shared/references/manuals').glob('*.zip'):
        availability.append({'file':p.relative_to(ROOT).as_posix(),'sha256':sha(p),'bytes':p.stat().st_size,'in_web_zip':False,'retained_in_repository':True,'download_url':'https://gscs-b2c.lge.com/downloadFile?fileId='+p.stem,'reason':'대용량 동영상/오프라인 설명서. 연결된 실제 PDF 원본은 웹 ZIP에 포함.'})
    availability_path=ROOT/'docs/dishwashers/source-availability.json';dump(availability_path,availability);web.append(availability_path)
    three=ROOT/'tools/modeling/viewer/node_modules/three'
    for rel in ['package.json','LICENSE','build/three.module.js','examples/jsm/loaders/GLTFLoader.js','examples/jsm/exporters/GLTFExporter.js','examples/jsm/utils/TextureUtils.js','examples/jsm/utils/BufferGeometryUtils.js']:
        web.append(three/rel)
    packages=[]
    for name,files in [(f'LG-dishwashers-21-web-{BUILD_TAG}.zip',web),(f'LG-dishwashers-21-editable-{BUILD_TAG}.zip',source)]:
        files=sorted(set(files));rows=[]
        for p in files:
            b=p.read_bytes();assert not b.startswith(b'version https://git-lfs.github.com/spec/v1'),p
            rows.append({'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
        start_here=readme.encode('utf8');rows.append({'path':'START-HERE-KO.md','bytes':len(start_here),'sha256':hashlib.sha256(start_here).hexdigest()})
        dest=final/name
        with ZipFile(dest,'w',ZIP_DEFLATED,compresslevel=6) as z:
            for p in files:z.write(p,p.relative_to(ROOT).as_posix())
            z.writestr('START-HERE-KO.md',readme);z.writestr('SHA256-MANIFEST.json',json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
        with ZipFile(dest) as z:
            assert z.testzip() is None
            for row in rows:assert hashlib.sha256(z.read(row['path'])).hexdigest()==row['sha256'],row['path']
        packages.append({'file':str(dest),'bytes':dest.stat().st_size,'sha256':sha(dest),'entries':len(rows)+1,'all_payload_hashes_verified':True})
    dump(ROOT/'docs/dishwashers/packages.json',{'packages':packages,'summary':summary});dump(final/'delivery-summary.json',{'packages':packages,'summary':summary})
    print(json.dumps({'packages':packages,'summary':summary},ensure_ascii=False))

if __name__=='__main__':main()
