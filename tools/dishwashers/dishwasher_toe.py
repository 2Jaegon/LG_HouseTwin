"""LG family cutting-chart checks, separate from unverified hinge kinematics.

Only the explicitly shaded chart cells are used. No fitted hinge, interpolated
cut line, extrapolation or default measurement error is manufactured here.
"""
import math

GUIDE={'url':'https://www.lge.co.kr/story/user-guide/dishwashers-install-guide','section':'DU/DE 걸레받이 높이/깊이별 설치 도표','checked_at':'2026-12-04','document_sha256':'5a059307ac8b0387d4e3d6b2d7c57e944af96b92febf448122b96f5bede97e01'}
TROUBLE={'url':'https://www.lge.co.kr/support/solutions-20150948936664','section':'하단 걸레받이 상단의 기울어짐·문 간섭','checked_at':'2026-12-04','scope':'공용 도움말; 개별 SKU 기구 치수 아님'}
IMAGE_BASE='https://static.lge.co.kr/kr/story/user-guide/images/dishwashers-install-guide/'
CHARTS={
 150:{'image':IMAGE_BASE+'recommend-list01-08.png','sha256':'3c9c549b944902fb0b708b36685a6e69902306fd9c009c1f18d2d8c2dd1e7a69','height':[90,150],
      'cells':[(60,70,90,130,'clear'),(60,70,130,150,'cut'),(70,80,90,140,'clear'),(70,80,140,150,'cut'),(80,90,90,150,'clear')]},
 100:{'image':IMAGE_BASE+'recommend-list04-08-01.png','sha256':'2ccf05164db5911584eb8e714c91c7a2eb999827d2aa3250f3a23a29765eeb21','height':[90,100],
      'cells':[(60,70,90,100,'cut'),(70,90,90,100,'clear')]},
}

def finite(v):return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
def nonnegative(v):return finite(v) and v>=0
def pose_matches(saved,current,sku):
    if not isinstance(saved,dict) or not isinstance(current,dict) or saved.get('sku')!=sku:return False
    a,b=saved.get('center_xz'),current.get('center_xz')
    if not isinstance(a,list) or not isinstance(b,list) or len(a)!=2 or len(b)!=2 or not all(finite(x) for x in [*a,*b]):return False
    if not finite(saved.get('yaw_rad')) or not finite(current.get('yaw_rad')):return False
    # Numeric identity tolerance in stored coordinates, not an installation margin.
    return max(abs(x-y) for x,y in zip(a,b))<1e-9 and abs(math.remainder(saved['yaw_rad']-current['yaw_rad'],math.tau))<1e-9

def chart_cell(kind,depth,height,error):
    chart=CHARTS[kind]
    if not all(finite(v) for v in [depth,height,error]) or error<0:return 'unknown','실측값 또는 비교 오차범위 누락'
    dl,dh,hl,hh=depth-error,depth+error,height-error,height+error
    if not (60<dl<=dh<90 and chart['height'][0]<hl<=hh<chart['height'][1]):return 'unknown','도표 바깥 또는 외곽 경계: 외삽하지 않음'
    labels={label for x0,x1,y0,y1,label in chart['cells'] if dl<=x1 and dh>=x0 and hl<=y1 and hh>=y0}
    if len(labels)!=1:return 'unknown','절단/무절단 경계에 걸치거나 입력 오차범위가 두 영역을 통과함'
    return labels.pop(),'LG 도표의 명시된 색상 영역 내부'

def toe_context(meta,toe,placement=None,opening=None):
    toe=toe if isinstance(toe,dict) else {};placement=placement or {};kind=meta['toe_kick']['value']
    family=meta.get('installation',{}).get('configuration')=='built_in_only' and meta['outer_dimensions_mm']['height']==815 and ((kind==150 and meta['sku'].startswith('DU')) or (kind==100 and meta['sku'].startswith('DE')))
    current=pose_matches(toe.get('measurement_pose'),placement,meta['sku'])
    frame=toe.get('cabinet_datum');obstacle=None;derived=None;parallel=False;frame_current=False
    required=['height_mm','recess_mm','thickness_mm','leg_raise_mm','product_front_setback_mm','comparison_uncertainty_mm']
    missing=[k for k in required if not nonnegative(toe.get(k))]
    if finite(toe.get('height_mm')) and toe['height_mm']<=0:missing.append('positive height')
    if finite(toe.get('thickness_mm')) and toe['thickness_mm']<=0:missing.append('positive thickness')
    if toe.get('measurements_confirmed') is not True:missing.append('measurements_confirmed')
    if toe.get('source')!='measured':missing.append('measured source')
    if toe.get('upright') is not True:missing.append('upright')
    if toe.get('spans_opening') is not True:missing.append('spans_opening')
    if not current:missing.append('current measurement pose')
    frame_ok=isinstance(frame,dict) and isinstance(frame.get('front_center_xz'),list) and len(frame['front_center_xz'])==2 and all(finite(v) for v in frame['front_center_xz']) and finite(frame.get('yaw_rad')) and finite(frame.get('width_mm')) and frame['width_mm']>0
    if frame_ok:
        frame_current=opening is None or all(opening.get(k)==frame.get(k) for k in ['front_center_xz','yaw_rad','width_mm','height_mm','depth_mm'])
    if not frame_ok or not frame_current:missing.append('confirmed current cabinet datum')
    geometric=frame_ok and toe.get('measurements_confirmed') is True and toe.get('source')=='measured' and toe.get('upright') is True and toe.get('spans_opening') is True and all(nonnegative(toe.get(k)) for k in ['height_mm','recess_mm','thickness_mm']) and toe['height_mm']>0 and toe['thickness_mm']>0
    if geometric and isinstance(placement.get('center_xz'),list) and len(placement['center_xz'])==2 and all(finite(v) for v in placement['center_xz']) and finite(placement.get('yaw_rad')):
        a=placement['yaw_rad'];right=(math.sin(a),-math.cos(a));front=(math.cos(a),math.sin(a));cx,cz=placement['center_xz'];oa=frame['yaw_rad'];of=(math.cos(oa),math.sin(oa));orr=(math.sin(oa),-math.cos(oa));points=[]
        for u in [-frame['width_mm']/2000,frame['width_mm']/2000]:
            for v in [-toe['recess_mm']/1000,-(toe['recess_mm']+toe['thickness_mm'])/1000]:
                xx=frame['front_center_xz'][0]+u*orr[0]+v*of[0]-cx;zz=frame['front_center_xz'][1]+u*orr[1]+v*of[1]-cz;points.append((xx*right[0]+zz*right[1],xx*front[0]+zz*front[1]))
        obstacle={'id':'cabinet-toe-preview','min_m':[min(q[0] for q in points),0,min(q[1] for q in points)],'max_m':[max(q[0] for q in points),toe['height_mm']/1000,max(q[1] for q in points)],'source':'measured dimensions / layout transform / conservative AABB','datum':'저장한 장 전면선 → 걸레받이 전면·후면; 현재 제품 좌표로 변환','material':toe.get('material')}
        parallel=abs(math.remainder(oa-a,math.tau))<1e-9
        if parallel:derived=(meta['closed_datum']['front_plane_m']-obstacle['max_m'][2])*1000
    if not parallel:missing.append('parallel product/cabinet fronts')
    depth=toe.get('product_front_setback_mm');error=toe.get('comparison_uncertainty_mm')
    consistent=finite(depth) and finite(error) and error>=0 and derived is not None and abs(depth-derived)<=error+1e-6
    if not consistent:missing.append('direct product-front measurement agrees with confirmed layout datum')
    lift=toe.get('leg_raise_mm');height=toe.get('height_mm');normalized=height-lift if finite(height) and finite(lift) else None
    return {'family_applies':family,'kind_mm':kind,'measurement_pose_matches':current,'cabinet_datum_matches':frame_current,'missing':missing,'ready':family and not missing,'obstacle':obstacle,'derived_product_setback_mm':derived,'direct_product_setback_mm':depth,'normalized_height_mm':normalized,'comparison_uncertainty_mm':error,'input_raise_mm':lift if nonnegative(lift) else None,'preview_raise_m':lift/1000 if nonnegative(lift) and lift<=60 else 0,'source':GUIDE}

def toe_checks(meta,site,placement,opening_height,cabinet_opening=None):
    toe=site.get('toe',{});toe=toe if isinstance(toe,dict) else {};ctx=toe_context(meta,toe,placement,cabinet_opening);rows=[]
    def add(id,label,status,reference,actual,action,source=GUIDE):rows.append(dict(id=id,label=label,status=status,reference=reference,actual=actual,unit='mm',datum='LG 도표의 제품 전면 수직선 → 걸레받이 전면 / 바닥 마감 → 걸레받이 상단',evidence={'source':toe.get('source'),'confirmed':toe.get('measurements_confirmed'),'pose_matches':ctx['measurement_pose_matches']},source=source,action=action))
    add('toe.measurements','걸레받이 실측·기준면·배치 일치','pass' if ctx['ready'] else 'unknown','높이·장 전면선 후퇴·두께·제품 전면선 실측·비교 오차·높임·수직/전폭 상태·저장 기준면 확인',{'미확인 항목':ctx['missing'],'제품 전면 기준 실측':ctx['direct_product_setback_mm'],'도면에서 대조한 후퇴':ctx['derived_product_setback_mm']},'장 전면선 후퇴와 제품 전면선 실측을 구분하세요. 배치나 장 기준면을 바꿨다면 다시 실측·확인하세요.')
    lift=ctx['input_raise_mm'];raised=meta['outer_dimensions_mm']['height']+lift if lift is not None else None
    trusted=toe.get('measurements_confirmed') is True and toe.get('source')=='measured' and ctx['measurement_pose_matches'] and ctx['family_applies']
    status='unknown'
    if trusted and lift is not None:
        if lift>60:status='no_fit'
        elif finite(opening_height):status='no_fit' if opening_height<raised else 'pass'
    add('toe.raise_clearance','제품 높임 후 상판 아래 여유',status,{'계열 가이드 높임 상한':60,'제품 기본 높이':meta['outer_dimensions_mm']['height']},{'입력 높임':lift,'높임 후 기준 높이':raised,'개구 높이':opening_height,'상판 아래 차이':opening_height-raised if finite(opening_height) and raised is not None else None},'높임은 815mm 기본 높이에서 증가한 제품 총높이입니다. 다리 나사 길이와 혼동하지 마세요. 개별 힌지 치수·실제 발 기구를 확인한 것은 아닙니다.')
    decision,reason=('unknown','실측·배치 기준 또는 도표 적용 범위 미확인')
    if ctx['ready'] and lift<=60:decision,reason=chart_cell(ctx['kind_mm'],ctx['direct_product_setback_mm'],ctx['normalized_height_mm'],ctx['comparison_uncertainty_mm'])
    ctx['guide_decision']=decision;ctx['guide_reason']=reason
    chart=CHARTS.get(ctx['kind_mm'],{});source={**GUIDE,'image_url':chart.get('image'),'image_sha256':chart.get('sha256'),'scope':'계열 도표의 절단 구간; 실제 힌지 궤적 아님'}
    add('toe.guide_clearance','LG 도표의 걸레받이 절단 구간',{'clear':'pass','cut':'conditional','unknown':'unknown'}[decision],{'도표':('일반형 150' if ctx['kind_mm']==150 else '낮은형 100'),'영역':'노랑: 도표상 절단 불필요 / 분홍: 절단 필요 / 경계·범위 밖: 확인 필요'}, {'도표 판독':{'clear':'도표상 절단 불필요 영역','cut':'절단 필요한 영역','unknown':reason}[decision],'제품 전면 기준 후퇴':ctx['direct_product_setback_mm'],'높임을 제외한 걸레받이 높이':ctx['normalized_height_mm'],'입력 비교 오차 ±':ctx['comparison_uncertainty_mm']},'분홍 영역은 가공·교체 후 재확인하세요. 도표 경계에 걸치거나 범위 밖이면 값을 보간·외삽해 통과시키지 않습니다. 노랑 영역도 실제 문 경로의 검증은 아닙니다.',source)
    material=toe.get('material');status='pass' if decision=='clear' else 'conditional' if decision=='cut' and material in ['wood','aluminium','steel','other'] else 'unknown'
    add('toe.fabrication','걸레받이 가공·선시공 확인',status,{'목재':'LG 설치 담당자와 절단 범위 확인','알루미늄/철판/기타 특수 소재':'가구 업체 선시공 확인'},{'재질':material,'절단 필요':True if decision=='cut' else False if decision=='clear' else None},'특수 소재를 목재와 같은 가공으로 승인하지 않습니다. 도표상 절단이 필요하면 사용자가 특수시공 없음으로 선택해도 조치 요구를 유지합니다.',{'url':'https://www.lge.co.kr/story/useful-tip/dishwashers-faq','section':'걸레받이 가공·외부 선시공','checked_at':'2026-12-04'})
    add('toe.upright','걸레받이 기울어짐·고정 상태','pass' if trusted and toe.get('upright') is True else 'conditional' if trusted and toe.get('upright') is False else 'unknown','도표는 수직·고정된 걸레받이 기준',{'수직·고정 확인':toe.get('upright')},'기울어진 걸레받이 상단이 문에 닿을 수 있습니다. 상태를 바로잡고 제품 전면 기준으로 다시 측정하세요.',TROUBLE)
    return rows,ctx
