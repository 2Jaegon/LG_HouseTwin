# 정수기 확장 전달본 — 2026-12-07

요청: 데스크형 20 / 빌트인형 20 / 바닥 스탠드형 20.
확보: 데스크형 20 / 빌트인형 8 / 바닥 스탠드형 2. LG 한국 공식몰 구매 UI와 배송일을 확인한 SKU만 포함.
부족: 빌트인 12 / 바닥 스탠드 18. 구독 전용·B2B·미판매 제품이나 가상 SKU로 채우지 않음.

**전체 완료본 아님.** 30개 SKU의 BLEND·GLB·개별 계약·3방향 렌더를 제공하는 확장 미리보기 전달본.
30종 모두 Fusion/STEP/BLEND/GLB 원본 생성. 추가 27종은 실제 Fusion → Blender → GLB 경로로 재출력. 세부 형상은 미검증 미리보기이며 제조사 CAD 아님.
외관 90점 초과 검수, 정확한 연결부·회전축·필수 외장품 대조, 실제 개발 편집기 6항목 UI 검수와 실물 설치 검증은 미완료.

## 유형별 SKU

### 데스크형

```
WD522MC
WD522MH
WD522MN
WD520MH
WD520MC
WD520AWB
WD520ACB
WD525ACB
WD525AGB
WD525AS
WD525AHB
WD523VCT
WD523VHT
WD520VHT
WD520VCT
WD323ACB
WD323AWB
WD325AS
WD325AHB
WD723RH
```

### 빌트인형

```
WU523ACB
WU523AWB
WU923ACB
WU923AWB
WU923ABB
WU923ANB
WU923AS
WU823AS
```

### 바닥 스탠드형

```
WS511SH
WS513SH
```

## 개발 적용

`tools/water/setup_editor.py`는 기존 housetwin-redesign을 읽어 integration/water/overlay에 개발용 변경본을 생성한다. 원본과 다른 가전은 수정하지 않는다. `HOUSETWIN_BASE`로 경로를 지정할 수 있다.
`index-delta.json`, `catalog-delta.json`의 정수기 키만 병합한다. 다른 가전 전체 index를 덮어쓰지 않는다.
`water-catalog.js`를 컨트롤러와 함께 복사한다. GLB는 m, Y-up, 정면 +Z. 바닥형 기본 높이 0mm, 데스크·빌트인 출수부 850mm.
기존 FixedAssembly / WaterHeadPivot / LowerAssembly / DesktopOutletPivot 명칭 유지. LowerAssembly는 빌트인 본체만 숨기며 판정 데이터는 유지한다.
회전축·각도 범위를 공식 확인하지 못한 신규 SKU의 회전은 활성화하지 않는다. WD525AHB는 공식 최대 100mm 상대 이동 미리보기만 지원하며 이동부 형상은 미검증이다.
급수는 모두 mains. 내부 저장 탱크는 사용자 급수통과 구분한다. 배수는 SKU별 근거가 없으면 unknown. 미확인 핀·호스는 적합으로 승격하지 않는다.
실제 연결 경로, 입력 근거, 타공·통로·공사 허용 범위 등은 기존 설치 판정 인터페이스 사용. 신규 설치 기준을 근거 없이 상속하지 않는다.

## 검증과 남은 작업

`expansion-tests.json`: 유형별 수량, 바닥 높이, 미확인 설비, 고정 출수구 제어 거절, 100mm 경계 및 저장 복원, 내부 탱크 분리 검사.
`expansion-assets.json`: 30개 GLB 구조·파일 존재·해시 검사. 파일 검사는 외관 검수가 아니다.
기존 테스트 55개와 확장 회귀 검사 실행. browser_ui_verified / appearance_verified / physical_verified는 false 유지.
공식 소스 URL·HTML 섹션·기준점·단위는 각 metadata/contract.json과 shared/expansion-manifest.json 참조. HTML은 페이지 번호 null.
새 SKU 설명서 전체 대조·부품별 공식 외형·필터 교체 공간·호스 연결 위치 확보 후 설치 기준과 CAD를 보완해야 한다. 운영 배포하지 않음.