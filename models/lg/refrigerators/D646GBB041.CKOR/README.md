# D646GBB041.CKOR

## 방열·가구장 연동 전달본 — 2026-12-04

현재 설치 배치 기준은 `metadata/installation-layout.json`이며, 사용법은 `docs/modeling/installation-20261204/DEVELOPER-HANDOFF.md`를 따른다. 통합 뷰어는 `tools/modeling/installation/index.html?sku=D646GBB041.CKOR`. 기존 installation-policy/검사 장면은 이전 검수 근거로 보존했으며 새 후면 배치 규칙과 합산하지 않는다. 이전 GLB·CAD·BLEND는 보존했으며 현재 문 동작은 v4 보완을 따른다. 수치가 확인된 설계 간격과 실물 설치 승인·통풍 성능·문 간섭은 분리하며 후자는 확인 필요다.

## 문 동작 v4 — 2026-12-08

source/v4 BLEND와 web/*-v4.glb, integration/motion-v4-controller.mjs 및 metadata/parts-motion.json을 함께 사용한다. 닫힌 메시·재질·서랍 치수는 유지하고 문 위치/회전 애니메이션을 보완했다. 공식 사진을 따른 시각화 재구성으로, 실제 힌지 법칙·냉동문 최대각·서랍 전 인출량과 설치 적합은 확인 필요다. CAD 고정 형상은 v3를 보존한다. 검수 범위와 남은 문제는 docs/modeling/motion-self-collision-20261208/geometry-v3/DEVELOPER-HANDOFF.md.
