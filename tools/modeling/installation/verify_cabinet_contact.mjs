import assert from 'node:assert/strict';
import * as T from '../viewer/node_modules/three/build/three.module.js';
import {assessCabinetContact} from './cabinet-contact.mjs';
// Synthetic geometry verifies warning semantics, never LG physical dimensions.
const root=new T.Group(),door=new T.Group(),furniture=new T.Group();door.name='door';root.add(door);
const mesh=new T.Mesh(new T.BoxGeometry(.2,.5,.04));mesh.name='test_door';door.add(mesh);
const rig={root,controls:[{id:'door'}]},panel=new T.Mesh(new T.BoxGeometry(.018,1,.6));panel.name='side';furniture.add(panel);
let count=0;function check(expected){const r=assessCabinetContact(rig,furniture);assert.equal(r.status,expected);assert.equal(r.physical_installation,'needs_verification');assert.equal(r.continuous_full_sweep_verified,false);count+=3;return r;}
panel.position.x=.105;check('rendered_overlap');
panel.position.x=.109;check('no_overlap_in_current_rendered_pose_only'); // surface touch excluded
panel.position.x=.5;check('no_overlap_in_current_rendered_pose_only');
panel.position.set(0,0,0);panel.scale.set(20,1,1);check('rendered_overlap'); // mesh contained by board volume
panel.scale.set(1,1,1);panel.position.set(.105,0,0);const group=new T.Group();group.add(root,furniture);group.rotation.y=1.1;group.position.set(2,0,4);group.updateMatrixWorld(true);check('rendered_overlap');
const results=[];group.rotation.y=0;group.position.set(0,0,0);mesh.position.set(.1,0,.02);door.position.x=-.2;door.rotation.y=0;
for(const front of[-.15,0,.15]){panel.position.set(-.209,0,front-.3);check('no_overlap_in_current_rendered_pose_only');door.rotation.y=-135*Math.PI/180;const r=assessCabinetContact(rig,furniture);assert.equal(r.physical_installation,'needs_verification');count++;results.push({side_panel_front_relative_to_closed_front_m:front,status:r.status});door.rotation.y=0;}
assert.equal(results[0].status,'no_overlap_in_current_rendered_pose_only');assert.equal(results[2].status,'rendered_overlap');count+=2;
furniture.clear();check('not_checked_no_verified_placement');
console.log(JSON.stringify({synthetic_checks:count,passed:true,side_panel_front_cases:results,physical_installation:'needs_verification'}));
