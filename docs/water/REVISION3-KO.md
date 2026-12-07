# 정수기 수정 3차 — 완료 판정 보류

2026-12-04. 운영 배포 없음. 다른 가전 원본 변경 없음.

## 수정 및 검증

- WD522MC 공식 설명서의 전면 출수 공간, 별도 물받이, 제어부 구조를 Fusion에 반영했다. 공식 판매 사진을 대조해 검은 전면 패널과 세로 홈을 추가했다. 세부 비율은 여전히 추정이다.
- 공식 제품 페이지에서 최대 60mm 상하 이동을 확인했다. DesktopOutletPivot 노드와 outlet_drop_mm 상태, 선택한 제품의 슬라이더, 저장 복원 및 서버 범위 검사를 추가했다. 이동량 근거와 추정 형상을 분리했다.
- 데스크형 장애물 충돌 검사, 하부장 내부 경계 검사, 현장 외장품끼리의 충돌과 정비 공간 장애물 검사를 추가했다.
- 실측 장애물·현장 외장품·정비 공간을 숫자로 입력하는 폼과 설비 보기의 반투명 범위를 추가했다. 이 데이터는 배치별 water_site이며 SKU 사양을 변경하지 않는다.
- 공식 연결 구간의 길이가 맞아도 현재 확인된 두 연결점에 경로가 닿지 않으면 적합으로 판정하지 않는다. 연결점이 없으면 확인 필요다.
- 새 기능의 규칙/서비스/Three.js 검사는 브라우저 조작 검수와 별개다. 실제 편집기의 여섯 시나리오는 통과 처리하지 않았다.

## 추가로 찾은 공식 근거

1. https://www.lge.co.kr/product/water-purifiers/wd522mc : 자동 업다운 무빙 출수구 설명에서 최대 60mm 확인. 제품 스펙에는 132×363×451mm가 표기되어 있다.
2. https://static.lge.co.kr/kr/images/water-purifiers/md10822828/gallery/medium11.jpg : 물받이가 없는 도면에 132×363×359mm, 출수부 아래 230mm 표기. 451mm와 동일 측정 범위로 취급하지 않는다. 물받이 포함 여부와 상판 지지 기준점 확정 전 확인 필요.
3. https://gscs-manual.lge.com/CWZ/MFL05897501/ko-kr/main.html#topic_16 : 외관·출수구 구조.
4. 같은 설명서 topic_17 : 필터·물받이·출수구 커버. 필터를 외장 탱크로 만들지 않았다.
5. 같은 설명서 topic_18 : WD522M* 제어창. topic_23 : 상하 출수 동작과 주의사항. topic_23 자체에는 이동량 수치가 없다.

## 여전히 완료하지 못한 항목

- 외관 90/100 초과: 세 모델 모두 미검증. 전면 아이콘·후면 연결부·부품 비율 등을 더 보완해야 한다.
- WD522MC 전체 규격/도면의 깊이 기준점 차이, 정확한 호스·전선 연결 위치와 서비스 공간.
- WU523ACB/WU923ACB 정확한 회전축·좌우 기준각·외장 브라켓 치수·구간별 호스 제한 및 배수 종단. WU923AS 예시 값을 복사하지 않았다.
- 기존 편집기에서 핀을 직접 클릭하는 연결 흐름은 미완료. 현재 숫자 입력과 공통 설비 데이터 형식만 연결되어 있다.
- 실제 편집기 여섯 시나리오 검수: 서버 시작은 확인했으나 IAB와 Edge 모두 127.0.0.1:4195 접속 시간 초과. 네트워크 보안 설정은 변경하지 않았다.
- 개구부를 통한 삽입 경로, 상판 지지 면적, 부품의 정확한 형상 기반 충돌은 아직 완료되지 않았다. 현재 박스 범위 검사는 이를 대체하지 않는다.
- 추가 색상 SKU의 공식 구매 가능 여부 검수와 확장은 미완료.

완료 표시를 바꾸려면 각 항목의 실제 검증 증거가 필요하다. 이 파일은 전체 완료 확인서가 아니다.

## 개발 데이터 추가분

- water_state.outlet_drop_mm: WD522MC만 0~60, 그 외 0. 단위 mm.
- water_site.body_pose_measured: 데스크형 본체 위치 실측 확인.
- water_site.obstacles_mm / installed_components_mm / service_volumes_mm: 각각 `{id,min:[x,y,z],max:[x,y,z],verified:boolean}` 목록. world XYZ mm.
- water_site.cabinet_interior_box_mm: 동일 min/max 형식의 실측 내부 범위. 현재 API 입력으로 지원.
- water_site.connection_points_mm: `{connectionPointId:{status:'confirmed',position:[x,y,z]}}`. 각 공식 connection은 from_id/to_id를 가리킨다. 경로 끝점과 현재 연결점이 일치해야 한다.

재생성 순서: prepare.py → manual_evidence.py → visual_evidence.py → Fusion fusion_build.py → Blender blender_build.py → verify_assets.py → setup_editor.py.

추가 검사: `python -m unittest discover -s tools/water -p test_geometry.py`.
