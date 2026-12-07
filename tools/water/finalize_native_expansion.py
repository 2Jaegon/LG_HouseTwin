"""Update delivery claims from actual exports, never from desired completion."""
import json
from pathlib import Path
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers';records=[]
for path in sorted(M.glob('*/metadata/contract.json')):
 m=json.loads(path.read_text('utf8'));sku=m['sku'];folder=path.parent.parent
 assert all((folder/'source'/(sku+ext)).is_file() for ext in ['.blend','.f3d','.step'])
 build=json.loads((folder/'qa/build.json').read_text('utf8'))
 if sku not in ['WD522MC','WU523ACB','WU923ACB']:assert build.get('source_pipeline','').startswith('Fusion native')
 measured=build.get('bounds_xyz_mm');expected=m.get('geometry_envelope_whd_mm',m['dimensions']['value']);errors=None
 if measured and m['placement']!='under_sink':errors=[round(measured[i]-expected[j],3) for i,j in [(0,0),(2,1),(1,2)]]
 records.append(dict(sku=sku,measured_xyz_mm=measured,comparison_whd_mm=expected,delta_whd_mm=errors,dimension_status='envelope_matches_within_0.1mm' if errors is not None and max(abs(v) for v in errors)<.1 else 'different_or_unverified_datum',appearance_score=None,appearance_verified=False,installation_verified=False))
 recipe=folder/'source/cad-recipe.json'
 if recipe.exists():
  r=json.loads(recipe.read_text('utf8'));r['native_cad_generated']=True;r['verification_scope']='exported native solids; not manufacturer detail validation';recipe.write_text(json.dumps(r,ensure_ascii=False,indent=2),'utf8')
(R/'docs/water/dimension-audit.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),'utf8')
manifest=json.loads((M/'shared/expansion-manifest.json').read_text('utf8'));manifest['completion_status']='30 SKU native CAD/Blend/GLB files generated; appearance, exact installation and browser acceptance incomplete';manifest['native_cad_count']=30
(M/'shared/expansion-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
(R/'integration/water/catalog-delta.json').write_text(json.dumps(dict(products=[json.loads(p.read_text('utf8')) for p in M.glob('*/metadata/contract.json')],merge_policy='only listed purifier keys'),ensure_ascii=False,indent=2),'utf8')
(R/'docs/water/CAD-EXPANSION-STATUS.md').write_text('''# 정수기 원본 확장 현황

30개 SKU의 F3D·STEP·BLEND·GLB 파일 생성. 추가 27종은 실제 Fusion native → OBJ mm → Blender m → GLB Y-up 경로로 갱신했다.

대표 WD520MH, WU523AWB, WS511SH의 F3D와 STEP을 Fusion에서 다시 열어 솔리드 복원을 검사했다. native-reopen-qa.json에 결과를 저장했다.

수정 사항: WD520MH/MC에 상단 LCD·작은 출수부 적용, 3mm 전면 패널 초과 제거. WD523VCT/VHT는 본체 168×398×400과 출수부 포함 168×418×485 기준을 분리했다. 후자의 색상 변형은 동일 형상 후보이며 개별 상세 대조가 필요하다.

dimension-audit.json은 모델 경계와 공식 치수의 차이를 기록한다. 경계 일치만으로 정확한 부품 형상·설치 적합·외관 90점을 인정하지 않는다. 빌트인은 상부/하부 분리 기준이므로 전체 경계를 본체 스펙과 비교하지 않는다.

외관 90점 검수 미완료. 추가 CAD는 미리보기 형상을 솔리드로 구성한 것으로 정확한 연결부·필터 정비 공간·회전축은 미확인이다. 모서리 반경은 Blender의 추정 시각 처리이며 제조사 도면 치수가 아니다. 같은 색상군의 형상 재사용도 후보 수준이다.

기존 규칙·개별 인스턴스 제어·좌표계 유지. 실제 웹 편집기 6항목 통합 검수와 실물 설치 검증은 미완료이며 운영 배포하지 않았다. 다른 가전 폴더는 수정하지 않았다.
''','utf8')
p=R/'tools/water/package_expansion.py';s=p.read_text('utf8');s=s.replace('기존 3종만 Fusion/STEP 원본 보유. 추가 27종은 Blender 생성/기존 형상 재사용 후보이며 Fusion/STEP 원본 미완료.','30종 모두 Fusion/STEP/BLEND/GLB 원본 생성. 추가 27종은 실제 Fusion → Blender → GLB 경로로 재출력. 세부 형상은 미검증 미리보기이며 제조사 CAD 아님.');s=s.replace("or f.name=='index.json':continue", "or f.name=='index.json' or any(part.startswith('cad-') for part in f.parts[:-1]):continue");p.write_text(s,'utf8')
print(json.dumps(dict(native_cad_count=30,envelope_matches=sum(r['dimension_status']=='envelope_matches_within_0.1mm' for r in records),appearance_verified=False)))
