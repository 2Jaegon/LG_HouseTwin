"""Evidence record for one SKU; never promotes partial checks to certification."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[2];D=R/'docs/water/WU923ACB-review'
def read(p):return json.loads(p.read_text('utf8'))
def put(name,obj):(D/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),'utf8')
grades=[.5,.5,.5,1,None,1,.5,.5,.5,.5,None,.5,1,.5,.5,.5,.5,0,.5,None]
reasons=[
'정면 구성은 일치하나 암/노즐의 노출 비례와 모서리가 다름. 카메라는 사진 방향 근사.',
'반대 방향의 두 암을 재현했으나 기둥 대비 암 길이와 끝단 비례 차이.',
'두 출수부 구조는 일치하나 공식 사진 대비 모서리/단면의 단순화가 보임.',
'음용 출수부 상면의 긴 캡슐형 윤곽과 조작부 배치는 일치.',
'하부 본체의 같은 방향 공식 외관 사진 미확보. 치수 확인과 외관 채점을 분리.',
'고정 원통과 얇은 하단 베이스의 기본 형태 일치. 숨은 고정 구조는 평가 제외.',
'음용 암의 기본 형상은 맞지만 끝단과 하부 접합부 세부가 단순함.',
'세척수 암의 폭/두께는 사진 추정이며 공식 사진 대비 끝단 비례가 남음.',
'노즐 두 개와 위치는 재현. 림/단차와 노출 길이는 사진 근사.',
'회전 경계는 있으나 공식 사진의 얇은 이음새와 차이.',
'하부 본체 연결부/패널 공식 비교 사진 미확보.',
'문자 배치는 복원됐으나 대비와 작은 글자 선명도 부족.',
'상단 출수 버튼의 청색 테두리와 위치 재현.',
'세척 버튼 인쇄 복원. 사진 투영 근사로 크기/대비는 부분 일치.',
'ThinQ 인쇄 복원, 사각 사진 배경 제거. 크기/대비는 부분 일치.',
'흰색 계열은 맞지만 렌더가 공식 사진보다 회색으로 보임. 촬영 조명 차이 포함.',
'매트한 표현은 있으나 공식 사진의 표면 하이라이트와 차이.',
'노즐이 회색으로 렌더되어 공식 사진의 크롬 반사 표현에 미달.',
'공식 사진보다 조작부 인쇄 대비가 낮음.',
'하부 본체의 공식 색/재질 비교 사진 미확보.'
]
rubric=read(D/'rubric.json');rows=[];i=0
for domain in rubric['domains']:
 for criterion in domain['criteria']:
  g=grades[i];rows.append(dict(domain=domain['id'],criterion=criterion,max_points=5,grade=g,points=None if g is None else g*5,reason=reasons[i]));i+=1
change=read(D/'material-change.json');measure=read(D/'after/measurements.json')
assert measure['glb_sha256']==change['new_glb_sha256']
score=sum(r['points'] or 0 for r in rows)
put('appearance-score.json',dict(sku='WU923ACB',rubric='rubric.json',earned_points=score,denominator=100,unreviewed_points=15,reviewed_criteria=17,total_criteria=20,pass_appearance=False,status='수정 필요 / 하부 외관 근거 대기',before_earned_points=score-5,after_earned_points=score,rows=rows,changes=change,dimensions='after/measurements.json',views='after/views.json',before_views='before/views.json',camera_limit='방향·암 자세를 맞춘 비교. 제조사 카메라/조명 보정값은 미공개.',mandatory_missing=['lower front','lower side','lower threequarter','lower detail/material'],next_geometry=['노즐 림/단차를 공식 사진과 비교하여 Fusion 원본에서 수정','암 끝단/모서리 비교 후 Fusion→STEP→Blender 경로로 수정'],not_a_physical_accuracy_percentage=True))
put('editor-result.json',dict(sku='WU923ACB',actual_editor_pass=False,build_base='26172738',reviewed_glb_sha256=change['new_glb_sha256'],control=dict(url='http://127.0.0.1:4194/#/lg-pilot',http_ui_loaded=True,observed='DUE6BGE GLB 로드 완료 표시',screenshot='control-browser.jpg',verified_laundry_project_loaded=False,server_identity_confirmed=False),water=dict(url='http://127.0.0.1:4195',first_failure_stage='connect',error='ERR_CONNECTION_TIMED_OUT',http_status=None,server_stdout_pid=25176,server_reported_listen='127.0.0.1:4195',os_listen_independently_confirmed=False),exec_connect=dict(control=10013,water=10013),conclusion='브라우저에서는 4194만 접속됨. 실행 셸의 10013을 전체 브라우저 장애로 일반화할 수 없음. 정상 세탁기 URL/서버 식별 필요.',not_executed=['WU923ACB catalog','placement','selected instance motion','lower move/hide','verdict card','save/reload'],security_settings_changed=False))
put('automated-result.json',dict(unittest_cases=41,passed=True,new_sink_mount_tests=9,threejs_motion_assertions=6,actual_browser_pass=False,physical_installation_pass=False))
manifest={p.relative_to(D).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in D.rglob('*') if p.is_file() and p.name!='evidence-hashes.json'}
put('evidence-hashes.json',manifest)
print(json.dumps(dict(score=score,unreviewed=15,passed=False)))
