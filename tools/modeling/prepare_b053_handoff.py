"""Developer contract and WIP stage record, before final fixed-rubric judgment."""
from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/B053S14.AKOR'
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
(m/'README-KO.md').write_text('''# B053S14.AKOR — 43L 일반 냉장고

공식 제품·갤러리와 MFL69140220 설명서 유형1을 대조했습니다.
443×501×450mm,퓨어(은색),오른쪽 힌지1문,플라스틱 선반1개입니다.
상단 열린 냉각/얼음 구역,온도 다이얼,물받이,아이스 트레이,
문 안쪽 상부 다용도/에그 트레이와 하단 병 바스켓을 구분했습니다.
별도 냉동실 문이나 하단 인출 서랍을 임의로 추가하지 않았습니다.

color-batch03의 원본12부품과 CAD53개 이력을 보존·수정했습니다.
source/baseline은 입력 보존,source/v2는 개정 F3D/STEP/BLEND입니다.
GLB는 web의 closed/open/interactive3종이며,99 대응 솔리드+편집 텍스트6개,
실제 GLB 메시105개와 문 동작 클립1개입니다. 작은 글자는 BLEND/GLB에만 있습니다.

문160도 소프트웨어 제한,150도 사진 자세,숨은 고정축은 재현용 임시값입니다.
공식 최대각·복합 경첩 데이터를 확인했다는 뜻이 아닙니다. 독립형 일반 냉장고입니다.
최신 Rev06의 D395/E405를 본체/후면 길이 기준으로 사용했습니다.
구판·온라인 E450 차이는 references/sources.json에 보존했습니다.
G/H850은 개방 외곽 길이이고 최대 각도 수치가 아닙니다.

개발자 문서: integration/README-KO.md. 최종 검수: qa/delivery-audit.json.
32개 고정 항목의 점수는 공식 자료 재현 평가이며 실물 정확도 수치가 아닙니다.
현재 실제 브라우저 UI 검수는 연결 실패로 미완료입니다.
파일/HTTP 검사를 실제 화면 조작으로 보고하지 않습니다. 웹 배포는 수행하지 않았습니다.
''','utf8')
(m/'integration/README-KO.md').write_text('''# B053S14 웹 개발자 전달 규약

Three.js r160(0.160.0),GLTFLoader로 실제 web/B053S14-interactive.glb를 로드합니다.
metadata/parts-motion.json과 integration/b053-controller.mjs를 함께 사용하세요.
Git 복사 시 LFS 실제 파일을 받으세요. 전달 ZIP은 포인터가 아닌 실제 바이너리입니다.
단위 m,Y-up,+Z 정면,바닥 중앙,scale1입니다. mm→m를 다시 적용하지 마세요.
CAD는 mm/Z-up/-Y 정면,BLEND는 m/Z-up/-Y 정면입니다.

```js
import {createB053Controller} from './b053-controller.mjs';
const spec = await fetch('./parts-motion.json').then(r=>r.json());
const asset = await loader.loadAsync('./B053S14-interactive.glb');
const instance = asset.scene.clone(true); // 제어기를 붙이기 전 원본 장면에서 복제
scene.add(instance);
const control = createB053Controller(instance,spec);
control.setDoor(150,{animate:true});
// 렌더 프레임마다
control.update(clock.getDelta());
```

문은 door_main의0..160도 절대값입니다. 누적 회전360도를 더하지 마세요.
openAll()은150도 사진 재현 자세,openAll({toLimits:true,animate:true})는 임시160도입니다.
closeAll({animate:true}),reset(),snapshot(),dispose()를 제공합니다.
도어에 선반·본체를 함께 붙이지 마세요. 문 라이너·바스켓·에그 트레이는 문을 따라가고,
중앙 선반/물받이/냉각부/온도조절부는 고정됩니다. 별도 하부 서랍은 없습니다.
루트 instance.rotation.y에서 전체 제품을 회전시키세요. 제어기는 루트 위치/회전을 보존합니다.
메시 병합·부품 이름 제거·계층 평탄화를 하지 마세요. 각 인스턴스에 새 제어기를 붙입니다.
제어기는 재질을 인스턴스별로 복제하며 dispose는 자체 복제만 정리하고 원래 재질을 복원합니다.
공유 geometry/texture는 호스트의 참조 수에 따라 정리하세요.

GLB의 door_main_open 클립은0초부터 시작합니다. AnimationMixer와 제어기를
같은 문에 동시에 적용하지 마세요. 작은 소스 글자는 맑은 고딕을 사용하며 편집 시
대체 글꼴을 지정할 수 있습니다. GLB 글자는 메시이므로 외부 폰트가 필요 없습니다.
외부 GLB 이미지/버퍼 의존성은 없습니다. PBR에는 중립 환경맵과 조명을 제공하세요.
색/광택/플라스틱 alpha는 공식 사진 추정이며 계측값이 아닙니다.

160도·150도·축 위치는 임시 재현값입니다. 공장 최대각/복합 경첩/빌트인 개방 법칙으로
표시하지 마세요. 공식 설명서의 일반 설치 여유10cm를 별도로 확인해야 하며 시공 인증은 아닙니다.
F3D/STEP는 대응 편집 형상이고,애니메이션·PBR·미세 라운딩·작은 글자는 BLEND입니다.
추가 상세 형상은 명목 치수를 바꿀 때 자동 재계산되는 전체 공장 파라메트릭 모델이 아닙니다.

패키지 루트에서 python tools/modeling/serve_viewer.py --port 8767 실행 후
http://127.0.0.1:8767/tools/modeling/viewer/b053.html 을 여세요.
qa/browser-blocker.json의 실제 개폐/중간각/반복 조작/회전/파일 전환/콘솔 검수가 남았습니다.
실제 서비스 배포와 개발자에게 메시지 발송은 포함하지 않았습니다.
''','utf8')
(m/'references/REVIEW-KO.md').write_text('''# 공식 자료 적용 근거

정확 모델 제품/지원 페이지와 자체 갤러리8장,공유 규격도1장을 대조했다.
00/01은 생활 연출,02~05는 닫힘/측면,06은 빈 내부,07은 식품 수납 사진이다.
규격도 파일명 B051S15지만 표시443/501/450은 정확 모델 제품정보와 최신 설명서
유형1에 일치한다. 유형2의463/820/482와 작은 중간 바스켓/여러 선반은 적용하지 않았다.

고객지원 링크의 MFL69140220 PDF2종(Rev04_080422/Rev06_240623)과 ZIP 온라인
설명서의 내부·구성품·온도·성에·아이스·치수·설치·수평 항목을 확인했다.
9쪽의 야채실은 유형 공용 명칭이며 정확한 빈 내부 사진에는 독립 인출 서랍이
보이지 않으므로 하부 공간/바닥으로 재현했다. 수납 사진과 문 상부 에그 트레이도 대조했다.
선반은 제품 스펙상 Plastic이다. 유리 선반으로 바꾸거나 별도 냉동실 문을 만들지 않았다.

최신15쪽 D395/E405와 구판/온라인 E450이 다르다. 전체 규격443/501/450은 일치한다.
최신 D/E를 본체와 후면 덮개 포함 깊이로 구분하고,숨은 후면 덮개는 단순 재현으로 남겼다.
G/H850은 외곽 길이이며 공식 최대각을 뜻하지 않는다. 최대 개방각 수치는 찾지 못했다.
160도 제한/150도 사진 자세/고정축은 임시 재현값이다. 독립형 일반 힌지에 빌트인이나
Fit&Max 복합 경첩 이동 경로를 복사하지 않았다. 설치 여유10cm는 현장 승인과 별개다.

https://www.lge.co.kr/product/refrigerators/b053s14
https://www.lge.co.kr/support/product-B053S14
https://gscs-manual.lge.com/CNZ/MFL69140220/ko-kr/main.html
''','utf8')
dump(m/'qa/browser-blocker.json',dict(actual_full_browser_gate_passed=False,attempted='2026-12-01',viewer_url='http://127.0.0.1:8767/tools/modeling/viewer/b053.html',error='computer-use request timed out: service_info',prior_Windows_review_policy_block='Prior turn stopped browser navigation because current URL could not be determined confidently; no alternate UI automation used to bypass it',actual_model_load_observed=False,actual_UI_controls_verified=False,pending=['Observe exact GLB SHA in r160','Door0/65/150/160 and repeated bounded close/reset','Product yaw0/90/180/270/360 and canvas orbit','Switch all3 actual files and inspect console'],not_substituted_by_HTTP_or_Node=True))
p=json.loads((r/'docs/modeling/progress.json').read_text('utf8'));p['models']['B053S14.AKOR'].update(status='interior_motion_and_materials_saved_final_review_WIP',last_completed_stage='99 source solids/6 texts/105 GLB meshes, bounded main door, shelf/cooling/dial/two door pockets added; visible clearance corrections saved',remaining=['Final source/r160 current-hash checks and own fixed-rubric comparison','Actual r160 UI bridge unavailable','Individual and all-model aggregate ZIP'],next_resume='Finish final review and both ZIPs in current request');dump(r/'docs/modeling/progress.json',p)
(r/'docs/modeling/NEXT.md').write_text('# B053S14.AKOR — interior/motion saved; final review WIP\n\n99 shared solids+6 BLEND texts/105 GLB meshes/1 door clip. Actual original12\nparts and53 CAD history retained. Door-pocket side molding narrowed/shallowed\nand bottle basket inset to clear fixed panels/shelf at11 sampled angles.\n160deg cap/150deg photo pose temporary. Finish current source/file hash checks,\nall actual GLB renders/frozen32 review, individual package and aggregate6-model\nZIP this request. CUA service_info remains unavailable; UI gate is pending.\n','utf8')
print('B053 developer contract and explicit pending UI saved')
