"""Exact Type2 developer contract; leave unavailable UI gate explicitly pending."""
from pathlib import Path
import json
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/B103S14.AKOR'
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
q=json.loads((m/'metadata/parts-motion.json').read_text('utf8'));n=len(q['retained_original_parts'])+len(q['parts']);texts=len(q['editable_graphics'])
(m/'README-KO.md').write_text(f'''# B103S14.AKOR — 90L 일반 냉장고

공식 제품/자체 갤러리와 MFL69140220 설명서 유형2를 대조했습니다.
463×820×482mm, 퓨어 은색, 오른쪽 힌지 1문, 스틸 와이어 선반 2단입니다.
상단 냉각/얼음 구역과 아이스 트레이, 오른쪽 온도 다이얼, 물받이,
하부 야채 수납부/전면 가드, 문 상부 에그 포켓·중간 소형 랙·하단 병 랙을 구분했습니다.
독립 인출 서랍이나 별도 냉동칸 문 동작은 확인되지 않아 추가하지 않았습니다.

자체 color-batch13 원본 12부품/53 CAD 이력을 보존·수정했습니다.
source/baseline은 입력 보존, source/v2는 F3D/STEP/BLEND 개정 원본입니다.
대응 솔리드 {n}개, BLEND 편집 텍스트 {texts}개, GLB 메시 {n+texts}개,
문 동작 클립 1개입니다. web에는 closed/open/interactive GLB가 있습니다.

160도 소프트웨어 제한, 150도 사진 자세, 고정축은 임시 재현값입니다.
공식 최대각/복합 경첩을 확인했다는 뜻이 아닙니다. 일반 독립형 냉장고입니다.
최신 Rev06의 D420/E432를 본체/후면 포함 깊이로 사용했고, 구판·온라인 E482와의
차이를 기록했습니다. 전체 482mm는 정확 모델 규격과 별도로 대조했습니다.
설명서 G/H900은 외곽 길이이며 최대 각도 수치가 아닙니다.

개발자 규약: integration/README-KO.md. 최종 상태: qa/delivery-audit.json.
검수 점수는 공식 자료 재현 평가이며 실물 정확도 백분율이 아닙니다.
실제 브라우저 UI 검수는 연결 실패로 미완료입니다. 파일·HTTP 검사를 실제 화면
조작으로 보고하지 않습니다. 웹 배포나 개발자에게 메시지 발송은 수행하지 않았습니다.
''','utf8')
old=r/'models/lg/refrigerators/B053S14.AKOR/integration/README-KO.md'
s=old.read_text('utf8').replace('B053S14','B103S14').replace('createB053Controller','createB103Controller').replace('b053','b103')
s=s.replace('중앙 선반/물받이/냉각부/온도조절부는 고정됩니다. 별도 하부 서랍은 없습니다.','두 와이어 선반/물받이/냉각부/온도조절부/하부 가드는 고정됩니다. 문 중간 소형 랙도 door_main을 따릅니다. 별도 하부 서랍은 없습니다.')
s=s.replace('Door0/65','Door0/80')
(m/'integration/README-KO.md').write_text(s,'utf8')
(m/'references/REVIEW-KO.md').write_text('''# B103S14 공식 자료 적용 근거

정확 모델 제품/고객지원 페이지, 자체 갤러리 8장과 B103S14 규격도 1장을 대조했다.
00/01은 생활 연출, 02~05는 닫힘/측면, 06은 빈 내부, 07은 식품 수납 사진이다.
정확 제품 스펙 90L, 463×820×482mm, Steel wire를 적용했다.
유형1 B053의 작은 플라스틱 선반/두 문 포켓 구조를 그대로 확대하지 않았다.

고객지원 MFL69140220 PDF2종(Rev04_080422/Rev06_240623)과 온라인 설명서의
내부·구성품·온도·성에·아이스·치수·설치·수평 항목을 대조했다. 유형2는 두 와이어 선반,
상단 냉각/아이스·물받이·우측 온도조절부, 하부 야채 수납부/전면 가드가 보인다.
문에는 상부 에그/다용도 포켓, 중간 소형 랙, 하단 병 랙과 뒤쪽 세 아치형 돌출부가 있다.
야채실의 별도 인출/분리 기구와 상단 냉각 구역의 독립 힌지식 문은 확인하지 못했다.
보이는 형상을 재현하되 추측한 서랍/내부 문 애니메이션을 추가하지 않았다.

최신15쪽 유형2 D420/E432, 구판·온라인 E482 차이를 보존했다. 본체 깊이420mm와
후면 덮개12mm는 최신 도해 범위를 적용한 재현이고 숨은 후면 형상은 단순 추정이다.
전체463/820/482는 제품정보·정확 규격도와 일치한다. G/H900은 외곽 길이다.
제조사 최대 개방각/숨은 경첩 궤적은 미확인이다. 160도 제한/150도 사진 자세/고정축은
임시 재현값이고 빌트인/Fit&Max 복합 경첩 이동 법칙을 복사하지 않았다.
일반 설치 여유10cm 지침은 별도로 확인해야 하며 현장 설치 승인을 뜻하지 않는다.
세부 곡률/격자/리브/재질은 사진 추정이고 제조사 실측 도면이 아니다.

https://www.lge.co.kr/product/refrigerators/b103s14
https://www.lge.co.kr/support/product-B103S14
https://gscs-manual.lge.com/CNZ/MFL69140220/ko-kr/main.html
''','utf8')
dump(m/'qa/browser-blocker.json',dict(actual_full_browser_gate_passed=False,attempted='2026-12-01',viewer_url='http://127.0.0.1:8767/tools/modeling/viewer/b103.html',error='computer-use request timed out: service_info',actual_model_load_observed=False,actual_UI_controls_verified=False,pending=['Observe current GLB SHA in actual r160 canvas','Door0/80/150/160, repeated closing/reset','Product yaw0/90/180/270/360 and canvas orbit','Switch3 actual files and inspect console'],not_substituted_by_HTTP_or_Node=True))
p=r/'docs/modeling/progress.json';progress=json.loads(p.read_text('utf8'));progress['models']['B103S14.AKOR'].update(status='interior_motion_materials_saved_final_review_WIP',last_completed_stage=f'{n} source solids/{texts} texts/{n+texts} GLB meshes; Type2 wire shelves and3 door storage zones; bounded right door',remaining=['Final own frozen32 review and source/current GLB checks','Actual browser bridge unavailable','Individual and8-model ZIP'],next_resume='Finish all visible WIP and both ZIPs during current request');dump(p,progress)
(r/'docs/modeling/NEXT.md').write_text(f'# B103S14.AKOR — interior/motion saved; final review WIP\n\n{n} CAD/BLEND solids+{texts} texts,1 door clip. Own batch13 baseline12/53 retained.\n160 cap/150 photo pose provisional. Finish own current-file source/r160 checks,\n7 actual GLB views/frozen32 criteria and individual+aggregate8-model ZIP now.\nActual r160 UI connection unavailable; no full browser approval claimed.\n','utf8')
print('B103 exact developer contract and pending gates saved')
