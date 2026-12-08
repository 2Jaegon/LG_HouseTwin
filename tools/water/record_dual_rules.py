from pathlib import Path
import json
from installation_review import evaluate_installation
R=Path(__file__).resolve().parents[2];P=R/'models/lg/water-purifiers/WU923ACB/metadata/contract.json';O=R/'docs/water/WU923ACB-review'
m=json.loads(P.read_text('utf8'));facts={}
for key,value,datum in [('sink_hole',28,'싱크볼 출수부 고정 구멍 지름; 전선 통과 구멍과 별개'),('ring_seating',52,'구멍 중심 주위 상면 데코링이 연속 평탄하게 안착하는 원형 영역 지름'),('underside_fixing',[102,70],'싱크볼 하판 출수부 고정 위치의 유효 가로×세로; 배관·보강대 침범 제외')]:
 facts[key]=dict(value=value,unit='mm',applies_to_skus=['WU923ACB'],sku='WU923ACB',installation='under_sink / sink_bowl_mount',status='verified',source_url='https://www.lge.co.kr/story/user-guide/lg-water-purifiers-install-guide',page=None,section='빌트인 정수기 순서 2 / 싱크볼 환경',datum=datum,checked_at='2026-12-08',applicability='Exact WU923ACB PDP links this installation guide; sink-bowl section is general built-in mounting guidance. WU923AS size example is not used to infer part dimensions.',manual_page_29_crosscheck='pending: supplied PDF and official HTML could not be retrieved')
m['sink_bowl_mounting']=facts
P.write_text(json.dumps(m,ensure_ascii=False,indent=2),'utf8')
cases=[]
for width,depth in [(101,70),(102,69),(102,70)]:
 site=dict(mounting_surface='sink_bowl',underside_fixing=dict(width_mm=width,depth_mm=depth),evidence={'underside_fixing':dict(kind='measured',measurement_point='synthetic sink-bowl underside rectangle')})
 result=evaluate_installation(m,site);cases.append(dict(synthetic=True,input=site,result=result))
(O/'mounting-boundaries.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2),'utf8')
review=dict(confirmed_rules=facts,unconfirmed_rules=['manual p.29 cross-check','ceramic countertop drilling applicability','precise rotation axis/zero/end stops','hidden connections and route anchors','external component dimensions and complete inventory','numeric filter replacement envelope'],current_space={'status':'unknown','reason':'No measured user kitchen supplied. Boundary samples are synthetic, not an installation approval.'},whole_installation_evidence_verified=False)
(O/'installation-review.json').write_text(json.dumps(review,ensure_ascii=False,indent=2),'utf8')
print('Recorded 3 independent mounting rules and boundary results; aggregate installation remains unknown')
