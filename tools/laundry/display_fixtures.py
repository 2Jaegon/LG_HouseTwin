from research import *
from installation import compatibility
t=json.loads((OUT/'shared/compatibility.json').read_text('utf8'));rows=[]
for name,lower,upper in [('공식 F22 계열 제외 조건 표시용 합성 입력','F22_RULE_FIXTURE','RD20ENER'),('공식 근거 없는 교차 조합','FX25GAR','RD20KNT'),('공식 가이드 블루투스 미지원 예시','FX25ESC','RD22ESE')]:
    result={'compatibility':compatibility(lower,upper,None,t),'site':{'label':'확인 필요','checks':[]},'motion':{'reason':'규칙 표시 검수용. 해당 조합 형상을 배치한 검수가 아닙니다.','sampled_angles':0,'hits':[],'simultaneous_swept_enclosures_overlap_preview':None},'statement':'규칙 표시 검수용 · 현장 설치 판정 아님'}
    rows.append({'name':name,'result':result})
dump(ROOT/'docs/laundry/rule-display-fixtures.json',rows)
