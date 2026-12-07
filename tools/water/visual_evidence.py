"""Additional observed official imagery. Does not certify estimated CAD details."""
from pathlib import Path
import json
R=Path(__file__).resolve().parents[2]
path=R/'models/lg/water-purifiers/WD522MC/metadata/contract.json'
m=json.loads(path.read_text('utf8'))
url='https://static.lge.co.kr/kr/images/water-purifiers/md10822828/gallery/medium11.jpg'
def fact(value,datum):return dict(value=value,unit='mm',sku='WD522MC',placement='countertop',source_url=url,page='PDP gallery media-2 / medium11',datum=datum,status='verified_image_label',checked_at='2026-12-04')
m['visual_evidence']={'body_whd_mm':fact([132,363,359],'dimension arrows on body without drip tray'),'outlet_height_mm':fact(230,'image lower baseline to underside of outlet canopy; cup usability with tray not certified'),'sources':[url,'https://www.lge.co.kr/product/water-purifiers/wd522mc','https://gscs-manual.lge.com/CWZ/MFL05897501/ko-kr/main.html#topic_16','https://gscs-manual.lge.com/CWZ/MFL05897501/ko-kr/main.html#topic_18'],'observed_features':['black full-width upper control panel','beige lower dispensing control strip','recessed fluted front panel','removable drip tray','downward nozzle'],'unverified':['canopy projection','tray depth','rear connection position','rib pitch','control icon detail'],'appearance_score':None,'appearance_over_90':False}
m['dimension_datum_review']={'spec_depth_mm':451,'image_body_depth_mm':359,'status':'confirmation_needed','note':'Keep both source datums. Do not equate 451 with tray-included depth without explicit evidence.'}
m['motion']['vertical_movement']={'supported':True,'source_url':'https://www.lge.co.kr/product/water-purifiers/wd522mc','section':'automatic up/down outlet: maximum 60mm','manual_url':'https://gscs-manual.lge.com/CWZ/MFL05897501/ko-kr/main.html#topic_23','travel_mm':60,'unit':'mm','sku':'WD522MC','datum':'maximum relative vertical travel; local zero at raised preview pose','node':'DesktopOutletPivot','status':'travel_verified_moving_geometry_unverified','preview_only':True,'enabled':True}
path.write_text(json.dumps(m,ensure_ascii=False,indent=2),'utf8')
all_models=[json.loads(p.read_text('utf8')) for p in (R/'models/lg/water-purifiers').glob('*/metadata/contract.json')]
(R/'integration/water/catalog-delta.json').write_text(json.dumps(dict(products=all_models,merge_policy='only target purifier keys'),ensure_ascii=False,indent=2),'utf8')
