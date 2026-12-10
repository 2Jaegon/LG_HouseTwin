# LG 가전 3D 모델 무료 확보 가이드

> 2026-11-20 조사. **✓** = 브라우저로 직접 열어 내용을 확인한 링크, **△** = 검색 결과로만 확인했고 직접 열어 보지는 못한 링크.
> 대상: 리모델링 시뮬레이터(Blender → glTF/GLB 배치, [리모델링_기획.md](리모델링_기획.md) §8 `model_3d`)에 쓸 LG 가전 모델. 무료 경로만 정리했다.

---

## 0. 한눈에 보기

| # | 방법 | 비용 | 결과물 | 국내 빌트인 | 추천 용도 |
|---|---|---|---|---|---|
| 1 | LGE.COM 치수 → Blender 직접 모델링 | 0원 | 정확한 치수의 단순 모델 | ✓ 전부 | **기본값** (설치 가능 여부 판정) |
| 2 | KIPRIS 디자인 도면 | 0원 | LG 출원 6면도·사시도 이미지 | ✓ | 1번 모델을 다듬을 때 참고 도면 |
| 3 | Sketchfab 무료 LG 모델 | 0원 (로그인) | GLB 바로 받기 | ✗ (미국·유럽 모델) | 냉장고·에어컨 시연용 |
| 4 | CGTrader 무료 LG 인스타뷰 | 0원 (로그인) | BLEND, OBJ, FBX | ✗ | 냉장고 1종 |
| 5 | 3D Warehouse | 0원 (로그인) | SKP | ✗ | 비추천 (품질 낮음) |
| 6 | TRELLIS.2 무료 데모 | 0원 (GPU 할당량) | 사진 1장 → GLB | ✓ (사진만 있으면) | 시연 핵심 제품 3~5개 |
| 7 | 매장 스캔 (KIRI Engine, Scaniverse) | 0원 | 스캔 → GLB | ✓ | 6번이 안 될 때 대안 |
| 8 | Meshy 무료 크레딧 | 0원 (월 100크레딧) | 사진 → GLB | ✓ | 6번 보조 |
| 9 | 연구용 데이터셋 | 0원 | 일반 가전 모델 | ✗ (LG 아님) | AI 안경 학습 데이터용 |

---

## 1. LGE.COM 치수로 Blender에서 직접 만들기 (기본 경로)

**왜 기본인가:** 국내 빌트인 SKU 전체를 0원으로 커버하고, 치수가 공식 값이라 설치 가능 여부 판정에 그대로 쓸 수 있다.

### 1-1. 치수 확인 ✓
1. LGE.COM에서 제품 페이지를 연다. 예: [LG 디오스 빌트인 타입 오브제컬렉션 냉장고 M620GSS351S](https://www.lge.co.kr/refrigerators/m620gss351s) ✓
2. 페이지 아래 **"제품 상세 스펙"** 영역으로 스크롤한다.
3. 정면·측면 치수 그림이 있다. M620GSS351S 기준 **가로 914 × 높이 1,860 × 깊이 698 mm** (2026-11-20 확인).
4. **"제품 스펙 더보기"**를 누르면 세부 스펙이 펼쳐진다.
5. 확인한 값을 기획서 `product_dims_mm`에 출처 URL, 확인 날짜와 함께 적는다.

> 이 정면·측면 그림은 6번 TRELLIS.2의 입력 이미지나, Blender의 참고 이미지로도 쓸 수 있다.

### 1-2. Blender로 박스 모델 만들기
1. [Blender 다운로드](https://www.blender.org/download/) △ (무료)
2. 기본 큐브를 선택하고 `N` 키 → **Item → Dimensions**에 미터 단위로 입력한다.
   - X(가로) `0.914`, Y(깊이) `0.698`, Z(높이) `1.86`
3. `Ctrl+A` → **Scale**로 크기를 적용한다.
4. 문 분할선: Edit 모드에서 `Ctrl+R`(Loop Cut)로 냉장실과 냉동실 경계를 나눈다.
5. 재질: Material → Principled BSDF에서 Base Color를 제품 색으로, Roughness를 낮춰 광택을 준다.
6. (선택) 정면 사진 붙이기: 앞면만 선택 → `U` → **Project from View** → 이미지 텍스처 연결.
7. 내보내기: **File → Export → glTF 2.0** → Format을 **glTF Binary (.glb)**로 선택. [Blender glTF 매뉴얼](https://docs.blender.org/manual/en/latest/addons/import_export/scene_gltf2.html) △

> 기획서 F4(blender-worker)에서 이 과정을 bpy 스크립트로 자동화하면 SKU JSON만으로 GLB를 만들 수 있다.

---

## 2. KIPRIS 디자인 도면 (국내 모델의 형태 참고) ✓

**얻는 것:** LG전자가 출원한 국내 디자인의 공식 도면 이미지. 3D 파일은 아니고 형태 참고용이다.

1. [KIPRIS 디자인 검색](https://www.kipris.or.kr/khome/search/searchResult.do?tab=design) ✓를 연다 → 상세검색 창이 뜬다.
2. **디자인** 탭에서 다음 두 칸을 채운다.
   - **물품명칭(IT)**: `냉장고` (또는 `세탁기`, `식기세척기`, `오븐`, `정수기`, `김치냉장고`)
   - 아래로 스크롤 → **인명정보 → 출원인(AP)**: `엘지전자`
3. **검색하기**를 누른다. 검색식은 `IT=[냉장고]*AP=[엘지전자]`이고, 2026-11-20 기준 **1,470건**이 나왔다.
4. 결과 카드(도면 썸네일)를 누르면 오른쪽에 상세가 열린다 → **도면정보**에서 **1.1~1.7** 도면마다 **다운로드 / 크게보기**가 있다.
5. Blender에서 **Add → Image → Reference**로 정면·측면 도면을 깔고 1번 박스 모델을 다듬는다.

> 주의: 등록 디자인은 디자인권 보호 대상이다. 내부 시연과 형태 참고용으로만 쓴다.
> 찾고 있는 제품과 같은 디자인인지 모델명으로는 매칭이 안 될 수 있다. 출원일과 도면 형태로 판단해야 한다.

---

## 3. Sketchfab 무료 LG 모델 (GLB 바로 받기) ✓

**검색 링크:** [Sketchfab "LG refrigerator" 다운로드 가능 모델](https://sketchfab.com/search?features=downloadable&q=LG+refrigerator&type=models) ✓

2026-11-20 Sketchfab 공개 API로 **무료 다운로드 가능**하고 이름에 LG가 들어간 모델을 확인한 목록:

| 모델 | 라이선스 | 면 수 | 링크 |
|---|---|---|---|
| LG InstaView™ Refrigerator (638L, 문 애니메이션 가능) | CC BY | 355k | [열기](https://sketchfab.com/3d-models/lg-instaviewtm-refrigerator-c29372d100e64721b4e4a001664f9f7b) ✓ |
| LG Refrigerator LFXS24566S | CC BY | 4.5k | [열기](https://sketchfab.com/3d-models/lg-refrigerator-lfxs24566s-c9570df7f7014be0b2870d327eba6b35) ✓ |
| LG Refrigerator LMXS30776S | CC BY | 5.3k | [열기](https://sketchfab.com/3d-models/lg-refrigerator-lmxs30776s-b00nfbv86g-2556bb64f1414de7afb8a299097ef279) ✓ |
| LG Refrigerator LFX25974ST | CC BY | 4.5k | [열기](https://sketchfab.com/3d-models/lg-refrigerator-lfx25974st-b005vv62qy-98c8ae79830e423a9fb89d8029e02c8a) ✓ |
| lg fridge | CC BY | 730k | [열기](https://sketchfab.com/models/5de5d2a82a8845fd951e0fdc4674b864) |
| Fridge LG 243L Top Mount | CC BY | 840 | [열기](https://sketchfab.com/models/9c48cce97126455faa4b00c0ffa2387c) |
| LG 2.5kW DUALCOOL Premium 에어컨 | CC BY | 211k | [열기](https://sketchfab.com/models/eded68e4a0f64a0088724a0985452a96) |
| air conditioner LG | CC BY | 555k | [열기](https://sketchfab.com/models/4b7e70e820b445a0b548a3fcab33d1e8) |
| Microwave LG MB 63R35GIB | CC BY-NC (비상업) | 2.7k | [열기](https://sketchfab.com/models/b6ccf333e35748a895906b635dc8bb1a) |
| LG Gas Dryer | CC BY-NC-SA (비상업) | 164k | [열기](https://sketchfab.com/models/4647aab678444508911060bd7499933d) |

**받는 법**
1. Sketchfab 무료 회원가입 후 로그인한다.
2. 모델 페이지 → **Download 3D Model** → **GLB (autoconverted)**를 고른다.
3. **CC BY**는 출처 표기가 조건이다. 발표 자료나 크레딧에 `모델명 by 작성자 (Sketchfab), CC BY`와 링크를 적는다.

**알아둘 점**
- **무료 LG 세탁기는 없었다** (검색 결과는 세탁기 버튼 부품 1개뿐). 세탁기는 6번이나 1번으로 만든다.
- **국내 오브제컬렉션 모델**(식기세척기 DUBJ2EA, 정수기 WD503ACB, 컨버터블 냉동고, 광파오븐 ML32EW1)도 Sketchfab에 있지만 모두 **유료(각 $10), 다운로드 불가 상태**다. 일부는 Editorial 라이선스다. 예: [오브제컬렉션 냉장고](https://sketchfab.com/3d-models/lg-objet-collection-refrigerator-0994492ae1af4b3d8eeba539ad0603c3) ✓
- 면 수가 수십만 개인 모델은 웹 뷰어에서 무겁다. Blender에서 **Decimate** 모디파이어로 줄인 뒤 내보낸다.

---

## 4. CGTrader 무료 LG 인스타뷰 ✓

- 링크: [Fridge LG instaview (Free)](https://www.cgtrader.com/free-3d-models/interior/kitchen/fridge-lg-instaview) ✓
- 라이선스: **Royalty Free License (no AI)**. 개인·상업 용도 무료이지만 AI 학습에는 쓰면 안 된다.
- 파일: BLEND(Blender 2.91 Cycles, 28.8MB), OBJ, FBX, STL. 색상 2종(다크블루, 메탈)
- 받는 법: 로그인 → **Download**
- `.blend`를 Blender로 열고 glTF로 내보내면 된다.
- 참고: CGTrader 검색 페이지 URL은 자동 접속으로는 404가 나서 직접 확인하지 못했다. 사이트에서 "Free" 필터를 켜고 `LG`로 검색하면 된다.

---

## 5. 3D Warehouse (비추천) ✓

- 예시: [LG LRFVC2406S](https://3dwarehouse.sketchup.com/model/1236c0c3-59d3-49b6-ad16-b9c6d74eed8d/LG-LRFVC2406S) ✓
  - **다각형 25개, 322KB**. 사실상 박스에 제품 사진을 입힌 모델이다.
- **로그인해야 다운로드**할 수 있다. 검색 결과도 로그인하지 않으면 화면에 나오지 않았다.
- Blender로 가져오려면 무료 [SketchUp Importer 애드온](https://github.com/martijnberger/sketchup_importer) △이 필요하다. 최신 SKP 버전은 안 열릴 수 있으니 다운로드할 때 **구버전 SKP**를 고른다.
- 결론: 1번으로 직접 만드는 것과 품질 차이가 없어서 굳이 쓸 이유가 적다.

---

## 6. TRELLIS.2: 사진 1장 → GLB (무료 데모) ✓

- 데모: [microsoft/TRELLIS.2 (Hugging Face Space)](https://huggingface.co/spaces/microsoft/TRELLIS.2) ✓. ZeroGPU에서 동작 중이었다.
- 앱만 바로 열기: [microsoft-trellis-2.hf.space](https://microsoft-trellis-2.hf.space) ✓
- 모델 라이선스: **MIT** ([모델 카드](https://hf.co/microsoft/TRELLIS.2-4B)) → 결과물 사용이 자유롭다.
- 사진 여러 장 버전: [Trellis.2.multiview](https://hf.co/spaces/opsiclear-admin/Trellis.2.multiview) △

**사용 순서** (데모 화면 안내문 기준)
1. Hugging Face에 로그인한다. 무료 계정은 GPU 할당량이 적고, 로그인하지 않으면 더 적다.
2. **Image Prompt**에 사진을 올린다. 화면 안내대로 **배경이 투명한 PNG(전경만 남긴 것)**가 가장 좋다.
3. **Resolution**은 1024를 권장한다. 1536은 더 정밀하지만 느리다.
4. **Generate** → 미리보기를 확인한다.
5. **Extract GLB** → 다운로드한다. 화면 안내에 따르면 30초 이상 걸리고 면 수에 상한이 있다.
6. Blender로 가져와 **1번에서 확인한 실측 치수로 크기를 맞춘 뒤** 다시 GLB로 내보낸다.

**팁**
- 정면 사진 1장이면 뒷면은 AI가 추측한다. **비스듬한 3/4 각도 사진**이 결과가 좋다.
- 사진 저작권: LGE.COM 제품 이미지는 LG 저작물이다. 내부 시연용이라면 문제가 적겠지만, **베스트샵에서 직접 찍은 사진**이 가장 깔끔하다.
- 내 PC에서 직접 돌리려면 NVIDIA **VRAM 24GB 이상**이 필요하고, 공식 지원은 Linux뿐이다 ([설치 요구사항](https://deepwiki.com/microsoft/TRELLIS.2/2.1-installation) △). 팀 PC라면 데모 Space를 쓰는 게 현실적이다.

---

## 7. 매장에서 직접 스캔

| 앱 | 무료 범위 | GLB | 링크 |
|---|---|---|---|
| **KIRI Engine** | 4.0부터 Photo Scan 내보내기 무제한 (Basic 무료) | ✓ | [kiriengine.app](https://www.kiriengine.app/) △ · [App Store](https://apps.apple.com/us/app/kiri-engine-3d-scan-edit/id1577127142) △ |
| **Scaniverse** | 기기 내 처리 무료 | ✓ (OBJ, GLB, USDZ 등) | [scaniverse.com](https://scaniverse.com/) △ |
| Polycam | 무료는 glTF 내보내기만, 사진 150장 제한 | glTF만 | — |

**스캔 순서**
1. 베스트샵 직원에게 촬영 허락을 받는다.
2. Photo Scan 모드로 제품 주위를 높이를 바꿔 가며 2~3바퀴 돌며 촬영한다.
3. 결과를 GLB로 내보내고 → Blender에서 실측 치수로 크기를 맞춘다.

**한계:** 가전은 광택·유리 표면이라 일반 사진 스캔이 잘 안 된다. KIRI의 반사 표면용 모드(Featureless Object Scan)가 무료 범위인지는 확인하지 못했다.

---

## 8. Meshy 무료 크레딧 (TRELLIS.2 보조)

- [Meshy](https://www.meshy.ai/) △ · [요금·크레딧 안내](https://docs.meshy.ai/pricing) △
- 무료 **월 100크레딧**이고, Image to 3D 1회에 20크레딧이 들어 **월 약 5개**를 만들 수 있다.
- 무료 결과물은 **CC BY 4.0**이라 출처 표기가 필요하다.
- Tripo도 무료 크레딧이 있지만 비상업 조건으로 보이고, 공식 확인은 못 했다.

---

## 9. 연구용 데이터셋 (LG 아님, AI 안경·홈캠 학습용)

- **Objaverse**: [Hugging Face 데이터셋](https://huggingface.co/datasets/allenai/objaverse) △. 80만 개 이상이고 모델마다 CC 라이선스가 표시돼 있다.
- **PartNet-Mobility (SAPIEN)**: [sapien.ucsd.edu/browse](https://sapien.ucsd.edu/browse) △. 냉장고·세탁기·식기세척기·전자레인지를 포함하고 문이 열리는 구조까지 들어 있다. 이번 확인 때 브라우저로 열리지 않았으니 직접 접속해 보고, 가입과 이용 조건을 확인해야 한다.

---

## 10. 무료처럼 보이지만 피할 것

- **Hunyuan3D**: 라이선스에서 **한국을 적용 대상에서 뺐다** ([비교 글](https://www.3daistudio.com/blog/trellis-2-vs-hunyuan-3d-differences-explained) △).
- **Sketchfab 오브제컬렉션 모델**: 유료이고 일부는 Editorial(보도·비상업용)이다.
- **Free3D LG 모델**: 이번 확인 때 접속이 차단(403)됐다. 일부는 Editorial Only라는 검색 결과가 있으니 직접 열어 라이선스를 확인해야 한다. [Free3D LG 식기세척기](https://free3d.com/3d-model/lg-dishwasher-1-8133.html) △
- **CC BY-NC 모델**(전자레인지, 건조기): 비상업 조건이다. 학교 과제 시연은 괜찮을 수 있지만 LG 사내 활용으로 이어지면 문제가 될 수 있다.

---

## 리모델링 시뮬레이터용 무료 조합 (추천)

1. **전 SKU 기본 = 1번(치수 박스)**. 자동 생성으로 0원, 판정 정확도도 그대로다.
2. **형태 보강 = 2번(KIPRIS 도면)**. 시연에 나오는 제품만 도면을 깔고 모서리, 손잡이, 도어 분할을 맞춘다.
3. **시연 하이라이트 3~5개 = 6번(TRELLIS.2)**. 매장에서 직접 찍은 사진으로 생성한 뒤 실측 치수로 크기를 맞춘다.
4. **냉장고 비교 시연 = 3번(Sketchfab CC BY)**. 해외 모델이므로 "형태 예시"로만 쓰고, 크레딧을 표기한다.
5. AI 생성 결과가 별로면 **7번(매장 스캔)**으로 대체한다.
