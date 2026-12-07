"""Evidence-linked conservative appearance review. Scores do not certify physical accuracy."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps,ImageChops
import json,hashlib,sys
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry';out=R/'docs/laundry/visual';out.mkdir(parents=True,exist_ok=True)
closed=[('silhouette_and_proportion',25,[1,1,1,1,.5]),('door_handle_and_parts',30,[1,.5,.5,1,1,.5]),('glass_controls_and_detail',20,[.5,.5,1,1]),('color_and_material',25,[.5,.5,1,.5,1])]
opened=[('interior_structure',40,[1,1,1,1,.5,1,.5,.5]),('inner_door_gasket',25,[1,1,.5,0,.5]),('open_pose_and_relationships',20,[1,.5,1,.5]),('interior_material',15,[.5,.5,1])]
reviews=[]
assessment_path=R/'docs/laundry/appearance-r2-assessments.json'
assessments=json.loads(assessment_path.read_text('utf8')) if assessment_path.exists() else None
sheets_only='--sheets-only' in sys.argv
if assessments:
    baseline=json.loads((R/'docs/laundry/history/r1/visual-review.json').read_text('utf8'))[0]
    for state,rows in [('closed',closed),('open',opened)]:
        assert [(i['domain'],i['weight'],len(i['criteria'])) for i in baseline[state]['items']]==[(n,w,len(g)) for n,w,g in rows]
    assert baseline['target']==90
def prepare_image(path,crop=None):
    im=Image.open(path).convert('RGBA')
    if crop:im=im.crop(crop)
    if im.getextrema()[3][0]<255:bound=im.getchannel('A').point(lambda v:255 if v>20 else 0).getbbox()
    else:bound=ImageChops.difference(im.convert('RGB'),Image.new('RGB',im.size,'white')).convert('L').point(lambda v:255 if v>18 else 0).getbbox()
    if bound:im=im.crop(bound)
    background=Image.new('RGBA',im.size,'white');background.alpha_composite(im);return background.convert('RGB')
labels={'silhouette_and_proportion':['명목 폭/높이 비율','명목 깊이 외곽','전면 문/조작부 배치','하부 패널/다리','측면/후면 프레스와 돌출'],'door_handle_and_parts':['본체/문 분리','외부 링 곡면','손잡이 홈','세제함 또는 물통','내측 유리 볼','힌지 세부'],'glass_controls_and_detail':['다이얼 내부 LCD','터치 표시 범례','브랜드 위치','하부 해치 또는 필터 접점'],'color_and_material':['도장 색조','도장 거칠기','검정 링','유리 광학','검정 측판/상판'],'interior_structure':['원형 개구','패킹','드럼 외피','타공 표현','후면 프레스','리프터','필터/하부 접근','내부 깊이 곡면'],'inner_door_gasket':['내측 링','유리 볼','손잡이 안쪽','래치','패킹 접점'],'open_pose_and_relationships':['좌힌지 방향','공식 열린 사진 자세 대응','문 부속품 동반 이동','중간 각도 재현'],'interior_material':['스테인리스 반사','투명 내측 유리','기타 재질 구분']}
for sku in ['FX25GAR','FX25EAR','RD20ENER']:
    gallery=M/sku/'references'/('gallery-akor2' if sku.startswith('FX') else 'gallery');qa=M/sku/'qa';views=[('front','01.jpg','closed-front.png'),('threequarter','02.jpg','closed-threequarter.png'),('side','06.jpg' if sku.startswith('FX') else '07.jpg','closed-side.png'),('open','04.jpg','open-front.png')]
    sheet=Image.new('RGB',(1000,1800),'white');draw=ImageDraw.Draw(sheet);images=[]
    for i,(label,official,actual) in enumerate(views):
        for col,p in enumerate([gallery/official,qa/actual]):
            im=prepare_image(p);im.thumbnail((490,405));sheet.paste(im,(col*500+(500-im.width)//2,i*450+35+(405-im.height)//2));draw.text((col*500+12,i*450+10),sku+' '+label+(' OFFICIAL' if col==0 else ' GLB REIMPORT'),fill='black');images.append({'path':p.relative_to(R).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    sheet.save(out/(sku+'-comparison.jpg'),quality=94)
    detail=Image.new('RGB',(1400,1600),'white');dd=ImageDraw.Draw(detail);control_ref=gallery/('10.jpg' if sku.startswith('FX') else '11.jpg');ref_crop=(88,336,916,510) if sku.startswith('FX') else (82,336,916,510)
    for col,p in enumerate([control_ref,qa/'control-panel.png']):
        if not p.exists():continue
        im=prepare_image(p,ref_crop if col==0 else None);im.thumbnail((680,240));detail.paste(im,(col*700+(700-im.width)//2,40));dd.text((col*700+15,10),sku+(' OFFICIAL control crop' if col==0 else ' GLB full control panel'),fill='black');images.append({'path':p.relative_to(R).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'crop':ref_crop if col==0 else None})
    for i,name in enumerate(['drum-detail','door-inner-detail','latch-detail']):
        p=qa/(name+'.png')
        if not p.exists():continue
        im=prepare_image(p);im.thumbnail((440,1190));x=i*460+(460-im.width)//2;detail.paste(im,(x,330));dd.text((i*460+12,295),sku+' GLB '+name,fill='black');images.append({'path':p.relative_to(R).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    detail.save(out/(sku+'-details.jpg'),quality=95)
    if sheets_only:continue
    def score(rows):return {'total':sum(weight*sum(grades)/len(grades) for _,weight,grades in rows),'items':[{'domain':name,'weight':weight,'criteria':[{'name':label,'grade':grade,'evidence':'이 SKU의 비교 시트 및 해시 연결 이미지','scale':'1 충족 / 0.5 부분 / 0 미충족·미검토'} for label,grade in zip(labels[name],grades)],'grades':grades,'points':weight*sum(grades)/len(grades)} for name,weight,grades in rows]}
    sku_closed=[(n,w,list(v)) for n,w,v in closed];sku_open=[(n,w,list(v)) for n,w,v in opened]
    if sku!='FX25GAR':sku_closed[3][2][0]=1
    if sku=='RD20ENER':sku_open[0][2][4]=1
    if assessments:
        a=assessments['skus'][sku]
        def assigned(rows,state):
            result=[]
            for domain,weight,grades in rows:
                entries=a[state][domain];assert len(entries)==len(grades);assert all(e['grade'] in [0,.5,1] and e['reason'] and e['evidence'] for e in entries);result.append((domain,weight,[e['grade'] for e in entries]))
            return result
        sku_closed=assigned(sku_closed,'closed');sku_open=assigned(sku_open,'open')
    review={'sku':sku,'review_scope':'공식 사진과 실제 GLB 재가져오기 렌더의 보수적 정성 검수. 실물 동일성 비율/제조사 승인이 아님','closed':score(sku_closed),'open':score(sku_open),'target':90,'approved':False,'specific_observation':'그린 코팅이 공식 사진보다 밝고 드럼 후면 프레스가 단순화됨' if sku=='FX25GAR' else '베이지 색조는 그린보다 가깝지만 다이얼 범례·래치·유리 광학이 단순화됨' if sku=='FX25EAR' else '건조 드럼 동심원·리프터는 추가되었으나 필터와 내부 유리/래치의 세부가 부족함','remaining_differences':['스튜디오 조명/카메라 정합 부족, 코팅색·상판 반사 차이','다이얼 내부 표시·전체 터치 범례와 손잡이 홈 단순화','드럼 프레스 형상·래치·필터 형상 일부는 사진 추정','실제 힌지·최대각·장착 기준점 미공개'],'evidence_images':images,'comparison':str((out/(sku+'-comparison.jpg')).relative_to(R))}
    if assessments:
        review.update(appearance_revision='r2',approved=review['closed']['total']>=90 and review['open']['total']>=90,approval_scope='공식 사진 기반 외관 정성 검수만. 제조사 승인/실제 설치 승인 아님',assessment_file=str(assessment_path.relative_to(R)),assessment_sha256=hashlib.sha256(assessment_path.read_bytes()).hexdigest(),specific_observation=a['observation'],remaining_differences=a['remaining'],details_comparison=str((out/(sku+'-details.jpg')).relative_to(R)))
        for state in ['closed','open']:
            for item in review[state]['items']:
                for criterion,assigned_item in zip(item['criteria'],a[state][item['domain']]):criterion.update(reason=assigned_item['reason'],evidence=assigned_item['evidence'])
        review['asset_sha256']={k:hashlib.sha256((M/sku/'web'/f'{sku}-{k}.glb').read_bytes()).hexdigest() for k in ['closed','interactive','open']}
    reviews.append(review);p=M/sku/'metadata/contract.json';m=json.loads(p.read_text('utf8'));m['qa'].update(appearance_closed_score=review['closed']['total'],appearance_open_score=review['open']['total'],release_gate='appearance_pass_installation_pending' if review['approved'] else 'appearance_target_not_met',appearance_revision='r2' if assessments else 'r1');p.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n','utf8')
if not sheets_only:(R/'docs/laundry/visual-review.json').write_text(json.dumps(reviews,ensure_ascii=False,indent=2)+'\n','utf8');print([(r['sku'],r['closed']['total'],r['open']['total']) for r in reviews])
