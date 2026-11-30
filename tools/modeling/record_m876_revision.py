from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/M876GBB582.AKOR'
def read(p):return json.loads(p.read_text('utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
motion=read(m/'qa/motion-regression.json');assert motion['passed'] and motion['asset_sha256']==sha(m/'web/M876GBB582-interactive.glb')
assert read(m/'qa/fusion-reopen.json')['passed'] and read(m/'qa/blend-reopen.json')['passed']
for row in read(m/'metadata/lineage.json')['inputs']:assert sha(r/row['repo_path'])==row['sha256']
sources=read(m/'references/sources.json');reviewed=['01','03','04','05','06','07','08','09','10','11','12','14']
for item in sources['gallery']:
 if Path(item['path']).name[:2] in reviewed:item['review_status']='visually_reviewed'
sources.update(upper_spec_verified_url='https://www.lge.co.kr/product/refrigerators/m876gbb582',reviewed_manual_pages=[12,13,21,31],notes=['Double MagicSpace: whole upper door and outer cover are distinct','M876 freezer doors have3baskets each; G646 lower basket-free layout not reused','Lower135 and outer110 are provisional viewing caps; not official stops'])
dump(m/'references/sources.json',sources)
p=read(r/'docs/modeling/progress.json');x=p['models']['M876GBB582.AKOR'];x.update(status='interior_and_nested_doors_foundation_WIP',last_completed_stage='Existing b125 source revised: true hollow body/window,272 shared parts,6door nodes,9drawers,16clips; CAD/BLEND reopen and actual r160 loader checks passed',source_parity={'CAD_bodies':292,'GLB_meshes':292,'shared_parts':272,'closed_bounds_tolerance_mm':.05,'verified':True},motion={'upper_official_max_deg':135,'lower_official_max_deg':None,'lower_software_cap_deg':135,'outer_official_max_deg':None,'outer_software_cap_deg':110,'nested_parent_child':True,'factory_hinge_geometry_verified':False},outputs=[{'path':f.relative_to(r).as_posix(),'bytes':f.stat().st_size,'sha256':sha(f)} for f in [*sorted((m/'source/v2').glob('*')),*sorted((m/'web').glob('*.glb'))] if f.suffix in ['.f3d','.step','.blend','.glb']],next_resume='Actual r160 browser main-vs-MagicSpace/rotation check, then photo-profile refinement and fixed rubric scoring. No90-point completion claim yet.',remaining=['Actual r160 browser controls and final screen review','Refine basket/drawer profiles, ice units, seals and control details against gallery09/11','Improve glass/light/render calibration','Resolve or explicitly retain model-specific lower/outer stop-angle uncertainty','Score closed/open fixed32-item rubric; target90 each not yet assessed'])
dump(r/'docs/modeling/progress.json',p)
dump(m/'qa/revision-scope.json',{'status':'WIP foundation, no90-point approval','retained_baseline_meshes':20,'new_shared_parts':272,'real_changes':['BodyCase hollow3compartments','Case top-drop120to24mm photo estimate','Main upper carrier portals','Real KnockOn aperture and physical glass','Nested left/right outer covers','Four half-width shelf planes,9drawers and12door baskets','Distinct mini-cube and craft-ice housings'],'not_completed':['Fine basket/bin cross-sections','Exact hidden hinges and damping','Ice-machine detailed forms and labels','Final material calibration and fixed visual score'],'source_and_actual_glb_verified':True})
(r/'docs/modeling/NEXT.md').write_text('''# Active: M876GBB582.AKOR — foundation revised WIP

G646 accepted handoff: keep lower official_max=null, software0..110 and documented
reconstructed path. Its delivery_complete is true; official-data gate stays false.

M876 now has actual revised F3D/STEP/BLEND and4GLBs. Baseline b125 originals remain
unchanged.272 shared parts /292solids-meshes,6door nodes (4full+2outer),9drawers,
16clips. CAD archive reopen, width edit/revert, BLEND reopen/vertex edit/revert,
shared bounds and exact r160 GLB/controller checks passed. See qa/*.json.

Next: open http://127.0.0.1:8767/tools/modeling/viewer/m876.html in actual browser.
Test right/left outer MagicSpace with main closed; combined main+outer; independent
full doors, reset, drawers, KnockOn and product/camera rotation. Archive evidence.
Then refine M876-specific basket/bin profiles and ice units against gallery09/11;
score the frozen32-item checklist. No visual90-point pass has been assigned.
Upper main official135; lower cap135 and outer cap110 remain software-only.
Do not apply G646 Fit&Max translating hinge to M876 freestanding.
Scripts: revise_m876_blender.py, revise_m876_fusion.py, verify_m876_blend.py,
verify_m876_fusion.py and viewer/verify-m876.mjs. Preserve CAD/BLEND parity.
''','utf-8');print('M876 actual revision checkpoint recorded')
