# 합성 붙박이장 검수 도면

5 × 4 m 침실과 오른쪽 일반 하부 수납장을 그린 **합성 테스트 자료**다. 실제 고객 도면이나 실제 AI 판독 결과가 아니다.

- `explicit.png` / `explicit.read.json`: 붙박이 장 글자, 1,800 × 600 mm 외곽, 전면선, 문 4짝. 붙박이장 1객체와 일반 하부장 2객체를 기대한다. 코드가 outline 좌표로 얻은 폭·깊이는 도면 환산값으로 표시하며 실측으로 확정하지 않는다. 높이는 도면에 없으므로 천장에 맞춘 가정값으로 표시한다.
- `label_only.png` / `label_only.read.json`: 붙박이장 글자만 있다. 새 붙박이장 객체 없이 확인 항목 1개, 침실 이름·벽·기존 일반 하부장은 유지한다.
- `generic.png` / `generic.read.json`: 일반 수납장 표기다. 붙박이장으로 변환하지 않는다. 일반 하부장 4객체를 유지한다.
- `dimensioned.png` / `dimensioned.read.json`: explicit와 같은 장에 실제 치수선·보조선·눈금을 연결했다. 벽 중심 원점부터 가로 `100 + 1800 + 3100 = 5000`, 세로 `100 + 600 + 3300 = 4000`이며 장 뒤쪽은 실내 벽면에 맞닿는다. 실제 AI 판독 검수에서 치수와 윤곽이 연결된 입력으로 사용한다.

`generate.py`로 PNG와 JSON을 함께 생성했다. JSON은 원본 도면 좌표를 아는 생성 코드가 쓴 **고정 OCR 응답 fixture**다. `Service.plan_reader`에서 이 JSON을 반환해 API 업로드를 검수하면 서비스·생성·저장·렌더 경로 검증이며 실제 이미지 판독 성능을 검증한 것으로 보고하지 않는다.

재생성: `uv run --no-sync python tests/fixtures/plan_builtins/generate.py`. Windows 이외에서는 `--font <한글 글꼴 경로>`를 준다.
