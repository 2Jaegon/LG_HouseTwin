# B053W14 웹 개발자 전달 규약

Three.js r160(0.160.0),GLTFLoader로 실제 web/B053W14-interactive.glb를 로드합니다.
metadata/parts-motion.json과 integration/b053-controller.mjs를 함께 사용하세요.
Git 복사 시 LFS 실제 파일을 받으세요. 전달 ZIP은 포인터가 아닌 실제 바이너리입니다.
단위 m,Y-up,+Z 정면,바닥 중앙,scale1입니다. mm→m를 다시 적용하지 마세요.
CAD는 mm/Z-up/-Y 정면,BLEND는 m/Z-up/-Y 정면입니다.

```js
import {createB053Controller} from './b053-controller.mjs';
const spec = await fetch('./parts-motion.json').then(r=>r.json());
const asset = await loader.loadAsync('./B053W14-interactive.glb');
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
http://127.0.0.1:8767/tools/modeling/viewer/b053w.html 을 여세요.
qa/browser-blocker.json의 실제 개폐/중간각/반복 조작/회전/파일 전환/콘솔 검수가 남았습니다.
실제 서비스 배포와 개발자에게 메시지 발송은 포함하지 않았습니다.

B053W14는 공식 W/S 사진·규격·내부 기능 및 동일 원본4종을 확인한 화이트 파생본입니다.
B053S14 ac52ed9에서 보완한 공통 형상을 이어받아 외장 CAD 재질 속성·PBR만 화이트로
변경했습니다. 독립 신규 형상 또는 제조사 CAD로 표시하지 않습니다.
계보는 metadata/lineage.json입니다. 외장은 비금속 화이트 코팅이며 색·광택은 사진 추정입니다.
