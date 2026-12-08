from research import *
import shutil,subprocess

def main():
    folder=ROOT/'docs/dishwashers/logs';folder.mkdir(parents=True,exist_ok=True)
    names={'dishwasher-interior-batch-a.log':'blender-interior-DW01.log','dishwasher-interior-final-a.log':'blender-interior-DW02-05.log','dishwasher-interior-final-b.log':'blender-interior-DW06-10.log','dishwasher-interior-final-c.log':'blender-interior-DW11-14.log','dishwasher-interior-browser.log':'housetwin-21-sku-browser.log','dishwasher-interior-site-ui.log':'housetwin-site-input.log','dishwasher-interior-service.log':'isolated-service-concurrency.log','dishwasher-interior-glb.log':'three-glb-verification.log'}
    logs=[]
    names['dishwasher-interior-installation.log']='installation-boundaries-interior.log'
    names['dishwasher-interior-optimization.log']='web-rigid-material-batching.log'
    names.update({'dishwasher-21-web-final.log':'housetwin-21-sku-20261204.log','dishwasher-site-web-final.log':'housetwin-site-20261204.log','dishwasher-toe-browser.log':'housetwin-toe-20261204.log','dishwasher-site-regression.log':'installation-20261204.log','dishwasher-toe-tests.log':'toe-20261204.log','dishwasher-site-rules-tests.log':'site-rules-20261204.log','dishwasher-site-service.log':'service-20261204.log','dishwasher-datum-web-final.log':'datum-ui-20261204.log'})
    for src,dest in names.items():
        p=ROOT/'tmp'/src;out=folder/dest;shutil.copyfile(p,out);logs.append({'path':out.relative_to(ROOT).as_posix(),'bytes':out.stat().st_size,'sha256':hashlib.sha256(out.read_bytes()).hexdigest()})
    audit={'fusion_version':'2706.1.17','fusion_native_created_and_reopened_groups':14,'fusion_final_native_reopens':28,'blender_version':'5.3.0','blender_saved_and_reopened_groups':14,'three_version':'0.160.0','actual_housetwin_editor_skus':21,'GLBs_verified':63,'native_unit_note':'F3D display/parameters mm; internal API and exported STEP cm; actual STEP reimport physical dimensions verified; OBJ mm to Blender 0.001 once.','installed_or_configuration_changed':False,'cloud_save':False,'push_merge_deploy':False,'live_hownee_chat_tested':False,'shared_hownee_result_adapter_tested':True,'blender_thumbnail_cache_error':'Blender could not write a user thumbnail cache path. Deliverable BLEND save/reopen and GLB checks passed. No application settings were changed.','proofs':['docs/dishwashers/native-source-tests.json','docs/dishwashers/glb-tests.json','docs/dishwashers/installation-tests.json','docs/dishwashers/service-tests.json','docs/dishwashers/web-qa/browser-results.json','docs/dishwashers/web-qa/site-input-tests.json'],'logs':logs}
    optimization=json.loads((ROOT/'docs/dishwashers/optimization-tests.json').read_text('utf8'))
    audit.update(web_mesh_batching_engine='Three.js 0.160.0 GLTFExporter / BufferGeometryUtils',optimized_glbs=optimization['glb_count'],editable_parts_preserved=True,web_mesh_range=[min(r['web_meshes'] for r in optimization['records']),max(r['web_meshes'] for r in optimization['records'])],geometry_decimated=False)
    audit['proofs'].extend(['docs/dishwashers/optimization-tests.json','docs/dishwashers/interior-fact-audit.json','docs/dishwashers/interior-assessments.json'])
    audit.update(site_rules_revision_date='2026-12-04',toe_web_cases=24,site_web_cases=30,site_rule_cases=json.loads((ROOT/'docs/dishwashers/site-rules-tests.json').read_text('utf8'))['case_count'],actual_hinge_verified=False)
    audit['proofs'].extend(['docs/dishwashers/web-qa/toe-20261204/results.json','docs/dishwashers/web-qa/site-20261204/results.json','docs/dishwashers/site-rules-tests.json','docs/dishwashers/site-fact-audit.json','docs/dishwashers/site-release-audit.json','docs/dishwashers/web-qa/datum-ui-20261204.json'])
    dump(ROOT/'docs/dishwashers/tool-usage-audit.json',audit)
    print(json.dumps({'audit_logs':len(logs),'log_bytes':sum(x['bytes'] for x in logs)},ensure_ascii=False))

if __name__=='__main__':main()
