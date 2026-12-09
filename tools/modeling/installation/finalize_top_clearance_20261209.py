"""Publish audit scope and browser block without turning numerical tests into UI approval."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/top-clearance-20261209';C=R/'docs/modeling/clearance-audit-20261208';OLD=R/'docs/modeling/installation-20261204';J=R/'docs/modeling/motion-self-collision-20261208/junction-v5-20261209'
read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):
 if p.exists()and read(p)==v:return
 p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
def prefix(p,note):
 start='<!-- top-clearance-followup-20261209 -->';end='<!-- earlier-top-clearance-record -->';s=p.read_text('utf-8-sig')if p.exists()else''
 if start in s:s=s.split(end,1)[-1].lstrip()
 p.write_text(start+'\n'+note+'\n'+end+'\n'+s,encoding='utf8',newline='\n')
def main():
 review=read(D/'review.json');audit=read(C/'audit.json');focused=read(D/'regressions.json');boundary=read(C/'regressions.json');layout=read(OLD/'regressions.json');reg=read(OLD/'registry.json');blocked=read(D/'r160-retry.json');assert focused['passed']and boundary['passed']and audit['registered_default_gap_counts']['top']==40 and len(audit['remaining_default_top_unknown_skus'])==7 and layout['model_count']==47 and not blocked['actual_r160_browser_review_complete']
 found=[m['sku']for m in review['models']if m['top_mm']is not None];pending=blocked['pending_skus'];status=dict(date='2026-12-09',status='official_top_supplements_saved_r160_browser_QA_blocked',reviewed_models=10,top_newly_registered_models=found,top_known_models=40,top_unknown_models=7,top_unknown_skus=audit['remaining_default_top_unknown_skus'],boundary_unknown_checks=boundary['checks'],focused_checks=focused['checks'],all_47_active_GLBs_unchanged=True,actual_r160_current_three_asset_review_complete=False,r160_geometry_pending_skus=pending,r160_new_layout_UI_pending_skus=found,physical_installation_verified_models=0,physical_installation='needs_verification',production_deployed=False,zip_manifest='docs/modeling/top-clearance-20261209/aggregate-package.json',next='WebGL-capable permitted browser: verify current three v5 assets opening/closing/individual controls/rotation and three new100mm layout labels; obtain exact-SKU top heat clearance for remaining seven')
 write(D/'handoff.json',status)
 for c in reg['models']:
  if c['sku']not in found:continue
  p=R/c['model_path']/'metadata/delivery-manifest.json';mf=read(p);mf['installation_layout']['current_UI_QA']=dict(status='pending_WebGL_unavailable',contract_sha256=c['contract_sha256'],scope='New100mm top recommendation label and cabinet-height UI; historical model appearance review preserved');write(p,mf)
 h=read(OLD/'handoff.json');h['registry_sha256']=sha(OLD/'registry.json');h['actual_browser'].update(passed_models=None,status='historical_record_stale_for_three_v5_assets_and_three_layout_updates',pending_skus=pending+found);h['top_clearance_followup']='docs/modeling/top-clearance-20261209/handoff.json';h['remaining_implementation_WIP']=['Actual r160 browser QA of three current v5 assets','Actual browser label review of three new100mm top recommendations'];write(OLD/'handoff.json',h)
 prior=read(C/'supplement-review.json');general_models=set(prior['applied_models'])|set(found);source_pages={(x['source']['sha256'],x['source']['page'])for x in prior['models']}|{(m['source']['sha256'],m['source']['page'])for m in review['models']if m.get('source')}
 h=read(C/'handoff.json');h.update(revision='top-clearance-followup-20261209',registered_default_gap_counts=audit['registered_default_gap_counts'],default_all_four_numeric_models=40,remaining_top_unknown_skus=audit['remaining_default_top_unknown_skus'],general_manual_supplement_models=len(general_models),general_manual_supplement_source_pages=len(source_pages),actual_r160_runtime_checked_models=None,node_boundary_and_unknown_checks=boundary['checks'],latest_followup='docs/modeling/top-clearance-20261209/handoff.json');write(C/'handoff.json',h)
 h=read(J/'handoff.json');h['latest_browser_retry']='docs/modeling/top-clearance-20261209/r160-retry.json';assert not h['actual_r160_current_asset_review_complete'];write(J/'handoff.json',h)
 p=R/'docs/modeling/progress.json';h=read(p);h['updated']='2026-12-09';h['top_clearance_followup']=status;h['installation_clearance_audit']=read(C/'handoff.json');h['installation_layout']['remaining_implementation_WIP']=read(OLD/'handoff.json')['remaining_implementation_WIP'];write(p,h)
 note='# 상단 이격 추가 확인 — 2026-12-09\n\nB053S14/B053W14/B103S14는 정확 지원 연결 MFL69140220 설명서17쪽의 천장100mm 일반 냉각 권고를 반영했다. 상단 등록40종, 미확인7종이다. 미확인은0이나 공용값으로 채우지 않는다. 세 v5 GLB와 원본은 변경하지 않았다. 실제 r160은 로컬·공유 링크 모두 WebGL 초기화 단계에서 실패해 개폐·회전 화면 검수3종 및 새 규칙의 화면 확인은 미완료다. 수치 코드 검사 통과와 UI/현장 승인을 구분한다. 상세/재개: docs/modeling/top-clearance-20261209.\n'
 prefix(R/'docs/modeling/NEXT.md',note);prefix(C/'README-KO.md',note);prefix(C/'NEXT.md',note);prefix(OLD/'DEVELOPER-HANDOFF.md',note);(D/'NEXT.md').write_text(note,encoding='utf8',newline='\n')
 rows='\n'.join('| '+m['sku']+' | '+('100mm 일반 권고 · 등록'if m['top_mm']else'확인 필요 · 검토 자료에서 수치 미발견')+' |'for m in review['models'])
 text='''# 상단 이격10종 추가 조사 및 r160 재시도

정확 모델 고객지원10개와 LG 설치가이드를 새로 조회했고, 노출된 PDF5개 및 온라인 설명서ZIP4개를 실제 내려받았다. PDF5개는 기존 사본과 SHA가 같았다. ZIP은 임시 다운로드에만 두고 온라인 HTML을 추출했다. 지원 링크 증거와 원문/해시는 official-page-retrieval.json, linked-source-retrieval.json에 있다. 공개 지원 페이지의 불필요한 스크립트/세션 정보는 전달본에 넣지 않았다.

| 모델 | 상단 방열 간격 결과 |
|---|---|
'''+rows+'''

B053S14/B053W14/B103S14의 MFL69140220 두 PDF 판본17쪽에 천장과 좌우 벽면에서 최소10cm를 유지하라는 일반 냉각 문제 해결 지침이 있다. Rev.06_240623 PDF17쪽을 직접 렌더해 읽었고, 지원 연결 최신 온라인 Rev.07의 topic_25와 topic_28에서도 대조했다. 기존 설치 항목만 읽으면 놓칠 수 있는 지침이다. p17 렌더와 모델별 metadata/top-clearance-review.json이 근거다. manual_general에만100mm를 추가했다. 제조 도면의 전용 장 치수나 모든 환기 경로의 검증으로 승격하지 않는다.

나머지7종은 A202S/A202W, K135LW123/K220S111/K225MB131/Z135MEE123/Z225MEE151이다. 정확 지원 연결 PDF 설치 페이지(A20215쪽, 소형 뚜껑형17쪽, 대형 뚜껑형19쪽)를 렌더해 읽고, 전체 추출 텍스트와 새 온라인 설명서의 설치/문제 해결 토픽을 검색했다. 검토한 자료에서는 상단 방열 간격의 명시적 숫자를 찾지 못했다. 해당 모델의 PDF/온라인 설명서와 검토 범위를 review.json에 남겼다. PDF 중 소형 냉장고 두 판본은 본문 텍스트 추출이 제한돼 페이지15/17/19의 렌더를 사용했다. 전체 페이지를 시각 검토했다고 주장하지 않는다.

제품과 벽면의10cm를 천장으로 바꾸지 않았다. 뚜껑 도해 E1448/E1570mm는 열린 총높이이며 상단 방열 간격이 아니다. 이를 상단 간격에 넣거나 경첩 경로를 역산하지 않았다. 일반 FAQ의 장 위20mm와 타 모델 전용 가이드도 정확 적용 근거 없이 복사하지 않았다. 공식 자료 미발견은 제조사 내부 규격이 존재하지 않는다는 뜻이 아니다.

현재 기본 프로필은 후면/좌/우47종, 상단40종이며 상단7종은 null/확인 필요다. GLB 여백을 늘려 제품 자체 치수를 바꾸는 방식이 아니라 기존 배치 엔진이 별도 가구장 설계 높이에 반영한다. 예: B053의501mm 높이에100mm를 더한601mm, B103의820mm 높이에100mm를 더한920mm는 해당 권고로 계산한 내측 설계 높이다. 전체 현장 설치 승인 치수로 취급하지 않는다.

실제 r160 UI는 재검수에 성공하지 못했다. 공유 HouseTwin 링크와 로컬 현재 G646 v5 페이지 모두 WebGLRenderer 생성에서 GL_VENDOR/GL_RENDERER Disabled 및 BindToCurrentSequence failed 오류가 발생했다. 모델 로딩 전에 막혔으므로3종의 문 열기/닫기/회전/임시 라벨 통과를 기록하지 않았다. 이전 Windows 브라우저 제어도 URL 확인 불가로 중단된 이력이 있으며 제어 제한을 우회하지 않았다. r160-retry.json은 실패 범위다. 과거47종 화면 기록은 새3종 자산 및 이번3개 규칙의 현재 검수로 재사용하지 않는다.

regressions.json은10종 집중 검사(경계100mm±0.01, 미확인 유지, 전체47 GLB 불변), clearance-audit의 regressions는 전체 프로필 경계/미확인 검사다. 코드·파일 검사와 실제 화면·실물 검증은 별도다. 실제 설치·통풍·전 개폐 경로는 계속 확인 필요며 운영 배포하지 않았다. 다음은 WebGL이 작동하는 허용된 브라우저에서 현재3종 v5와 새 상단100mm 화면을 확인하는 것이다.
'''
 (D/'DEVELOPER-HANDOFF.md').write_text(text,encoding='utf8',newline='\n');print('TOP_FOLLOWUP_HANDOFF',40,7,'BROWSER_PENDING')
if __name__=='__main__':main()
