import {planInstallation} from './layout-engine.mjs';
import {applyLayoutToRig} from './rig-adapter.mjs';
import {cabinetPreviewOptions} from './cabinet-preview-plan.mjs';

/** Official static constraints first; reconstructed sweep space is provisional.
 * Existing furniture is immutable. No result here grants field approval. */
export function planCabinetPlacement(rig,contract,input){
 let usedInput={...input},layout=planInstallation(contract,usedInput),options=null;
 rig.setCabinetEnvironment(null);rig.reset();
 if(input.mode==='new_cabinet'&&input.auto_open_space!==false&&layout.placement){
  applyLayoutToRig(rig,layout);
  options=cabinetPreviewOptions(layout,rig.cabinetEnvelope());
  if(options.status==='visualization_alternatives_only'){
   usedInput={...usedInput,visual_extra_side_mm:options.new_cabinet_extra_each_side_mm??input.visual_extra_side_mm??0,visual_extra_top_mm:options.new_cabinet_extra_top_mm??input.visual_extra_top_mm??0};
   layout=planInstallation(contract,usedInput);
  }
 }
 const axes=['width','height','depth'],comparisons=axes.map((axis,i)=>({axis,required_mm:layout.minimum_design_whd_mm?.[i]??null,available_mm:layout.cabinet?.inner_whd_mm?.[i]??null}));
 const missing=comparisons.filter(x=>x.required_mm==null||x.available_mm==null).map(x=>x.axis);
 const short=comparisons.filter(x=>x.required_mm!=null&&x.available_mm!=null&&x.available_mm+1e-7<x.required_mm);
 const protrusion=layout.placement?.front_protrusion_mm??null,frontBlocked=protrusion>1e-6&&input.allow_front_protrusion!==true;
 const blocked=short.length>0||frontBlocked;
 layout.cabinet_fit={version:'cabinet-placement-20261210-v1',static_space_state:short.length?'not_met':missing.length?'needs_verification':'met',comparisons,missing_axes:missing,shortage_axes:short.map(x=>x.axis),front_protrusion_mm:protrusion,front_protrusion_allowed_for_preview:input.allow_front_protrusion===true,placement_blocked:blocked,reason:short.length?'required_static_space_shortage':frontBlocked?'product_projects_beyond_cabinet_front':!layout.placement?'placement_evidence_or_orientation_missing':'static_design_position_only',new_cabinet_open_space:options?.status??'not_applied',physical_installation:'needs_verification',real_motion:'needs_verification',room_space_for_new_cabinet:'needs_verification',ventilation_path:'needs_verification'};
 if(blocked){layout.candidate_placement=layout.placement;layout.placement=null;layout.design_state='not_met';layout.items.push({id:'cabinet_fit_block',state:'not_met',reason:short.length?'장 내측 치수가 닫힘 외형·공식 이격 기준 설계값보다 작아 자동 배치를 중단함':'제품이 장 전면 밖으로 나오므로 내부 수용 배치를 중단함',comparisons,front_protrusion_mm:protrusion});}
 return{layout,input:usedInput,options};
}
