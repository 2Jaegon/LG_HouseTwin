# SKU별 진행표

| SKU | 형상군 후보 | 원본 | 설치 | 웹 | 근거 |
|---|---|---|---|---|---|
|WD323ACB|cold323|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD323AWB|cold323|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD325AHB|cold325|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD325AS|cold325|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD520ACB|lite520|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD520AWB|lite520|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD520MC|light520|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD520MH|light520|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD520VCT|fixed520|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD520VHT|fixed520|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD522MC|slim522|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD522MH|slim522|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD522MN|slim522|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD523VCT|moving523|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD523VHT|moving523|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD525ACB|moving525|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD525AGB|moving525|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD525AHB|moving525|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD525AS|moving525|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WD723RH|ice723|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WS511SH|floor511|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WS513SH|floor513|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WU523ACB|single|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WU523AWB|single|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WU823AS|dual_cold|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WU923ABB|dual|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WU923ACB|dual|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WU923ANB|dual|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WU923AS|dual|유지|설치 데이터 보완|웹 연결 보완|근거 대기|
|WU923AWB|dual|유지|설치 데이터 보완|웹 연결 보완|근거 대기|

형상군 후보 수는 고유 형상 검증 완료 수가 아니다. 색상별 동일성 근거 대조 전에는 단일 형상으로 인증하지 않는다.
기존 원본 30종 유지. 이번 수정은 설치면 선택 및 메타데이터·전달 포맷 보완이며 외관 합격은 0/30.
브라우저: 개발 서버 실행 후 127.0.0.1과 localhost 접속 모두 ERR_CONNECTION_TIMED_OUT. UI 검수 0/30.
대표 최종 GLB 렌더: WD522MC, WU523ACB, WU923ACB, WS511SH, WD325AS. 원본 재생성이 아닌 읽기 전용 검수.
설치 규칙 엔진 자동 검사와 SKU별 공식 설치 조건 완전 검증은 구분한다. 공식 조건 완전 검증 0/30.

## Local commit checkpoint

```json
{
  "branch": "jiyeonson",
  "implementation_commit": "bbbbab667285397ec4e8820c1c5b050d560bd109",
  "checkpoint_type": "integration fixes; no visual family accepted",
  "sku_scope": [
    "WD323ACB",
    "WD323AWB",
    "WD325AHB",
    "WD325AS",
    "WD520ACB",
    "WD520AWB",
    "WD520MC",
    "WD520MH",
    "WD520VCT",
    "WD520VHT",
    "WD522MC",
    "WD522MH",
    "WD522MN",
    "WD523VCT",
    "WD523VHT",
    "WD525ACB",
    "WD525AGB",
    "WD525AHB",
    "WD525AS",
    "WD723RH",
    "WS511SH",
    "WS513SH",
    "WU523ACB",
    "WU523AWB",
    "WU823AS",
    "WU923ABB",
    "WU923ACB",
    "WU923ANB",
    "WU923AS",
    "WU923AWB"
  ],
  "completed": [
    "30 existing native/GLB assets preserved",
    "surface support and elevation input",
    "desktop outlet motion without built-in pivot",
    "contract-driven rotation controls",
    "web and source ZIP separation"
  ],
  "unverified": [
    "30 visual scores",
    "actual development browser UI",
    "complete SKU installation facts",
    "physical installation"
  ],
  "next": [
    "matched official photo scoring and evidence-based geometry corrections",
    "actual editor UI verification when accessible",
    "mandatory component and route evidence gaps"
  ],
  "production_deployed": false
}
```
