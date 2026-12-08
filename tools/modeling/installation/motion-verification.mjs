// A successful contact stop is not a successful full-extraction or factory-motion test.
export function assessMotionEvidence(controls,requested,accepted,{assetSha256,rawCrossings=null}={}){
 const missing=[],limited=[];
 for(const c of controls.filter(c=>c.kind==='translation')){
  const want=requested[c.id],got=accepted[c.id];
  if(!Number.isFinite(want)||!Number.isFinite(got)){missing.push(c.id);continue;}
  if(got+1e-6<want)limited.push({id:c.id,requested_fraction:want,accepted_fraction:got,requested_visual_mm:want*c.max,accepted_visual_mm:got*c.max,travel_source:'visualization_estimate_not_factory_specification'});
 }
 const translations=controls.filter(c=>c.kind==='translation').length;
 return {revision:'motion-evidence-20261208-v2',asset_sha256:assetSha256??null,
  configured_full_extension:missing.length?'needs_verification':limited.length?'blocked_by_rendered_contact':translations?'configured_request_reached':'not_applicable',
  missing_controls:missing,limited_drawers:limited,
  unguarded_geometry:rawCrossings===null?'needs_verification':rawCrossings>0?'surface_crossing_detected':'no_strict_surface_crossing_detected_in_tested_pose',
  physical_kinematics:'needs_verification',
  // This checker has neither an actual product nor a verified full path. Do not infer approval.
  physical_installation:'needs_verification',verification_complete:false,
  scope:'Requested linear drawer movement in the current rendered geometry; no manufacturer hinge/travel certification.'};
}
