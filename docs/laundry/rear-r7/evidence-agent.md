# R7 후면 공식 도해 검토

기존 정확 SKU 지원 매핑의 LG 공식 설명서를 재사용했다. 단품36종의 후면 도해를13개 고유PDF에서 확인했다. PDF 전체 해당 페이지를 Poppler로 렌더해 육안 검토했으며, 공식 제품 사진을 대체하거나 치수 없는 그림을 제조사 설계치로 승격하지 않는다.

앞선 “건조기에도 원형이 있으니 모두 잘못”이라는 설명은 정정해야 한다. RD/RG 건조기는 공식 후면도에 큰 동심원 성형부가 실제로 묘사된다. 문제는 이를 두꺼운 단색 원통으로 단순화해 세탁기·RH10에도 동일 적용한 것이다.

|구분|SKU 수|확인한 형상|
|---|---:|---|
|일반 세탁기|15|직사각 외장 안의 둥근사각 프레스/후면 패널|
|F17NTPR|1|세로로 긴 둥근사각 중심과 세로 보강 홈|
|RD/RG 건조기|17|직사각 후면 안의 큰 동심원 성형과 하단 비대칭 연결부|
|RH10 건조기|3|세로 비대칭 타원/강낭콩 형태와 환기 홈|
|워시타워|20|기존 GLB에 RearMotorCover 없음. 이번 공통 원통 오류 수정 대상과 분리|

## 모델별 공식 페이지

|프로필|모델|공식 설명서와 페이지|
|---|---|---|
|washer_tall_rounded_rect|F17NTPR|[LG 공식 PDF](https://gscs-b2c.lge.com/open/downloadFile?fileId=3j0bcVuSe6RF3OsAmoyA) p.13 · SHA256 b3faf362b8fa|
|washer_rounded_rect|F19WDWPR, F21VDSKR, F24VDSPR, F24WDLPR, F24WDWPR|[LG 공식 PDF](https://gscs-b2c.lge.com/open/downloadFile?fileId=zbrMvou3sCFtH9PEdsFwHQ) p.13 · SHA256 078a160a72c7|
|washer_rounded_rect|FG19VNR, FG19WNR, FG21GNR, FG21KNR, FG21VNR|[LG 공식 PDF](https://gscs-b2c.lge.com/open/downloadFile?fileId=u5wCkEr3mrG8aaEDzmoSSA) p.13 · SHA256 b1acad211db5|
|washer_rounded_rect|FG24EN|[LG 공식 PDF](https://gscs-b2c.lge.com/open/downloadFile?fileId=HePzePoyaPhap1gGHrQKw) p.13 · SHA256 0a8d358e59cd|
|washer_rounded_rect|FX23GNGR, FX23WNAR|[LG 공식 PDF](https://gscs-b2c.lge.com/open/downloadFile?fileId=xNrT8CK3QU2HfEUmwEFuEw) p.13 · SHA256 df3e184240fa|
|washer_rounded_rect|FX25EAR, FX25GAR|[LG 공식 PDF](https://gscs-b2c.lge.com/open/downloadFile?fileId=P4EpPsRoXr5SuKYZvBkH7w) p.13 · SHA256 8c1c7ebc7803|
|dryer_concentric|RD20ENER, RD20GNGR, RD20KNR, RD20KNTR, RD20VNR, RD20WNR|[LG 공식 PDF](https://gscs-b2c.lge.com/open/downloadFile?fileId=d4orgzR3JiaW7k57kJWyQ) p.40 · SHA256 986363105e48|
|dryer_concentric|RD20WSQR|[LG 공식 PDF](https://gscs-b2c.lge.com/open/downloadFile?fileId=HJyDmnQRuLf39Qd7W2bPog) p.45 · SHA256 36606a977897|
|dryer_concentric|RD21ESER, RD21GSGR|[LG 공식 PDF](https://gscs-b2c.lge.com/open/downloadFile?fileId=E7AidTAX4OVW1ZxmNd7DA) p.46 · SHA256 364174702afe|
|dryer_concentric|RD25ASR, RD25ESER, RD25GSGR, RD25ISR, RD25TSR, RD25VSR|[LG 공식 PDF](https://gscs-b2c.lge.com/open/downloadFile?fileId=N5psseLmpzlR8lIdSBnRKQ) p.47 · SHA256 8838b2f8ea3e|
|dryer_concentric|RD25IS|[LG 공식 PDF](https://gscs-b2c.lge.com/open/downloadFile?fileId=WrOKXg7oJQbucsXDedNGYA) p.47 · SHA256 c99cdea55dfa|
|dryer_concentric|RG20GN|[LG 공식 PDF](https://gscs-b2c.lge.com/open/downloadFile?fileId=It2PEnqsYsiPadfW5G6i6w) p.35 · SHA256 865dbaa3524b|
|dryer_compact_oblong|RH10VTA, RH10WTA, RH10WTW|[LG 공식 PDF](https://gscs-b2c.lge.com/open/downloadFile?fileId=6DMCSoZokxdE79nJBewl3w) p.35 · SHA256 35ba1296823c|

## 남긴 확인 필요

- 후면 성형 깊이, 돌출량, 실제 반경·재질·색상·체결부 좌표·호스 길이와 경로는 이 도해에서 치수 검증할 수 없다. 도해를 참고한 세부 형상은 시각화 추정으로 표시한다.
- 공용 설명서의 변형 가능 고지를 보존한다. 같은 도해로 기능/급수 방식/설치 호환을 추정하지 않는다. 모델별 기존 설치 규칙을 유지한다.
- 운송용 고정볼트가 보이는 도해를 설치 완료 제품에서 볼트를 그대로 장착해도 된다는 근거로 쓰지 않는다.
- 공식 직렬 호환과 이 후면 외관 검토는 별도다. 키트 오프셋·완성 높이·전기·바닥·현장 급배수·전체 개폐 경로·정비 공간은 계속 보류한다.
- 최종 근거는 evidence-agent.json이 지정한 official- prefix 13개 PNG다. 중간 렌더는 본 담당자가 생성한 파일만 범위를 확인해 정리했다.

## 검사 범위

GLB56개의 JSON 노드를 직접 읽어 단품36개에 공통 RearMotorCover가 존재하고 원바디20개에는 없음을 확인했다. 이 보고서는 수정 전 구조 조사와 공식 도해 분류이며, 새 CAD/GLB 내보내기·후면 형상 점수·실제 편집기 설치 검수·현장 승인을 대신하지 않는다.
