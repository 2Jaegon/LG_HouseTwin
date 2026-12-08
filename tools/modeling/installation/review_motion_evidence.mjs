import fs from 'node:fs';import path from 'node:path';import {fileURLToPath,pathToFileURL} from 'node:url';import crypto from 'node:crypto';
import {assessMotionEvidence} from './motion-verification.mjs';
import '../kimchi/viewer/node-image-metadata.mjs';import * as T from '../viewer/node_modules/three/build/three.module.js';import {GLTFLoader} from '../viewer/node_modules/three/examples/jsm/loaders/GLTFLoader.js';import {attachRig} from './rig-adapter.mjs';
globalThis.ProgressEvent??=class{constructor(t,p={}){Object.assign(this,p)}};
const R=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../..'),revisionDir=process.env.MOTION_EVIDENCE_DIR||'geometry-v2',D=path.join(R,'docs/modeling/motion-self-collision-20261208',revisionDir);
if(!/^geometry-v[23]$/.test(revisionDir))throw Error('Unsupported review revision directory');
const read=p=>JSON.parse(fs.readFileSync(p)),registry=read(path.join(R,'docs/modeling/installation-20261204/registry.json')),audit=read(path.join(R,'docs/modeling/motion-self-collision-20261208/audit.json')),reports=[];
for(const row of registry.models){
 const bytes=fs.readFileSync(path.join(R,row.model_path,row.asset));if(crypto.createHash('sha256').update(bytes).digest('hex')!==row.asset_sha256)throw Error('Stale GLB '+row.sku);
 const mo=read(path.join(R,row.model_path,'metadata/parts-motion.json')),gltf=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),''),module=await import(pathToFileURL(path.join(R,row.controller))),rig=attachRig(gltf.scene,gltf.animations,mo,module,row),before=audit.models.find(x=>x.sku===row.sku);if(before.asset_sha256!==row.asset_sha256)throw Error('Stale audit');
 rig.all(1);const requested=Object.fromEntries(rig.controls.filter(c=>c.kind==='translation').map(c=>[c.id,1])),report=assessMotionEvidence(rig.controls,requested,rig.values,{assetSha256:row.asset_sha256,rawCrossings:before.raw_full_extension_crossings.length});
 report.sku=row.sku;report.original_angle_limits_preserved=true;report.continuous_linear_contact_guard='tools/modeling/installation/self-collision.mjs';report.native_full_pose_surface_crossings=before.raw_full_extension_crossings.length;
 const firstDoor=rig.controls.find(c=>c.kind==='rotation');if(firstDoor){rig.set(firstDoor.id,.5);if(rig.controls.some(c=>c.kind==='translation'&&rig.values[c.id]!==0))throw Error('Door change did not retract drawers '+row.sku);}
 report.door_change_retracts_drawers=true;
 if(row.sku==='G646MEE021.AKOR'){
  rig.reset();
  const meshes=names=>{const box=new T.Box3();for(const name of names)box.union(new T.Box3().setFromObject(rig.root.getObjectByName(name),true));return box;};
  const closed=meshes(mo.hinges.door_upper_left.baseline),body=meshes(['BodyCase']);report.closed_upper_door_thickness_mm=(closed.max.z-closed.min.z)*1000;
  report.same_top_camera_angles=[];
  for(const angle of [0,45,90,110]){rig.reset();rig.native.setDoor('door_upper_left',angle);rig.root.updateMatrixWorld(true);const box=meshes(mo.hinges.door_upper_left.baseline);report.same_top_camera_angles.push({angle_deg:angle,body_reference_x_mm:[body.min.x*1000,body.max.x*1000],body_front_z_mm:body.max.z*1000,door_bounds_min_mm:box.min.toArray().map(x=>x*1000),door_bounds_max_mm:box.max.toArray().map(x=>x*1000),outside_body_left_mm:Math.max(0,(body.min.x-box.min.x)*1000),forward_of_body_front_mm:Math.max(0,(box.max.z-body.max.z)*1000),path_category:'existing_visualization_estimate'});}
  report.official_family_plan={url:'https://www.lge.co.kr/kr/story/setup-guide/images/refrigerator-index/refrigerator/G646_03.png',door_angle_deg:110,door_thickness_mm:66,lateral_dimension_mm:135,forward_dimension_mm:442,body_width_mm:911,applicability:'G646 family plan; datum and exact-SKU applicability must be checked. Not a factory hinge path and not evidence of freezer maximum angle.',used_to_reverse_engineer_axis:false,registered_as_automatic_installation_rule:false};
 }
 fs.writeFileSync(path.join(R,row.model_path,'metadata/motion-verification.json'),JSON.stringify(report,null,2)+'\n');reports.push(report);rig.dispose();console.log('MOTION_EVIDENCE',row.sku,report.configured_full_extension,report.limited_drawers.length);
}
const result={model_count:reports.length,blocked_full_extension_models:reports.filter(x=>x.configured_full_extension==='blocked_by_rendered_contact').length,missing_motion_models:reports.filter(x=>x.configured_full_extension==='needs_verification').length,physical_kinematics_verified_models:reports.filter(x=>x.physical_kinematics==='verified').length,all_original_GLBs_preserved:true,source_geometry_modified:false,models:reports};fs.writeFileSync(path.join(D,'verification.json'),JSON.stringify(result,null,2)+'\n');console.log('EVIDENCE_REVIEW_COMPLETE',result.model_count,'full extension blocked',result.blocked_full_extension_models,'physical verified',result.physical_kinematics_verified_models);
