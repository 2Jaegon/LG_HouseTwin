# T876MEE1H1 웹 개발자 전달 규약

Three.js r160(0.160.0) GLTFLoader로 web/T876MEE1H1-interactive.glb를 로드합니다.
integration/t876-controller.mjs의 createFridgeController(scene,partsMotion)를 사용하세요.
단위m/Y-up/+Z 정면/바닥 중앙/scale1. mm→m를 다시 적용하지 마세요.
CAD는mm/Z-up/-Y 정면,BLEND는m/Z-up/-Y 정면입니다.

5개 힌지 노드: door_upper_left/right, door_lower_left/right, door_magic_right.
우측 바스켓 캐리어는 전체문, 바깥 패널은 door_magic_right에 속합니다.
전체문 4개와 우측 매직스페이스를 독립 조작합니다. 왼쪽 외측문/노크온/자동 제빙기는 없습니다.
setDoor(id,degrees,{animate:true}), setDrawer(id,0..1), setShelf(0..1),
openAll({toLimits:false,animate:true}), openMagic('right',{animate:true}),
closeAll({animate:true}), reset(), snapshot(), dispose()를 제공합니다.
매 프레임 update(deltaSeconds)를 호출합니다. 전체 제품 회전은 루트rotation.y입니다.
제어기는 위치/루트 회전을 보존하며 문은 절대각도로 지정해360도 누적을 막습니다.

냉장문135도만 공식값입니다. 냉동문135도/외측문110도 제한,고정축,서랍265/280mm,
접이선반275mm 및 세부 피벗은 재현 추정입니다. 공식 공장 기구로 표시하지 마세요.
사진 자세는 상부135도/하부110도/별도 외측100도입니다.
서랍은 연결된 문을90도 이상 연 다음 인출합니다. 문을 닫으면 서랍과 접이선반이 수납됩니다.
접이선반은 수평 인입 후 뒤쪽 선반을 접는 설명서의2단계 동작을 재현합니다.

원본 장면에서 clone(true) 후 각 인스턴스에 별도 제어기를 붙이세요. 제어기는 재질을
복제하고 dispose 시 자체 복제만 해제·원래 재질을 복원합니다. 공유geometry/texture는
호스트의 참조 수에 따라 관리합니다. 메시 이름·계층을 유지하고 병합/평탄화하지 마세요.
GLB 클립16개는0초부터 시작합니다. AnimationMixer와 제어기를 같은 노드에 동시에
적용하지 마세요. GLB 글자는 메시여서 외부 글꼴이 필요 없습니다. BLEND 글자는 편집 가능합니다.
GLB는 외부 이미지/버퍼 의존성이 없습니다. 투명 재질에는 환경맵과 적절한 조명을 제공합니다.
추가 CAD 상세는 전체 치수 변경에 자동 대응하는 공장 파라메트릭 모델이 아닙니다.

로컬 검수: 패키지 루트에서 python tools/modeling/serve_viewer.py --port 8769
http://127.0.0.1:8769/tools/modeling/viewer/t876.html
빌트인/FitMax 경로와 일반 힌지를 혼동하지 마세요. 현장 설치 승인/웹 배포는 포함하지 않습니다.
