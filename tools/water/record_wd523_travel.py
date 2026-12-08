from pathlib import Path
import json
R=Path(__file__).resolve().parents[2];p=R/'models/lg/water-purifiers/WD523VCT/metadata/contract.json';c=json.loads(p.read_text('utf8'))
c['motion']['vertical_movement']=dict(supported=True,enabled=True,travel_mm=70,source_value=7,source_unit='cm',unit='mm',node='DesktopOutletPivot',sku='WD523VCT',installation='countertop',source_url='https://www.lge.co.kr/product/water-purifiers/wd523vct?modelId=MD10801834&pdpType=PURCHASE',page=None,section='상하 무빙 출수구 세부정보',datum='maximum relative travel; raised local pose is illustrative; moving part path unverified',status='travel_verified_moving_geometry_unverified',preview_only=True,checked_at='2026-12-08',evidence_ref='turn139776484view1 L668-L671')
p.write_text(json.dumps(c,ensure_ascii=False,indent=2),'utf8')
q=R/'docs/water/completion-30/dimension-datum-followup.json'
q.write_text(json.dumps(dict(sku='WD523VCT',body_whd_mm=[168,398,400],current_preview_whd_mm=[168,418,485],catalogue_search_excerpt_whd_mm=[168,418,485],source_url='https://www.lge.co.kr/kr/ebook/2026/november/best/best/catImage/662/20261112_best_catalogue.pdf#page=91',source_status='search excerpt only; PDF open failed',action='Keep original geometry. Do not collapse body and outlet-inclusive bounds. Obtain original PDF page before upgrading datum verification.'),indent=2),'utf8')
