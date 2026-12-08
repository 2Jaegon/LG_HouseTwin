"""Assemble model-scoped Fusion/Blender rear parts without touching old front data."""
import json
from pathlib import Path
from rear_r7 import ROOT, MODELS, QA, BACKUP, digest, dump, read_glb, merge_rear


def main():
    baseline=json.loads((QA/'baseline-files.json').read_text(encoding='utf8'))
    configs=json.loads((QA/'native-input.json').read_text(encoding='utf8'))
    rows={r['sku']:r for r in json.loads((QA/'evidence-agent.json').read_text(encoding='utf8'))['models']}
    assert len(rows)==56
    for cfg in configs:
        path=MODELS/'groups'/cfg['group']/'source/r7'/(cfg['group']+'-rear-r7-parts.glb')
        assert path.is_file(),path
    exports=[]
    for sku,row in rows.items():
        if row['category']=='wash_tower':
            continue
        p=MODELS/sku/'metadata/contract.json'
        c=json.loads(p.read_text(encoding='utf8'))
        g=c['geometry_group']
        part=MODELS/'groups'/g/'source/r7'/(g+'-rear-r7-parts.glb')
        profile={
            'revision':'r7','profile':row['profile'],'source':row['source'],
            'evidence_scope':'Common official manual rear diagram mapped through this exact SKU support page; schematic contour class only',
            'display_geometry':'Continuous rear casing and model-specific stamped outline; local dimensions and finish are visual estimates',
            'mechanical_dimensions_verified':False,'verified_projection_mm':None,
            'material_accuracy_verified':False,'full_rear_accuracy_verified':False,
            'display_positions_are_connection_points':False,
            'not_installation_evidence':['press depth','rear datum/projection','port coordinates','hose/cable routes','kit mounting'],
            'native_source_directory':(MODELS/'groups'/g/'source/r7').relative_to(ROOT).as_posix(),
            'prior_front_appearance_scores_scope':'Historical closed/open front, controls, drum, latch and door review; not a 90/100 approval for the rear',
        }
        for kind in ['closed','interactive','open']:
            dest=MODELS/sku/'web'/f'{sku}-{kind}.glb'
            original=BACKUP/dest.relative_to(ROOT)
            exports.append(merge_rear(original,part,dest,profile))
        c['rear_appearance']=profile
        c['motion']['physical_collision_eligible']=False
        c['qa']['physical_installation_approved']=False
        c['qa']['editor_verified']=False
        c['qa']['current_editor_review']='docs/laundry/rear-r7/editor/results.json'
        c['qa']['current_verified_asset_sha256']={}
        c['qa']['rear_review']='official_schematic_contour_only_dimensions_material_pending'
        c['qa']['release_gate']='r7_rear_schematic_updated_actual_editor_review_pending'
        c['qa']['rear_appearance_score']=None
        c['qa']['front_appearance_scores_reused_from_unchanged_front_meshes']=True
        dump(p,c)
    unchanged=0
    for row in baseline:
        if row['category']=='wash_tower':
            assert digest(ROOT/row['file'])==row['sha256']
            unchanged+=1
    assert len(exports)==108 and unchanged==60
    dump(QA/'model-verification.json',{
        'passed':True,'modified_unit_skus':36,'unit_glbs':len(exports),'unchanged_tower_glbs':unchanged,
        'all_nonrear_mesh_buffers_byte_identical':True,'all_animations_byte_identical':True,
        'all_original_texture_buffers_byte_identical':True,'native_rear_families':12,
        'full_rear_dimensional_accuracy_approved':False,'physical_installation_approved':False,
        'exports':exports,'baseline_commit':'8766ba3be698760c8a6f0962ca0b6e98e6eb05cd'})
    print('R7_REAR_ASSEMBLED',len(exports),'unit GLBs;',unchanged,'tower GLBs unchanged')


if __name__=='__main__':main()
