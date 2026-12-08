# 대체된 제품 GLB 원본 보관

2026-12-07 첨부 제품 80개를 연결하며 index와 companions에서 더 이상 참조하지 않는 기존 GLB 25개만 보관했다. 모든 파일은 이전 활성 파일과 SHA-256이 동일하다. 원본 파일명·hash·현재 보관 경로는 `data/models/uploaded-appliances-2026-12-07.json`의 `archived_models`에 기록했다.

다른 SKU가 공유하는 GLB 및 WU923AWB의 기존 본체·파우셋은 활성 모델 폴더에 그대로 있다. 되돌릴 때는 이 바이너리뿐 아니라 당시 index/handoff/companions와 SKU 연결도 함께 검토해야 한다. 보관 파일을 현재 활성 모델 위에 일괄 덮어쓰지 않는다. 이 폴더의 파일은 배포되는 루트 GLB 용량에 포함하지 않는다.
