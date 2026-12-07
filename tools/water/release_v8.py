"""Versioned partial-validation delivery. Does not rewrite prior archives or claim completion."""
import json,zipfile,hashlib,struct,shutil
from pathlib import Path
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers';D=R/'docs/water';I=R/'integration/water'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2),'utf8')
changed={'WS511SH':'Fusion 형상·Blender 재질 수정','WD522MC':'Fusion 이동 하우징·Blender 재질 수정','WU523ACB':'Blender 재질만 수정'}
rows=[];delta=json.loads((I/'index-delta.json').read_text('utf8'));contracts=[]
for p in sorted(M.glob('*/metadata/contract.json')):
    sku=p.parent.parent.name;m=json.loads(p.read_text('utf8'));gfile=M/sku/'web'/(sku+'.glb');data=gfile.read_bytes();g=json.loads(data[20:20+struct.unpack_from('<I',data,12)[0]])
    if sku in changed:
        qa=json.loads((M/sku/'qa/roundtrip-v8.json').read_text('utf8'));assert qa['reimported_final_glb'] and qa['glb_sha256']==sha(gfile)
        m['appearance']['status']='partially_reviewed';m['appearance']['score']=None;m['appearance']['reason']='공식 사진 기반 실제 수정. 전체 방향 및 하부/후면 미검수; >90 미확정.'
        m['appearance']['revision_v8']=changed[sku];dump(p,m)
        if sku in ['WS511SH','WD522MC']:
            m['asset']['source_pipeline']='Existing Fusion amendment -> STEP verification -> Blender -> GLB; OBJ mm transfer bridge'
            native=json.loads((M/sku/'qa/native-reopen-v8.json').read_text('utf8'))
            record=M/sku/'source/fusion-build-result.json'
            if record.exists():
                value=json.loads(record.read_text('utf8'));value.update(components=native[0]['bodies'],bounds_xyz_mm=native[0]['bounds_xyz_mm'],revision='v8');dump(record,value)
            dump(p,m)
        if sku in ['WU523ACB','WD522MC']:
            m['finish']['hex_approx']='#e6e3df' if sku=='WU523ACB' else '#e8e1d7'
            m['finish']['colorimetry_verified']=False;dump(p,m)
    contracts.append(m);dump(I/'catalog/water-purifiers'/(sku+'.json'),m)
    delta['models'][sku]['parts']=[n.get('name') for n in g['nodes']]
    delta['models'][sku]['source']=m['asset']['source_pipeline']
    delta['models'][sku]['finish']=m['finish']
    delta['models'][sku]['appearance_verified']=False
    for target in [I/'overlay/dist/models/products/water-purifiers'/(sku+'.glb'),R/'tmp/water-editor-v8/dist/models/products/water-purifiers'/(sku+'.glb')]:
        if target.parent.exists():shutil.copy2(gfile,target)
    rows.append(dict(sku=sku,action=changed.get(sku,'기존 원본 유지 / v8 외관 검수 대기'),geometry_modified=sku in ['WS511SH','WD522MC'],material_modified=sku in changed,appearance_score=None,appearance_over_90=False,official_installation_complete=False,editor_passed=False,next_action='최종 공식 방향별 비교와 미공개 설치 치수 확인'))
dump(I/'index-delta.json',delta);dump(I/'catalog-delta.json',dict(products=contracts,merge_policy='only listed purifier keys; preserve other products'))
for target in [I/'overlay/dist/models/products/index.json',R/'tmp/water-editor-v8/dist/models/products/index.json']:
    if target.exists():
        index=json.loads(target.read_text('utf8'));index['models'].update(delta['models']);dump(target,index)
dump(D/'inventory-v8.json',dict(skus=30,geometry_modified=2,materials_modified=3,appearance_passed=0,installation_evidence_complete=0,editor_passed=0,rows=rows))
progress=['# 정수기 v8 진행표','','v7 및 bbbbab66 · 01065a95에서 이어서 수정. 전체 완료본 아님.','', '| SKU | 이번 변경 | 외관 >90 | 실제 편집기 |','|---|---|---|---|']
progress += [f"| {r['sku']} | {r['action']} | 미확정 | 미검수 |" for r in rows]
progress += ['','형상 수정 2/30, 재질 수정 포함 3/30. 외관 >90 0/30, 설치 근거 전체 검증 0/30, 실제 편집기 통과 0/30.','다음 시작 SKU: WU923ACB. WD325AS 기존 형상 보존, AHB 높이 미통일.','WS511SH: 정면 패널/레버 수정. 측면·후면·정확한 세부 치수 대기.','WU523ACB: 공식 상부 조작부 매핑. 하부 본체·연결점·회전축 실측 근거 대기.','WD522MC: 이동 하우징 추가. 깊이 추정, 사선 사진 접속 실패. 공식 60mm 이동 범위와 추정 하우징 형상을 구분.','HTTP 접속: 현재 실행 환경의 loopback 요청이 WinError 10013으로 차단. UI 등록·제어 단계에 도달하지 못함. 우회하지 않음.','자동 서비스 검사 및 합성 데이터는 실물 설치 승인이나 브라우저 통과가 아님.','로컬 커밋은 progress-commits-v8.json 참조.']
(D/'PROGRESS-v8.md').write_text('\n'.join(progress),'utf8')
readme='''# HouseTwin water v8 — 검수 진행본

기존 30종을 재사용했으며, 전체 완료 또는 외관 >90을 주장하지 않습니다.
WS511SH와 WD522MC는 기존 Fusion 원본을 실제 수정하고 STEP을 다시 열어 OBJ mm로 전달한 뒤 기존 Blender와 GLB에 반영했습니다.
WU523ACB는 CAD를 유지하고 Blender 재질만 수정했습니다. 조작부 사진 텍스처는 GLB에 내장됩니다. 사진 기반 치수·재질은 설치 규칙의 공식값이 아닙니다.

## 적용

현재 개발 파일의 해시를 integration/water/base-files.json과 비교하세요. 정수기 patches 및 index-delta/catalog-delta 키만 병합합니다. 전체 viewer.js/remodel.js/인덱스를 덮지 않습니다.
tools/water/prepare_editor_v8.py는 기존 편집기를 tmp/water-editor-v8로 복사하고 문맥·해시를 확인해 패치합니다. 변경된 원본이면 중단합니다. start_editor_v8.ps1로 격리 사본을 실행합니다.
첫 HTTP 실패를 해결한 뒤 카탈로그 → 배치면 → 인스턴스별 동작 → 설치 결과 → 저장·새로고침을 검사해야 합니다. 합성 공간을 실물 설치 승인으로 보고하지 않습니다.
빌드 식별자와 원본 해시는 editor-build-v8.json, 접속 실패는 editor-diagnostics-v8.json을 확인하세요.

## 원본과 재내보내기

원본 ZIP의 각 source 폴더에 F3D/STEP/BLEND가 있습니다. before-v8 로컬 백업과 v7 ZIP은 보존됩니다. 스크립트는 기존 파일에 적용한 수정 이력을 보존하므로 일괄 재실행하지 마세요.
CAD 변경은 fusion_refine_ws511_v8.py, fusion_refine_desktop_v8.py; Blender 변경은 blender_*_v8.py; 최종 재개방/GLB 검사는 verify_finish_v8.py를 참고합니다.
GLB는 m, +Y up, +Z front이며 기존 노드와 제어 계약을 보존합니다. 움직임과 하부 위치는 preview_only입니다.

## 되돌리기

정수기 로컬 커밋만 되돌리거나 보존한 v7 정수기 파일로 복원합니다. 다른 가전 변경을 되돌리지 마세요. 원격 푸시·병합·운영 배포는 하지 않았습니다.
'''
(D/'README-v8.md').write_text(readme,'utf8')
dump(D/'appearance-review-v8.json',dict(score=None,threshold='strictly greater than 90 with all required views reviewed',reviews=[dict(sku='WS511SH',source='references-v8/WS511SH-front-official.jpg',resolved=['silver vertical fluting','wider levers','control printing','removed invented raised markers'],unreviewed=['official side/rear comparison','precise lever depth','calibrated color']),dict(sku='WU523ACB',source='references-v8/WU523ACB-top-official.jpg',resolved=['missing upper control print','dark nozzle finish'],unreviewed=['lower enclosure details','rotation pivot','rear connections','color calibration']),dict(sku='WD522MC',source='references-v8/WD522MC-lowered-official.jpg',resolved=['missing moving outlet housing','missing front control print'],unreviewed=['housing depth','rear vents','side comparison'])]))
html=['<!doctype html><meta charset="utf-8"><title>Water v8 comparison</title><style>body{font:16px sans-serif;background:#eee}img{height:380px;max-width:45%;object-fit:contain;background:white}section{padding:24px;margin:20px;background:white}</style><h1>정수기 v8 공식 사진 / 최종 GLB 비교</h1><p>방향 일치 여부를 확인하며 검수. 점수 미확정, 설치 승인 아님.</p>']
for sku,ref,view in [('WS511SH','front','front'),('WU523ACB','top','top'),('WD522MC','front','front'),('WD522MC','lowered','outlet-lowered-60mm')]:
    html.append(f'<section><h2>{sku} — {view}</h2><img src="references-v8/{sku}-{ref}-official.jpg"><img src="../../models/lg/water-purifiers/{sku}/qa/v8-final-glb/{view}.png"></section>')
(D/'comparison-v8.html').write_text(''.join(html),'utf8')
def pack(kind):
    files={}
    for p in (R/'tools/water').iterdir():
        if p.suffix in ['.py','.js','.mjs','.ps1'] and (kind=='source' or not any(t in p.name for t in ['fusion','blender','release','checkpoint','verify_finish','qa_final','prepare_expansion','finalize_native'])):files['tools/water/'+p.name]=p
    for p in D.rglob('*'):
        if p.is_file() and p.suffix in ['.md','.json','.html','.jpg','.png'] and p.name!='delivery-v8.json':files[p.relative_to(R).as_posix()]=p
    files['README.md']=D/'README-v8.md'
    for row in rows:
        sku=row['sku'];folder=M/sku
        if kind=='source':
            files[f'models/lg/water-purifiers/{sku}/metadata/contract.json']=folder/'metadata/contract.json'
            for ext in ['f3d','step','blend']:files[f'models/lg/water-purifiers/{sku}/source/{sku}.{ext}']=folder/'source'/(sku+'.'+ext)
            for p in (folder/'source').glob('*.json'):files[p.relative_to(R).as_posix()]=p
        else:files[f'web/models/products/water-purifiers/{sku}.glb']=folder/'web'/(sku+'.glb')
        files[f'catalog/water-purifiers/{sku}.json']=folder/'metadata/contract.json'
        for p in (folder/'qa').rglob('*'):
            if p.is_file() and p.suffix in ['.png','.json']:files[p.relative_to(R).as_posix()]=p
    if kind=='web':
        for p in (R/'tools/water').glob('water-*.js'):files['web/js/'+p.name]=p
        for p in [I/'index-delta.json',I/'catalog-delta.json',I/'base-files.json',*(I/'patches').glob('*.patch')]:files[p.relative_to(R).as_posix()]=p
    out=R.parent/f'HouseTwin-water-{kind}-v8-20261207.zip';manifest=[]
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for rel,p in sorted(files.items()):z.write(p,rel);manifest.append(dict(path=rel,bytes=p.stat().st_size,sha256=sha(p)))
        z.writestr('MANIFEST-SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        for row in manifest:assert hashlib.sha256(z.read(row['path'])).hexdigest()==row['sha256']
    return dict(path=str(out),bytes=out.stat().st_size,sha256=sha(out),files=len(manifest))
result=dict(web=pack('web'),source=pack('source'),geometry_modified=2,material_or_geometry_modified=3,appearance_over_90=0,installation_evidence_complete=0,actual_editor_passed=0,denominator=30)
dump(D/'delivery-v8.json',result);print(json.dumps(result))
