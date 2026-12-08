"""Package only oven changes and verified outputs; never ships existing full catalog or user DB."""
from research import *
import subprocess,zipfile,shutil
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 browser=json.loads((D/'web-qa/browser-results.json').read_text('utf8'));native=json.loads((D/'native-source-tests.json').read_text('utf8'));glb=json.loads((D/'glb-tests.json').read_text('utf8'));visual=json.loads((D/'visual-review.json').read_text('utf8'))
 assert len(browser['records'])==20 and not browser['errors'] and not browser['failed'];assert native['passed'] and glb['passed'] and glb['glb_count']==20
 planner=json.loads((D/'web-qa/planner-browser-results.json').read_text('utf8'));assert planner['passed'] and len(planner['records'])==40 and not planner['errors'] and not planner['failed'];assert visual['closed_target_met']==visual['open_target_met']==20 and visual['held']==0;assert (D/'검수보고서-외관개선2차.pdf').exists()
 assert planner['mobile_viewport'].get('wall_recommendation_applied') and planner['mobile_viewport'].get('hownee_question_answer_tested');assert json.loads((D/'web-qa/site-color-height.json').read_text('utf8')).get('unsaved_site_input_survives_external_update_and_poll')
 shared=json.loads((D/'web-qa/shared-verdict-browser-results.json').read_text('utf8'));assert shared['passed'] and len(shared['records'])==20 and not shared['errors']
 layout=json.loads((D/'report-layout-tests.json').read_text('utf8'));assert layout['visual_review_passed'] and layout['checked_pdf_sha256']==sha(D/'검수보고서-외관개선2차.pdf')
 for row in browser['records']:assert sha(M/row['sku']/'web'/(row['sku']+'.glb'))==row['exact_source_glb_sha256']
 for row in native['records']:assert sha(M/row['sku']/'source'/(row['sku']+'.blend'))==row['native_source_sha256']
 for row in visual['records']:assert sha(M/row['sku']/'web'/(row['sku']+'.glb'))==row['web_glb_sha256'] and sha(M/row['sku']/'source'/(row['sku']+'.blend'))==row['native_source_sha256']
 head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip();groups=json.loads((M/'shared/geometry-groups.json').read_text('utf8'))
 summary={'date':DATE,'revision':2,'branch':'oven/20-skus-20261203','packaging_base_commit':head,'catalog_skus':20,'new_visual_group_representatives':9,'reused_visual_group_variants':11,'asset_held_skus':0,'unique_visual_geometry_groups':9,'manufacturer_geometry_equivalence_verified':False,'door_open_close_editor_tested':20,'official_mechanism_numeric_verified':0,'installation_contracts_linked':20,'actual_editor_tested':20,'closed_appearance_target_met':visual['closed_target_met'],'open_appearance_target_met':visual['open_target_met'],'appearance_held':visual['held'],'appearance_review_type':'agent visual self-review; exact-SKU official photos/manual diagrams; not third-party certification','physical_installation_held':20,'live_hownee_ui_tested':20,'whole_kitchen_or_wall_recommendation_ui_tested':20,'whole_kitchen_ui_cases':20,'single_wall_ui_cases':20,'production_deployed':False,'pushed':False,'merged':False,'delivery_classification':'Appearance self-review target met; interactive reconstruction previews; physical mechanism/installation remains unverified.'}
 summary.update(shared_installation_verdict_ui_skus=20,unsaved_site_input_preservation_ui_passed=True,mobile_recommendation_and_hownee_passed=True)
 dump(D/'delivery-summary.json',summary)
 readme=f'''# HouseTwin LG 광파오븐 20종 개발 전달본

{DATE} / 브랜치 `oven/20-skus-20261203` / 패키징 기준 커밋 `{head}`.

## 제작·검수 범위

20 SKU의 GLB와 BLEND를 만들었다. Fusion F3D·STEP은 사진 대조로 나눈 9개 시각화 그룹을 사용한다. 대표 신규 형상 9, 그룹 재사용 변형 11, 자산 보류 0이다. 제조사의 실제 부품·힌지 공용화를 인증한 수가 아니다.

실제 HouseTwin 개발 편집기에서 카탈로그 색상/SKU 선택, 캔버스 배치, 닫힘·45도·90도 문 동작, 별도 인스턴스, 위치·회전 저장, 새로고침 복원 20 SKU를 확인했다. 대표 MLJ39HW / MZ941CLCAT / MZ3217BGS부터 검수했다. 검수 도면은 합성 공간이다.

공식 개폐 수치 확인 0 / 설치 계약 연결 20 / 실제 편집기 검수 20. 축·최대각·축 이동·실제 열린 문 돌출은 null이다. 90도 수동 열림과 SKS 10도 자동 초기 열림은 사진 기반 미리보기다. 자동 초기와 완전 열림은 별도 상태이며 제조사 이동량을 뜻하지 않는다.

외관 목표 90점 중 닫힘 통과 {visual['closed_target_met']}, 열림 통과 {visual['open_target_met']}, 외관 보류 {visual['held']}. 대표3종부터 개선하고20종으로 확장했다. 기존 배점표에 따른 에이전트 자체 시각 평가이며 정확SKU 공식 사진과 사용설명서 도해를 대조했다. 제3자 심사·실물 정밀도 인증이 아니다. `visual-review.json`에 SKU별 점수·감점·비교 이미지·최종 GLB/BLEND 해시를 기록했다. 설치 완전 확정은20종 모두 확인 필요다.

2차 개선은 프레스 조리실·모델별 접시/법랑 트레이·지지 레일·팬 망·도어 안쪽 유리/초크/씰·래치·조작부/핸들 위치를 보완했다. 전면 표기는 정확SKU 사진 기반 unlit 데칼, 본체와 입체 부품은 PBR 재질이다. 사진 기반 디테일 치수는 실물 치수 보증이 아니다. 공식 문 축·최대각·이동량·돌출 필드는 이전 전달 체크포인트와 동일하게 null이며, 수정한 문 경계·추정 축·충돌 외곽은 preview 데이터에만 반영했다.

ML39BW·MZ941CLCAT·MZ385EBTA·MZ385EBT1·MZ3217BGS의 열린 구조는 정확SKU 사용설명서 도해를 주근거로 평가했다. SKS는 공식 내부 사진도 대조했다. 이5종의 전체 열림 공식 사진을 새로 확보했다는 뜻은 아니며, 도해로 확인되지 않는 미세 형상·표면은 감점과 관찰 한계를 남겼다.

## 공식 자료와 판정

`models/lg/ovens/<SKU>/metadata/contract.json`은 전체 모델코드·국내 접미사, 출시월, 순위 출처/확인일, 판매 상태, 치수·무게·색·전원·도어·설치 규칙을 담는다. 각 사실의 URL·버전·기준면·단위와 미확인값을 분리했다. 원본 HTML·사진·PDF는 로컬 조사 폴더에 보존했다. ZIP에는 출처 URL·해시·관련 도면 발췌와 대조 이미지를 담고 전체 공식 카탈로그나 웹페이지를 재배포하지 않는다. `source-availability.json`을 확인한다.

일반형 14종은 요청 순서를 유지했다. MZL94HBT의 정확 SKU 공식 PDP에서 2026.04 출시월이 새로 확인되어 빌트인 표시 순서는 MZL94HBT, MZO38EBT, MZ941CLCAT, MZ385EBTA, MZ385EBT1, 출시월 미확인 MZ3217BGS다. MZO38EBT와 MZL94HBT의 LG몰 상태는 비매품/제품정보 제공이다. B2B 수록을 현재 소비자 구매 가능으로 바꾸지 않았다. 일반형 오늘의 순위는 사용자 제공 2026-12-03 스냅샷이며 독립 재검증은 하지 못했다. 전자레인지 포함 카테고리 순위이며 판매량이 아니다.

MLJ39HW를 포함한 일반형은 해당 SKU PDP의 위200/측후100/높이850mm를 연결했다. 지지면 폭·깊이는 실제 발/받침 면적이 미확인이므로 외형 치수만으로 합격·불가를 만들지 않는다. 맞춤장 매립을 외형 수납만으로 허용하지 않는다.

MZ941CLCAT·MZ385EBTA·MZ385EBT1의 대표 개구 562×452×550mm와 제품595×459×469mm(핸들 제외)는 별도다. 2023-08 도면23쪽 상부장 구성에서 폭562~566/높이452~454/깊이최소550을 비교한다. 설치도 적용과 위치가 선택된 경우만 해당 개구 검사를 수행한다. B2B 요약564mm와 도면562mm를 교집합으로 합치지 않았다. 하부장 패널·벤트그릴 시작/끝면은 보류다. 전면테두리595mm를 삽입 폭으로 사용하지 않는다.

SKS는 하부장 금지·키큰장 중간·높이최소850mm를 확인한다. 오븐 단독560×458×556과 별도 LZ8811G 조합560×595×556은 독립 구성이다. 제품 깊이 표471/도면559, 개구 깊이 표556/도면550의 기준면 충돌이 해결되지 않아 깊이는 확인 필요다. 1.5m 편의 여유는 정확한 출처 페이지도 추가 확인 대상으로 남겼으며 필수 이격이나 문 돌출값으로 계산하지 않는다.

MZO38EBT·MZL94HBT에는 비슷한 MZ941의 장 규격을 복사하지 않았다. 빌트인 제품명과 일반형 이격 문구의 적용이 충돌하므로 개구 판정은 확인 필요다. 제외 SKU MZ941CLCATD·MZ385EBTAD·LZ8811G를 오븐 카탈로그 SKU로 추가하지 않았다.

`tools/ovens/installation.py`가 유일한 설치 판정 함수다. 적합(검사한 기준), 공식 조치가 있는 조건부, 확인된 필수 위반 불가, 누락·충돌·근거 부족 확인 필요를 반환한다. 스캔 원본은 유지하고 실측 표본이 있으면 실측 표본 집합으로 비교한다. 뒤판/공기 통로·전원/플러그·내열/지지·문·트레이·사람·반입·가전 조합은 따로 다룬다.

상단 설치 요약 배지와 상세 카드도 같은 공통 판정으로 갱신한다.20종 모두 확인된 전원 조건 위반으로 불가가 된 뒤, 해당 항목을 해결해도 다른 미확인 조건 때문에 전체는 확인 필요로 남는 전환을 UI·정렬·하우니에서 대조했다. 현장값 입력 중에는 다른 배치 변경과 자동 갱신이 있어도 미저장 입력을 보존한다.

문 미리보기는 실제 문/핸들 파트 외곽을 1도 간격으로 SAT 검사한다. 장면 가구·다른 배치를 현재 위치/각도/높이에 따라 제품 좌표로 변환한다. 보수적 AABB와 유한 각도 표본이며 연속 충돌의 수학적 보증은 아니다. 미리보기 간섭 미발견을 실물 통과로 바꾸지 않는다. 실제 트레이 궤적은 미확인이다.

배치 선택 패널과 맞춤장 alignment 결과, Service.results의 oven_results, 하우니가 같은 판정 객체를 읽는다. 툴바의 ‘하우니 · 주방 추천’에서 실제 두 흐름을 연다. 하우니는 설치 규칙 기반 상담으로 현재 저장된 현장값·출처·다음 행동을 설명한다. 질문의 숫자를 실측값으로 임의 저장하지 않는다.20 SKU의 실제 대화·이력 복원과 판정 지문 일치를 검수했다.

전체 주방20건·벽 한 면20건의 추천 생성→선택→실제 배치→선택 패널→저장/새로고침을 검수했다. SKU·재질·위치·화면 높이를 유지하고 적용 직전 현재 도면의 겹침을 재검사한다. 차지된 오래된 후보는 거절한다. 닫힌 외형의 배치 후보이며 주방 전체 시공안이나 실물 설치 승인을 뜻하지 않는다. 후보의120mm 벽 여유와 기본850mm 화면 높이는 설계값으로서 공식 조건 통과로 사용하지 않는다.390×844 화면도 확인했다.

## 로컬 적용

기존 냉장고·식기세척기가 연결된 `housetwin-redesign` 개발 체크아웃과 그 `.venv-local`을 사용한다. 운영 API·배포·원래 DB를 수정하지 않는다. ZIP은 별도 새 폴더에 푼다.

```powershell
$env:HOUSETWIN_BASE = 'C:\\작업경로\\housetwin-redesign'
python -X utf8 tools/ovens/setup_editor.py
& "$env:HOUSETWIN_BASE\\.venv-local\\Scripts\\python.exe" -u -B tools/ovens/serve.py
```

검수 주소: `http://127.0.0.1:4192/#/c/local-oven-qa`.

setup_editor는 기존 파일을 읽고 이 전달본의 `integration/ovens/overlay/dist`에 오버레이만 만든다. 기존 전체 카탈로그를 덮어쓰지 않는다. ZIP에는 대상20키 `index-delta.json`만 포함하며 전체 인덱스는 로컬 실행 시 생성한다. 기존 코드 앵커가 맞지 않으면 중단한다. 다른 팀원 파일의 해시는 base-files/preservation 기록으로 확인한다. 저장은 이 전달본 `tmp/editor-data`의 별도 SQLite에만 한다.

되돌리기: 해당 콘솔에서 Ctrl+C로4192 서버를 중지하고 기존4190 개발 서버를 사용한다. 원래 파일·카탈로그·DB가 바뀌지 않았으므로 복원 패치를 덮어쓸 필요가 없다. 오버레이와 별도 검수 데이터는 전달본 폴더 안에 남아 재개할 수 있다.

## 좌표·원본·재내보내기

Fusion API 내부cm, 표시/recipe/OBJ mm. CAD X오른쪽/-Y앞/Z위. 실제 Fusion OBJ를 Blender에서 0.001로 단 한 번 변환했다. GLB는 m/+Y위/+Z앞/바닥중앙 원점이며 웹에서 재축척하지 않는다. HouseTwin yaw는 `rotationY=PI/2-yaw`다. 모델 위치의 화면 지지면 높이는 설계값이고 실측 설치 높이와 별개다.

원본 ZIP: `models/lg/ovens/groups/<OVxx>/source`에 F3D·STEP·mm OBJ, SKU/source에 텍스처를 내부 포장한 BLEND. native-source-tests에 BLEND20개 재열기, step-reopen-tests에 STEP9개 재열기, 그룹별fusion.json에 F3D9개 재열기 결과가 있다. Fusion은 기존 열린 문서를 바꾸지 않고 새 로컬 문서만 만들었다. BLEND는 개별 파트와 OvenDoorOpen 애니메이션을 유지한다. 웹 GLB만 강체/재질별 메시를 묶었다. 형상 간소화는 하지 않았다.

Fusion 원본은 분리된 기준 외곽의 설계 단계다. 최종 전면 경계·고정 하부·내부 프레스/구성품과 재질은2차 BLEND에서 보완했다. 최종 외관의 직접 수정·재내보내기는 이 BLEND를 기준으로 한다. 사진 기반 디테일과 미리보기 축을 제조사 확정 CAD로 취급하지 않는다. 웹 ZIP과 원본 ZIP을 같은 새 폴더에 풀면 전체 검수·재내보내기 파일을 함께 사용할 수 있다.

최종 BLEND를 Blender에서 열어 glTF2.0 Binary, +Y Up, Animation Actions로 재내보낼 수 있다. 완전 재생성은 tools/ovens/fusion_build.py를 Fusion 스크립트에서 실행한 후 다음을 수행한다. prepare.py는 근거·recipe를 처음 만드는 명령이며 수정된 계약을 다시 만들 수 있으므로 최종 상태 재개 시 무조건 재실행하지 않는다.

```powershell
& 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe' -b --threads 4 --python tools/ovens/blender_build.py
# 완전 재생성 후에는 해당 SKU의 기존 qa/finalize.json을 별도 보관하고 재검수한다.
& 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe' -b --threads 4 --python tools/ovens/finalize_blender.py
& 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe' -b --threads 8 --python tools/ovens/refine_appearance_v2.py
python -X utf8 tools/ovens/setup_editor.py
python -X utf8 tools/ovens/test_installation.py
node tools/ovens/verify_glb.mjs
node tools/ovens/browser_qa.cjs
node tools/ovens/browser_planner.cjs
python -X utf8 tools/ovens/comparison_v2.py
# 비교 이미지를 다시 확인한 경우에만 visual-assessment-v2.json의 검수 기록을 갱신한다.
python -X utf8 tools/ovens/record_visual_review_v2.py
```

검수 도구는 기존 Three.js0.160.0과 설치된 Edge/Playwright를 사용한다. 경로는 코드 상단과 workspace-runtime 기록을 읽는다. 웹 ZIP은 기존 프로젝트에 대한 변경 전달본이며 별도의 전체 HouseTwin 서버 배포본이 아니다.

## 전달 구성·무결성

웹 ZIP: GLB20개, SKU별 계약과 출처, 대상 카탈로그/로더/제어/판정 변경, 출처 URL·해시·관련 도면 발췌, QA 이미지·실행 로그, README, SHA256-MANIFEST.json.
원본 ZIP: F3D9/STEP9/BLEND20, mm OBJ, recipe·텍스처·출처 계약·재내보내기 코드. 두 ZIP 모두 실제 파일 바이트를 포함하며 LFS 포인터를 넣지 않는다.

`progress.json`, `WORKLOG-KO.md`, Git 체크포인트와 산출물 경로로 이어서 작업한다. 생성·내보내기·판정·편집기·외관의 통과 수를 각각 유지한다. 사용자의 기존 전체 카탈로그, 다른 팀원 변경, 운영 배포와 병합은 이 전달 범위에서 변경하지 않았다.
'''
 (D/'README-KO.md').write_text(readme,'utf8')
 current_logs={'appearance-v2-family-final.log','animation-names-v2.log','browser-qa-v2-final.log','browser-extras-v2-final.log','planner-v2-final.log','shared-verdict-v2-final.log'}
 for name in current_logs:
  (D/'logs').mkdir(exist_ok=True);shutil.copy2(R/name,D/'logs'/name)
 web=[];editable=[]
 for p in M.rglob('*'):
  if not p.is_file() or p.suffix in ['.blend1','.blend2']:continue
  rel=p.relative_to(M)
  if 'references' in rel.parts and p.name!='sources.json':continue
  if 'source' in rel.parts:
   editable.append(p)
   if p.suffix in ['.jpg','.json']:web.append(p)
  elif p.suffix in ['.f3d','.step','.obj','.mtl','.blend']:editable.append(p)
  else:web.append(p)
  if 'metadata' in rel.parts or p.name in ['recipe.json','geometry-groups.json','sources.json','evidence.json']:editable.append(p)
 for p in (R/'tools/ovens').glob('*'):
  if p.is_file() and p.suffix in ['.py','.js','.mjs','.cjs']:web.append(p);editable.append(p)
 web.extend(p for p in (R/'tools/ovens/vendor').rglob('*') if p.is_file())
 for p in (R/'integration/ovens').rglob('*'):
  if p.is_file() and '/overlay/' not in p.as_posix():web.append(p)
 web.extend(p for p in D.rglob('*') if p.is_file() and p.name not in ['packages.json','portable-tests.json','research.log','b2b-page-73.png','builtin-page-22.png','builtin-page-23.png','comparison-index-reps-v2.json','manual-structure-contact.jpg'] and not any(v in p.relative_to(D).parts for v in ['references','visual']) and 'failure' not in p.name and ('logs' not in p.relative_to(D).parts or p.name in current_logs))
 editable.extend(D/name for name in ['README-KO.md','delivery-summary.json','progress.json','WORKLOG-KO.md','native-source-tests.json','step-reopen-tests.json','visual-review.json'])
 editable.extend(p for p in (D/'visual-v2').rglob('*') if p.is_file() and p.name!='manual-structure-contact.jpg');editable.extend(D/name for name in ['검수보고서-외관개선2차.pdf','comparison-index.json','representative-gate-v2.json','report-figure-index-v2.json','report-layout-tests.json'])
 final=R.parent/'output/lg-ovens-20261203-r2';final.mkdir(parents=True,exist_ok=True);packages=[]
 for label,files in [('web',web),('editable',editable)]:
  files=sorted(set(files));manifest={p.relative_to(R).as_posix():{'sha256':sha(p),'bytes':p.stat().st_size} for p in files};out=final/f'LG-ovens-20-{label}-20261203-r2.zip'
  for p in files:assert not p.read_bytes().startswith(b'version https://git-lfs.github.com/spec/'),p
  with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
   for p in files:z.write(p,p.relative_to(R).as_posix())
   z.writestr('SHA256-MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
  packages.append({'file':str(out),'sha256':sha(out),'bytes':out.stat().st_size,'files':len(files)})
 dump(D/'packages.json',packages);dump(final/'delivery-summary.json',summary);(final/'README-KO.md').write_text(readme,'utf8');report=final/'검수보고서-외관개선2차.pdf';shutil.copy2(D/report.name,report);(final/'SHA256SUMS.txt').write_text('\n'.join(x['sha256']+'  '+Path(x['file']).name for x in packages)+'\n'+sha(report)+'  '+report.name+'\n','utf8');print(json.dumps(packages,ensure_ascii=False))
if __name__=='__main__':main()
