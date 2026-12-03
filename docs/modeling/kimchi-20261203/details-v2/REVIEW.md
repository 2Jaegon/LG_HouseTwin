# 소형 김치통·표면 인쇄 보완 근거

공식 제품 페이지의 총 김치통 개수와 소형 김치통 개수를 함께 확인했다. 소형은 총수량 내 일부다. 추가32개를 중복 생성하지 않고 기존32개를 교정했다.

|정확 모델|총수량|그중 소형|공식 제품|
|---|---:|---:|---|
|K225MB131.AKOR|9|2|[LG 공식](https://www.lge.co.kr/product/kimchi-refrigerators/k225mb131)|
|Z495GBB271.AKOR|16|8|[LG 공식](https://www.lge.co.kr/product/kimchi-refrigerators/z495gbb271)|
|Z225MEE151.AKOR|9|2|[LG 공식](https://www.lge.co.kr/product/kimchi-refrigerators/z225mee151)|
|Z484GBB172.AKOR|14|8|[LG 공식](https://www.lge.co.kr/product/kimchi-refrigerators/z484gbb172)|
|Z484GBB173.AKOR|14|8|[LG 공식](https://www.lge.co.kr/product/kimchi-refrigerators/z484gbb173)|
|Z495GBB261.AKOR|12|4|[LG 공식](https://www.lge.co.kr/product/kimchi-refrigerators/z495gbb261)|

Z495271은 상부4열2단8개, Z495261은 상부4열1단4개, Z484172·173은 상부4열2단8개로 시각화했다. 뚜껑형 K225·Z225는 오른쪽5개 중 전면 상단2개를 소형으로 분리해 총9개를 유지했다. 도면 치수가 없으므로 통 외형 치수·두께·몰딩과 배치 여유는 사진 추정값이다. 용량으로 축/설치 치수를 역산하지 않았다.

정확 SKU의 공식 고해상도 사진118장 중 인쇄67영역을 사용했다. 각 영역은 원본 사진 면적2% 미만이며 전제품/식품/통 형상 대체용 사진 평면이 아니다. PNG는 실제 입체의 작은 표면 재질에만 사용한다. 원본URL·픽셀 크기·자르기 좌표·SHA와 위치 추정 표시는 각 references/details-v2/evidence.json. 최종 GLB의 내장 PNG 원본 바이트 일치는 qa/details-v2.json에 기록했다. 작은 글자는 공식 원본 픽셀 한계 그대로이며 임의의 문자·OCR·인증/주의문을 생성하지 않았다.

이번 실제 Fusion 수정은6종, 기존 이력을 이어 소형 통/뚜껑/클립/림/그립을 수정한 F3D·STEP을 저장·재열기했다. 다른14종 CAD는 이전 검수 파일을 유지했다. Blender20종은 각각 기존v1을 열어 통/재질/인쇄를 수정하고 v2를 저장·재열기했다. 기존60개 v1 원본의 SHA는 모두 보존됐다.

문·뚜껑·서랍의 모든 기존 직렬화 애니메이션 키는 이전 최종 GLB와 비트 단위로 일치한다. 공식 상부각과 임시 뚜껑각/경첩/인출은 변경하지 않았다. 인쇄는 print_only / mechanical_use=false로 간섭 검사에서 제외된다. r160은 로컬 실제 GLB20종을 개폐·반복 초기화·회전·복제 검수했다. Z484/K225의 소형 구성과 인쇄를 직접 확인했고, Z484 옆판 뒤/동일/앞의 전체509구간은 모두 실물 설치 확인 필요다. 운영 연결·배포·현장 검증은 수행하지 않았다.
