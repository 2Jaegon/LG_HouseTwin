"""T876-only provenance review; does not change CAD, BLEND, GLBs or input library."""
from pathlib import Path
import json, hashlib, shutil, subprocess

R = Path(__file__).resolve().parents[2]
M = R / 'models/lg/refrigerators/T876MEE1H1.CKOR'
INPUT = R.parent / 'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130'
PRODUCT = 'https://www.lge.co.kr/product/refrigerators/t876mee1h1'
MANUAL = 'https://gscs-b2c.lge.com/open/downloadFile?fileId=OKSVlmUDzoQqSyeRo6kwiw'
RELATED = 'https://gscs-b2c.lge.com/open/downloadFile?fileId=LuQhmLf8ZMxg8pHShCqA#page=20'

def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p, obj): p.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

assets = [p for d in ['source/v2', 'web'] for p in sorted((M/d).iterdir())
          if p.suffix in ['.f3d', '.step', '.blend', '.glb']]
records = [dict(path=p.relative_to(R).as_posix(), bytes=p.stat().st_size, sha256=sha(p)) for p in assets]
audit = dict(sku='T876MEE1H1.CKOR', reviewed='2026-12-02',
             preserved_git_revision='1e137b5c73ec59e4df7d9f245e74bdcd4fc2a1c4',
             files_before_policy_revision=records, installed_tools_are_not_usage_evidence=True)
audit['prior_execution'] = {
    'Fusion': {'status': 'verified_saved_output_and_execution_result',
               'work': 'Own baseline imported; 38 bodies/182 history retained; hollow case and detail solids revised; F3D saved, STEP exported, reopened/edit-reverted.',
               'script': 'tools/modeling/revise_t876_fusion.py',
               'evidence': ['qa/cad-revision.json', 'qa/fusion-reopen.json'],
               'checks': read(M/'qa/fusion-reopen.json')},
    'Blender': {'status': 'verified_execution_log_saved_source_and_exports',
                'work': 'Materials, five separated/nested door rigs, eight drawers, folding shelf, editable text, 16 animation actions and four GLB exports.',
                'script': 'tools/modeling/revise_t876_blender.py',
                'evidence': ['source/v2/T876MEE1H1-v2.blend', 'qa/blend-reopen.json', 'qa/prior-execution-excerpts.json'],
                'checks': read(M/'qa/blend-reopen.json')},
    'Three.js': {'status': 'verified_node_r160_asset_tests; prior_browser_full_sequence_unverified',
                 'work': 'Runtime clamps, individual control, interlocks, nested MagicSpace, instance materials, yaw/orbit and viewer lighting; these are runtime behavior, not factory linkage.',
                 'evidence': ['qa/motion-regression.json', 'integration/t876-controller.mjs', 'tools/modeling/viewer/t876.html']}}
logs = []
for name in ['t876-full.log', 't876-full-reopen.log', 't876-render-open.log']:
    p = R/'tmp/priority-20261202'/name
    if p.exists():
        lines = p.read_text(encoding='utf8', errors='replace').splitlines()
        selected = [x for x in lines if any(t in x for t in ['Saved as', 'T876_SAVED', 'glTF export', 'T876_ACTUAL_GLB_RENDERED', 'shared_parts_checked', 'source_action_count'])]
        logs.append(dict(original_path=p.relative_to(R).as_posix(), bytes=p.stat().st_size,
                         sha256=sha(p), excerpts=selected))
write(M/'qa/prior-execution-excerpts.json', dict(sku=audit['sku'], logs=logs))
write(M/'qa/tool-usage-audit.json', audit)

search = []
for root in [INPUT, R.parent/'LG-Official-Appliances-20261122']:
    files = [p for p in root.rglob('*T876MEE1H1*') if p.is_file()]
    candidates = [p for p in files if p.suffix.lower() in ['.dwg','.dxf','.xlsx','.csv','.mp4','.mov','.svg','.pdf']]
    search.append(dict(root=str(root), exact_sku_named_files=len(files),
                       engineering_or_measurement_filename_candidates=[str(p) for p in candidates]))
write(M/'qa/model-specific-source-search.json', dict(sku=audit['sku'], searches=search,
    also_reviewed=['references/intake-reference-index.json', 'metadata/baseline-metadata.json',
                  'baseline/library/handoffs/LG-INSTALLATION-CABINET25-CORRECTION-20261126-r1/contracts/T876MEE1H1.CKOR.json'],
    result='No verified model-specific hinge plan, measured video, door thickness or maximum lateral projection found in reviewed records. Existing CAD is a modeling proxy, not measured manufacturer CAD.',
    exhaustive_all_project_file_contents=False))

related_source = INPUT/'sources/documents/LuQhmLf8ZMxg8pHShCqA.pdf'
related_copy = M/'references/manual/MFL71401547-related-T876MEE012.pdf'
assert related_source.exists()
shutil.copyfile(related_source, related_copy)
common = dict(url=PRODUCT, file='references/official-product.json', locator='제품 스펙')
ledger = dict(sku=audit['sku'], reviewed='2026-12-02',
    categories=['official_spec','measured','related_model_reference','visualization_estimate'],
    measured_values=[],
    official_spec={
        'installation_type': dict(value='freestanding', label='프리스탠딩', source=common),
        'main_door_count': dict(value=4, source=common),
        'nominal_whd_mm': dict(value=[914,1787,918], source=common),
        'upper_refrigerator_max_deg': dict(value=135, applies_only_to=['door_upper_left','door_upper_right'],
            source={**common,'locator':'스펙 / 크기·무게 / 도어 열림 각도 135˚ (냉장칸 기준)'},
            does_not_verify=['hinge_position','motion_path','door_thickness','installation_sweep'])},
    related_model_reference=[dict(model='T876MEE012', manual='MFL71401547 Rev03_091025', printed_page=20,
        file=related_copy.relative_to(M).as_posix(), sha256=sha(related_copy), url=RELATED,
        freestanding_type1=dict(closed_whd_mm=[914,1787,918],G_mm=1293,H_mm=1667),
        applies_to_T876MEE1H1_motion=False, allowed_use='Reference record only',
        forbidden_use=['pivot reverse calculation','installation rule','validated swept envelope'])],
    own_support_common_manual=dict(manual='MFL71401557 Rev00_032526', url=MANUAL,
        file='references/manual/OKSVlmUDzoQqSyeRo6kwiw.pdf',
        scope='Exact SKU support-linked shared manual; closed dimensions and stated general spacing only. Common G/H diagram is not proof of a measured T876 hinge path.'),
    unverified_physical_values=['upper hinge position and trajectory','door thickness','freezer maximum opening',
        'MagicSpace maximum opening','drawer travel','maximum door/handle projection from body side'],
    visualization_estimates={},
    installation_sweep=dict(status='needs_verification',label='확인 필요',
        verified_model_specific_path=False, use_animation_for_fit_verdict=False,
        evidence_needed=['T876MEE1H1.CKOR 상부 냉장문 개폐 평면도 또는 실물 상면 영상','본체 측면 기준 문·손잡이 최대 돌출량','냉동문·매직스페이스 한계각과 서랍 실측 이동량']),
    comparison_only=dict(model='G646GBB341',url='https://www.lge.co.kr/product/refrigerators/g646gbb341',
        apply_to_T876=False, prohibited_transfers=['zero-clearance hinge','110 degree limit','4mm side gap','standalone installation kit']))
spec = read(M/'metadata/parts-motion.json')
for id,h in spec['hinges'].items():
    ledger['visualization_estimates'][id] = dict(
        pivot_CAD_mm=h['pivot_mm'], closed_position_GLB_parent_local_m=h['closed_position_glb_m'],
        path='fixed-axis rotation; visualization reconstruction',
        software_max_deg=h['max_deg'], official_max_deg=h['official_max_deg'],
        max_category='official_spec' if h['official_max_deg'] is not None else 'visualization_estimate',
        pivot_and_path_category='visualization_estimate',
        source='metadata/parts-motion.json#/hinges/'+id,
        reconstruction_script='tools/modeling/t876_parts.py', physical_path_verified=False)
    h['evidence'] = dict(max_category=ledger['visualization_estimates'][id]['max_category'],
        max_source=PRODUCT if h['official_max_deg'] is not None else 'metadata/evidence-ledger.json#/visualization_estimates/'+id,
        pivot_category='visualization_estimate', path_verified=False, installation_eligible=False)
for id,d in spec['drawers'].items():
    ledger['visualization_estimates'][id]=dict(travel_mm=d['travel_mm'],
        minimum_door_open_deg=d['minimum_door_open_deg'], category='visualization_estimate',
        source='metadata/parts-motion.json#/drawers/'+id)
ledger['visualization_estimates']['folding_shelf']={**spec['folding_shelf'],
    'category':'visualization_estimate','source':'metadata/parts-motion.json#/folding_shelf'}
ledger['visualization_estimates']['mullion']={**spec['mullion'],
    'category':'visualization_estimate','source':'metadata/parts-motion.json#/mullion'}
ledger['visualization_estimates']['door_thickness']=dict(physical_mm=None,
    panel_proxy_mm=45, category='visualization_estimate',
    source='metadata/parts-motion.json#/retained_original_parts/LeftUpperPanel',
    note='45mm describes modeled face panel only, not measured complete door thickness.')
write(M/'metadata/evidence-ledger.json',ledger)
spec['motion_usage']=dict(purpose='visualization_only',installation_eligible=False,
    evidence_ledger='metadata/evidence-ledger.json',assessment='integration/t876-installation.mjs')
write(M/'metadata/parts-motion.json',spec)

policy=dict(sku=audit['sku'], schema='housetwin.t876-evidence-gate/1',
    nominal_whd_mm=[914,1787,918], door_sweep_verdict='needs_verification',
    use_visual_animation_for_installation=False, approved_hinge_path=None,
    legacy_T876_contract_preserved_at_input=True,
    checked_rules=[dict(id='wall_'+s, minimum_mm=100, source=MANUAL,printed_page=22 if s=='rear' else 27,
        file='references/manual/OKSVlmUDzoQqSyeRo6kwiw.pdf',scope='벽 또는 천장; 옆장 개폐 판정과 구분')
        for s in ['left','right','rear','ceiling']]+[dict(id='overhead_cabinet',minimum_mm=25,
        source=MANUAL,printed_page=22,file='references/manual/OKSVlmUDzoQqSyeRo6kwiw.pdf',
        scope='상부 가구가 있을 때 문 위쪽과 가구 사이; 센서 유무로 면제하지 않음')],
    scope='T876-only partial assessment. No replacement of common catalog, no production deployment; all other installation requirements require host integration.')
write(M/'metadata/installation-policy.json',policy)
print(json.dumps(dict(asset_files_unchanged=len(records),logs=len(logs),related_pdf_sha256=sha(related_copy)),indent=2))
