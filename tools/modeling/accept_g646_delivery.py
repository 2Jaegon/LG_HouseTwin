"""Record user's acceptance of the G646 web handoff, preserving data limits."""
from pathlib import Path
import json
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/G646GBB341.AKOR'
def read(p):return json.loads(p.read_text('utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
spec=read(m/'metadata/parts-motion.json')
for id in ['door_lower_left','door_lower_right']:
 assert spec['hinges'][id]['official_max_deg'] is None and spec['hinges'][id]['max_deg']==110
p=read(r/'docs/modeling/progress.json');x=p['models']['G646GBB341.AKOR']
x.update(status='web_handoff_accepted_with_documented_limits',delivery_complete=True,active_work=False,handoff_acceptance={'date':'2026-11-30','user_instruction':'Accept G646 as web developer handoff; preserve unknown freezer official maximum and temporary110deg cap','official_data_gate_waived_for_delivery_only':True,'official_freezer_maximum_deg':None,'software_freezer_cap_deg':110,'numeric_factory_linkage_verified':False},next_resume='G646 handoff accepted. Reopen only for a requested fix or new model-specific official data; active modeling moves to M876GBB582.AKOR.')
p['active_model']='M876GBB582.AKOR';dump(r/'docs/modeling/progress.json',p)
q=read(m/'qa/checklist.json');q.update(delivery_accepted_by_user=True,status='Web handoff accepted by user with lower110 software cap and unconfirmed official lower/engineering data retained');dump(m/'qa/checklist.json',q)
(m/'integration/HANDOFF-RELEASE-KO.md').write_text('''# G646 웹 개발자 전달본 — 사용자 수용

2026-11-30 사용자 지시에 따라 현재 웹 전달본을 정리했습니다.
냉동문 공식 최대각은 미확인(null), 하부 소프트웨어 제한은0–110°로 유지합니다.
복합 경첩 경로는 G646 설치 도면에 맞춘 가상 재현이며 제조 기구 수치가 아닙니다.
이 한계를 수용한 전달 완료이며 공식값 검증 게이트를 통과시킨 것은 아닙니다.

사용 파일: web/G646GBB341-interactive.glb, metadata/parts-motion.json,
integration/g646-controller.mjs와 g646-kinematics.mjs.
연결·좌표·회전·개폐·재질 규약은 WEB-DEVELOPER-KO.md를 따릅니다.
현재 GLB/BLEND/F3D/STEP 형상과 애니메이션은 변경하지 않았습니다.
실제 r160 화면 검수와 추가 냉동문 검사는 qa/viewer-review.json,
qa/freezer-r160-review.json, qa/freezer-followup.json에 있습니다.

원격 저장의 기준은 origin/jiyeonson입니다. Git LFS pull 후 사용하세요.
웹 배포나 개발자에게 별도 메시지 발송은 수행하지 않았습니다.
다음 제작 대상은 M876GBB582.AKOR이며 G646 내부 세부 제작은 재개하지 않습니다.
''','utf-8')
(r/'docs/modeling/NEXT.md').write_text('''# Active model: M876GBB582.AKOR

G646GBB341.AKOR is accepted as the web developer handoff with documented limits.
Keep freezer official_max_deg=null, software0..110 and reconstructed hinge path.
Do not reopen G646 investigation without new evidence or a requested fix.
Delivery notes: models/lg/refrigerators/G646GBB341.AKOR/integration/HANDOFF-RELEASE-KO.md.

Continue M876GBB582 from its b125 M876-KnockOn-AutoIce baseline. Preserve inputs.
Inspect existing F3D/STEP/BLEND/GLB, official gallery/manual, and double MagicSpace.
Main upper door and each outer MagicSpace door must be separate parent/child nodes.
M876 is freestanding; never reuse G646 Fit&Max path or its110deg upper limit.
Commit/push each meaningful stage to origin/jiyeonson; keep WIP limitations explicit.
''','utf-8')
print('G646 user-accepted handoff recorded; active model M876GBB582.AKOR')
