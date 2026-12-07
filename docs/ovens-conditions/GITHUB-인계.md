# GitHub 광파오븐22종 전달 · 2026-12-07

이 폴더는 `jiyeonson`에 추가한 광파오븐 작업의 시작점이다. [모델명22종](모델22종.txt)은 한 줄씩 복사할 수 있다. [웹 개발자 인계](개발자-인계.md), [추가 설치 조건 검수보고서](추가설치조건-검수보고서.pdf), [실행 안내](README-KO.md)를 함께 제공한다.

모델은 `models/lg/ovens/{SKU}/web/{SKU}.glb`22개와 `source/{SKU}.blend`22개다. Fusion/STEP 설계는 `models/lg/ovens/groups/{OVxx}/source`에 각11개로 제공한다. 일부 공용 설계를 사용하는22 SKU이며 제조사 원본 CAD가 아니다. 모델 단위·기준면·재내보내기는 기존 안내를 따른다.

최신 설치 판정은 `tools/ovens/installation.py`, `conditions.py`, `space.py`, `physical_path.py`, `combination.py`와 `models/lg/ovens/shared/installation-conditions-v2.json`이다. UI는 `oven-controls.js/oven-conditions.js/oven-planner.js`, 읽기 전용 조합 규칙 형식과 예제는 `examples/ovens-conditions`에 있다. 원래 웹앱·다른 담당 카탈로그를 덮어쓰는 배포본이 아니다. 실행 시 담당 SKU만 별도 overlay에 연결한다.

대용량 모델·검수 이미지·PDF는 Git LFS로 보관한다. LFS가 설치된 환경에서 clone 또는 pull한 뒤, 광파오븐 자료만 받으려면 다음을 사용한다.

```sh
git lfs install
git lfs pull --include="models/lg/ovens/**,docs/ovens/**,docs/ovens-b2b/**,docs/ovens-installation/**,docs/ovens-conditions/**"
```

원격 최신 커밋을 기준으로 별도 작업 폴더에서 검증된 웹·편집 원본 전달본을 합쳤다. 광파오븐 담당 폴더와 해당 경로만 지정한 LFS 속성을 추가하고 다른 담당 파일·진행 중 체크아웃은 수정하지 않았다. 원문 전체 설명서/PDP HTML, 실행 중 DB·overlay, 조사 실패 파일은 추가하지 않았다. 공식 근거 URL·페이지·버전·해시는 규칙·source-audit.json과 기존 보고서에서 확인한다.

최신 경계·미확인 검사와 공간/저장/추천 회귀를 이 작업 폴더에서 다시 실행한다. 결과는 `github-verification`에 저장한다. 기존 UI22종30프로필·추가6묶음의 증빙도 보존했다. `github-upload-20261207.json`에는 출발 원격 커밋·원본 전달본 해시를 기록했다. 실제 모델66개와 설치 코드가 검증된 전달본과 같은지도 확인한다.

공식 문 축·최대각·축 이동량·열린 문 돌출과 서랍 인출량은 확인 필요다. 현재 등록된 정확 인덕션 두 SKU 조합은0개이며 미확인 조합을 같은 브랜드로 자동 허용하지 않는다. 코드/합성 UI 통과는 실제 현장 승인이나 외관 정확도 재검증과 다르다. 실제 현장 승인0건, 이번 외관 재검증 미수행을 유지한다.
