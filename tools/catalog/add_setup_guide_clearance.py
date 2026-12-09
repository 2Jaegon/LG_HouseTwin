"""LGE.COM 설치가이드의 설치 여유(옆·위·뒤)와 필요 공간을 냉장고·김치냉장고·세탁기·건조기·워시타워·식기세척기에 넣는다.

출처마다 가이드가 모델(또는 '동일 적용 모델', '추가 적용 모델', 모델명 앞글자)을 직접 적은 경우만 넣는다.
가이드에 없는 모델은 건드리지 않는다 (null 그대로). 2026-12-08 확인. 자세한 근거는 docs/catalog-sources.md '설치가이드 이격 (2026-12-08)'.
사용: python tools/catalog/add_setup_guide_clearance.py <저장소 경로>
"""
import json
import sys
from pathlib import Path

CHECKED = "2026-12-08"
PAGE_CHECKED = "2026-12-09"
FRIDGE = "https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide"
LAUNDRY = "https://www.lge.co.kr/story/setup-guide/washer-installation-guide"
LAUNDRY_GENERAL = "https://www.lge.co.kr/story/user-guide/washing-machines-and-dryers-install-guide"
DISH = "https://www.lge.co.kr/story/user-guide/dishwashers-install-guide"
PAGE = "https://www.lge.co.kr"  # 제품 페이지 (2026-12-09 확인)
MANUAL = "https://gscs-b2c.lge.com/open/downloadFile?fileId="  # LG 매뉴얼 페이지가 모델에 연결한 사용설명서 PDF

# (모델들, 옆(한쪽), 위, 뒤, 필요 공간 w·h·d, 설명)
RULES = [
    # 냉장고 (Fit & Max 26년형: 뒤 여유는 따로 없고 '깊이 700 이상(제품+후면 여유)')
    (["G646GBB021", "G646GBB031", "G646GBB341", "G646MEE021"], 4, 9, None, (None, 1869, 700),
     f"상냉장/하냉동 600L (26년형・G646): 측면 4mm·도어 상단 9mm 이상, 장 높이 1,869·깊이 700 이상(720 권장): 냉장고 설치가이드 {FRIDGE}"),
    (["D646GBB041", "D646MEE021", "D646SLL041"], 4, 9, None, (None, 1869, 700),
     f"상냉장/하냉동 (컨버터블 드로어) 600L (26년형・D646): 측면 4mm·상단 9mm 이상, 장 높이 1,869·깊이 700 이상(720 권장): 냉장고 설치가이드 {FRIDGE}"),
    (["Q405MEE131", "Q405MEE133"], 4, 9, None, (None, 1869, 700),
     f"모던엣지 400L (26년형・Q405): 측면 4mm·상단 9mm 이상, 장 높이 1,869·깊이 700 이상(720 권장): 냉장고 설치가이드 {FRIDGE}"),
    (["M616GBB0M1"], 4, 15, 25, (919, 1875, 700),
     f"상냉장/하냉동 600L (25년형・M626), 동일 적용 모델 M616 (25년형): 측면 4mm·상단 15mm·후면 25mm, 장 안쪽 919×1,875×700 이상: 냉장고 설치가이드 {FRIDGE}"),
    (["M876GBB231", "M876GBB582"], 50, 20, 50, (None, 1880, 968),
     f"STEM 베이직 800L (25년형・M876) 프리스탠딩: 측면·후면 벽과 50mm, 도어 상단 20mm 이상, 높이 1,880·깊이 968 이상: 냉장고 설치가이드 {FRIDGE}"),
    (["S836MDS002", "S836MEE022"], 50, 20, 50, (None, 1810, 963),
     f"양문형 800L (25년형・S836) 프리스탠딩: 측면·후면 벽과 50mm, 상단 20mm 이상, 높이 1,810·깊이 963 이상: 냉장고 설치가이드 {FRIDGE}"),
    # 제품 페이지 (2026-12-09): Fit & Max STEM 페이지 '냉장고 상단은 최소 9mm', '좌우 간격 4mm 이상'. 뒤 여유는 페이지에 없음
    # + 제품 사용설명서 32쪽: '후면 벽 사이 최소 2.5 cm', '문 위쪽과 가구장 사이 최소 1.5 cm' → 위 최소 9(페이지)·최대 15(설명서)
    (["P606GBB092"], 4, 9, 25, None,
     f"STEM Fit & Max (P606): 좌우 4mm·상단 9mm 이상, 2대 페어 설치 때 사이 8mm: 제품 페이지 {PAGE}/refrigerators/p606gbb092 / 후면 2.5cm·문 위 1.5cm: 제품 사용설명서 32쪽 {MANUAL}bR29vOS4B1oYl8i5Ad420Q",
     {"top_max": 15}),
    # 김치냉장고
    (["Z386GBB221", "Z386GBB281", "Z386GQQ261", "Z386MEE241", "Z386MQQ221", "Z386SLL261", "Z386SLL281", "Z386SVV261",
      "Z386SVV281"], 4, 9, None, (705, 1869, 700),
     f"김치냉장고 300L (26년형・Z386): 측면 4mm·상단 9mm 이상, 장 안쪽 폭 705·높이 1,869·깊이 700 이상(720 권장): 냉장고 설치가이드 {FRIDGE}"),
    (["Z484GBB172", "Z484GBB173"], 4, 15, 25, (843, 1875, 700),
     f"김치냉장고 400L (25년형・Z484): 측면 4mm·상단 15mm·후면 25mm, 장 안쪽 843×1,875×700 이상: 냉장고 설치가이드 {FRIDGE}"),
    (["Z330MEEF11"], 50, 20, 50, (None, 1807, 787),
     f"김치냉장고 300L (21년형・Z330): 도어 상단 20mm, 측면·후면 벽 50mm, 높이 1,807·깊이 787 이상: 냉장고 설치가이드 {FRIDGE}"),
    # + 제품 사용설명서: '제품과 벽면 사이 최소 10 cm', '좌우 벽면에서 최소 10 cm' → 뒤 최소 50(가이드)·최대 100(설명서), 옆 100
    (["Z225MEE151"], 100, None, 50, (None, 949, 741),
     f"김치냉장고 (뚜껑형)200L (25년형・Z225): 후면 벽과 50mm 이상, 높이 949·깊이 741 이상: 냉장고 설치가이드 {FRIDGE} / 벽면·좌우 벽면 10cm: 제품 사용설명서 19쪽 {MANUAL}TiyGqF6g74KLITSzB7JQ",
     {"back_max": 100}),
    (["Z135MEE123"], 100, None, 50, (None, 900, 662),
     f"김치냉장고 (뚜껑형)100L (25년형・Z135): 후면 벽과 50mm 이상, 높이 900·깊이 662 이상: 냉장고 설치가이드 {FRIDGE} / 벽면·좌우 벽면 10cm: 제품 사용설명서 17쪽 {MANUAL}qGPNLRg4X5sYBHEGDN4ZNQ",
     {"back_max": 100}),
    # 세탁기: FX25 섹션(추가 적용 FX24/FX23/FG24/F24)과 F17 섹션. 수도꼭지가 옆에 있으면 그쪽 100mm 더 (현장)
    (["FX25GAR", "FX25EAR", "FG24EN", "F24WDLPR", "F24VDSPR", "F24WDWPR", "FX23GNGR", "FX23WNAR", "F17NTPR"], 20, 5, 100, None,
     f"세탁기: 좌우 20mm·상단 5mm·뒤 100mm (권장, 수도꼭지 쪽 100mm 추가): 세탁기 설치가이드 {LAUNDRY}, {LAUNDRY_GENERAL}"),
    # 건조기: RD25 섹션(추가 적용 RD22/RD21/RD20/RD19/RH19/RH18/RG20/RG19/RG18)과 RH10 섹션
    (["RD20ENER", "RD20KNTR", "RD21ESER", "RD20WSQR", "RD20VNR", "RD25VSR", "RD25ESER", "RD25TSR", "RD20WNR", "RD21GSGR",
      "RD25GSGR", "RD20GNGR", "RD20KNR", "RD25ASR", "RD25ISR", "RD25IS", "RH10VTA", "RH10WTW", "RH10WTA"], 50, 200, 100, None,
     f"건조기: 좌우 50mm·상단 200mm·후면 100mm 이상: 세탁기 설치가이드 건조기 (RD25)·(RH10) {LAUNDRY}"),
    # 워시타워: WA2525 섹션(추가 적용 WL22/WL21/W2520/W2321/W21/W20)
    (["WA2525YMP6R", "WA2525TTP6R", "WA2525UUP6R", "WA2525TAP6R", "WA2525EGP6R", "W2520WZNM", "W2321EEAM"], 50, 110, 50,
     None, f"워시타워 (WA2525): 좌우 각 50mm·상단 110mm·후면 50mm 이상 (수도꼭지 쪽 100mm 추가, 가로 850 이상 권장): 세탁기 설치가이드 {LAUNDRY}"),
    # 광파오븐 (2026-12-09): 제품 페이지 '설치환경' 행 '윗면 20cm 이상, 측면/뒷면 벽과 10cm 이상, 바닥에서 85cm 이상'
    *[([m], 100, 200, 100, None,
       f"광파오븐 설치환경: 윗면 20cm·측면/뒷면 10cm 이상, 바닥에서 85cm 이상: 제품 페이지 {PAGE}/microwaves-and-ovens/{m.lower()}")
      for m in ("MLJ39HW", "MLJ39KR", "MLJ39PR", "MLJ32PWSO", "MLJ32EWSO", "MLJ32HWS", "MLJ32HRS", "MLJ32MRS",
                 "MLJ39EWO", "MLJ39WW", "MLJ39EW", "ML39BW")],
    # 식기세척기: 빌트인 DU*(150mm 걸레받이)·DE*(100mm 낮은 걸레받이). 이격 대신 싱크대 안쪽 치수
    (["DUE4BGL1E", "DUE1BGL1E", "DUE6BGE", "DUE6BGL2E", "DUE6EWL2E", "DUE6BGL1E", "DUE5BGL1E", "DUE6BGL3E", "DUE4BGE",
      "DUE1BGLE", "DUE5BGL2E", "DUE5MBL2E", "DUE6GLE", "DUE5BGHE", "DUE5BGE", "DUE6BGLE", "DUE6GLHE", "DUE6PFL3E",
      "DEE6BGE", "DEE6EWE", "DUB61TBE"], None, None, None, (598, 815, 567),
     f"빌트인 식기세척기 (DU*·DE*): 싱크대 안쪽 폭 598~605·높이 815~880·깊이 567 이상(600 이상 권장), 문 열림 590: 식기세척기 설치가이드 {DISH}"),
    # 제품 사용설명서 (2026-12-09): LG 매뉴얼 페이지가 모델에 연결한 PDF의 '설치하기' 그림 표.
    # 세탁기 단독 설치: A(뒤) 10cm, B(양옆) 2cm, C(위) 0.5cm
    (["FG19VNR", "FG19WNR", "FG21GNR", "FG21KNR", "FG21VNR"], 20, 5, 100, None,
     f"드럼 세탁기 단독 설치: 뒤 10cm·양옆 2cm·위 0.5cm: 제품 사용설명서 (FG19*N*/FG21*N*) 33쪽 {MANUAL}u5wCkEr3mrG8aaEDzmoSSA",
     {"checked": PAGE_CHECKED}),
    (["F21VDSKR", "F19WDWPR"], 20, 5, 100, None,
     f"드럼 세탁기 단독 설치: 뒤 10cm·양옆 2cm·위 0.5cm: 제품 사용설명서 (F19*D*P/F21*D*K) 34쪽 {MANUAL}zbrMvou3sCFtH9PEdsFwHQ",
     {"checked": PAGE_CHECKED}),
    # 워시타워: 수도꼭지가 옆면이면 뒤 A 10cm·수도꼭지 쪽 B 15cm·반대쪽 C 5cm (뒷면이면 A 20·B 30·C 5), 제품 높이 H 189·필요 높이 H' 200 → 위 11cm.
    # 수도꼭지 위치를 모르므로 가장 작은 쪽(옆면)을 넣는다: 양옆 각 5cm 이상, 두 쪽 합 20cm, 뒤 10cm
    *[(skus, 50, 110, 100, (None, 2000, None),
       f"워시타워 사용설명서 ({hdr}) 설치하기: 수도꼭지 옆면일 때 뒤 10cm·수도꼭지 쪽 15cm·반대쪽 5cm, 뒷면일 때 뒤 20cm·수도꼭지 쪽 30cm·반대쪽 5cm, 필요 높이 200cm: {MANUAL}{fid}",
       {"side_total": 200, "side_total_max": 350, "back_max": 200, "checked": PAGE_CHECKED})
      for skus, hdr, fid in (
          (["W2421EEAMR", "W2421EGAMR", "W2421GEAMR", "W2421GGAMR", "W2421WAMR"], "FX24*J***+RD21*J***", "aLkxr5DDeI2DEh115pXZ1A"),
          (["W2420WDR", "W2420EGZR"], "W2420****", "NrcgOse8yFPXw3zrBxAQ"),
          (["W2320WANR"], "FX23WXNWR+RD20WXNW 연결 설명서", "U11YcQs3Na8HSQB3Z5CrYg"),
          (["WA2323EGZNR"], "WA2323***N", "4zKhH2Si3HKodIDwrtxaw"),
          (["WL2521EGNR"], "FL25*JNR*+RL21*JNR", "yo0M1ybkGiwKvk2SMvNQ"),
          (["WL2522EGZUR"], "FL25*JU*R+RL22*JU*R", "U2mwu7Ti86xW5p4FLx6Ebw"))],
    # 냉장고·김치냉장고 사용설명서 '설치할 때 알아두기'(최소) + '고장 신고 전 확인하기'(설치하기에 없는 쪽만, 값이 다르면 최대)
    *[(skus, side, top, back, None, f"{name}: {quote}: 제품 사용설명서 {pg}쪽 {MANUAL}{fid}", {**more, "checked": PAGE_CHECKED})
      for skus, side, top, back, more, name, quote, pg, fid in (
          (["H876GBB011", "H876GBB111", "T876MEE012"], 100, 25, 100, {"top_max": 100}, "냉장고 (GC-B31FDGVE·GC-M31FDGVE·GC-B31FFX9Q)",
           "제품과 벽면 사이 최소 10 cm, 문 위쪽과 설치장 사이 최소 2.5 cm, 천장과 좌우 벽면에서 최소 10 cm", 20, "LuQhmLf8ZMxg8pHShCqA"),
          (["T876MEE1H1", "T876MQQ1H1"], 100, 25, 100, {"top_max": 100}, "냉장고 (GC-M31FFCYE)",
           "제품과 벽면 사이 최소 10 cm, 문 위쪽과 설치장 사이 최소 2.5 cm, 천장과 좌우 벽면에서 최소 10 cm", 22, "OKSVlmUDzoQqSyeRo6kwiw"),
          (["S834MEE111"], 100, 25, 100, {"top_max": 100}, "양문형 냉장고 (GC-M307SM3G)",
           "후면 벽 사이 최소 10 cm, 문 위쪽과 설치장 사이 최소 2.5 cm, 천장과 좌우 벽면에서 최소 10 cm", 20, "fyN8Fmbfo9ACt8EsWzImmg"),
          (["T873MEE111"], 100, 25, 100, {"top_max": 100}, "냉장고 (GC-M31FFQZE)",
           "후면 벽 사이 최소 10 cm, 문 위쪽과 설치장 사이 최소 2.5 cm, 천장과 좌우 벽면에서 최소 10 cm", 20, "a8sdGu0vrerKMqWmu5nkQ"),
          (["A202S", "A202W"], 50, None, 100, {"side_max": 100}, "소형 냉장고 (A202)",
           "제품과 벽면 사이 최소 10 cm, 좌우 벽면에서 최소 5 cm", 15, "TWci44kPqCpQvo02ORjA"),
          (["B053S14", "B053W14", "B103S14"], 100, None, 100, {}, "소형 냉장고 (B053·B103)",
           "제품과 벽면 사이는 최소 10 cm (스캔본, 그림으로 읽음)", 15, "3Ppb5rFuU8tyT5Cj1nLdoQ"),
          (["K135LW123"], 100, None, 100, {}, "김치냉장고 (K135)",
           "제품과 벽면 사이 최소 10 cm, 좌우 벽면에서 최소 10 cm", 17, "qGPNLRg4X5sYBHEGDN4ZNQ"),
          (["K220S111", "K225MB131"], 100, None, 100, {}, "김치냉장고 (K220·K225)",
           "제품과 벽면 사이 최소 10 cm, 좌우 벽면에서 최소 10 cm", 19, "TiyGqF6g74KLITSzB7JQ"))],
]


def main(root: Path) -> None:
    path = root / "data/catalog/products.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    by = {p["sku"]: p for p in raw["products"]}
    n = 0
    for skus, side, top, back, space, note, *more in RULES:
        extra = more[0] if more else {}
        for sku in skus:
            p = by[sku]  # 목록 모델이 카탈로그에 없으면 여기서 멈춘다
            cl = dict(p.get("clearance_mm") or {})
            cl.update({"side": side, "top": top, "back": back})
            for key in ("side_total", "side_max", "side_total_max", "top_max", "back_max"):
                if key in extra:
                    cl[key] = extra[key]
            p["clearance_mm"] = cl
            if space:
                p["required_space_mm"] = dict(zip(("w", "h", "d"), space))
            p["spec_notes"] = [s for s in p.get("spec_notes", []) if "설치가이드 https" not in s and "이격은 제품 페이지에 없음" not in s and "이격은 이 모델 자료에서 확인하지 못해" not in s and not s.startswith(note) and s.split(": ")[0] != note.split(": ")[0]] + [f"{note} ({extra.get('checked') or (PAGE_CHECKED if PAGE in note.split(': ')[-1] and '설치가이드' not in note else CHECKED)} 확인)"]
            n += 1
    path.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(n, "개")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
