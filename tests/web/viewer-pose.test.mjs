import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
const source=await readFile(new URL('../../apps/web/js/viewer.js',import.meta.url),'utf8');
function method(name,env){const start=source.indexOf(`    ${name}(`),end=source.indexOf('\n    },',start);return vm.runInNewContext('({'+source.slice(start,end+6)+'})',env)[name];}
function constant(name,env){if(name==='onMove')Object.assign(env,{rememberEdgePointer:()=>true,catalogDrag:null,catalogPreview:null});const start=source.indexOf(`  const ${name} =`),end=source.indexOf('\n  };',start);return vm.runInNewContext(source.slice(start,end+5)+`;${name}`,env);}
function ring(allowed){
  const seen=[],moved=[],node={rotation:{y:.05}},arm={rotation:{y:.05}};
  const env={ringPoint:()=>[1,1],pointerAngle:()=>.5,snapTurn:()=>.4,turnTo:()=>.4,wrap:x=>x,rotY:()=>.05,
    ringDrag:{item:{kind:'placement',id:'p',xz:[2,2],yaw:1},nodes:[node],rot:.05,grab:0,a:.05,yaw:1,moved:false},
    rotRing:{getObjectByName:()=>arm},ringChip:{style:{},hidden:true},el:{getBoundingClientRect:()=>({left:0,top:0})},degLabel:()=>'',handlers:{canPose:it=>{seen.push(it);return allowed;},onRingMove:it=>moved.push(it)}};
  return {env,node,arm,seen,moved,run:()=>constant('moveRing',env)({clientX:0,clientY:0})};
}
test('ring rotation asks canPose before changing nodes and retains the last valid yaw when rejected',()=>{
  const x=ring(false);x.run();assert.equal(x.seen.length,1);assert.ok(Math.abs(x.seen[0].yaw-(Math.PI/2-.4))<1e-10);
  assert.equal(x.node.rotation.y,.05);assert.equal(x.arm.rotation.y,.05);assert.equal(x.env.ringDrag.yaw,1);assert.equal(x.env.ringDrag.a,.05);assert.equal(x.env.ringDrag.moved,false);assert.equal(x.moved.length,0);
});
for(const answer of [true,undefined])test('ring rotation preserves accepted and unspecified canPose behavior: '+answer,()=>{
  const x=ring(answer);x.run();assert.equal(x.seen.length,1);assert.equal(x.node.rotation.y,.4);assert.equal(x.moved.length,1);
});
test('rotateHeld rejects an invalid proposed yaw without changing held geometry or notifying a move',()=>{
  let moved=0,seen;const held={kind:'placement',id:'p',xz:[2,2],yaw:1,surface:null,turned:false,freeYaw:.5};
  method('rotateHeld',{held,handlers:{canPose:it=>{seen=it;return false;},onHoldMove:()=>moved++}})(.3);
  assert.ok(seen,'proposed pose must be checked');assert.equal(seen.yaw,1.3);assert.equal(held.yaw,1);assert.equal(held.turned,false);assert.equal(held.freeYaw,.5);assert.equal(moved,0);
});
test('rotateHeld still rotates when there is no pose hook and respects wall and group restrictions',()=>{
  let moved=0;const held={kind:'placement',id:'p',xz:[2,2],yaw:1};const rotate=method('rotateHeld',{held,handlers:{onHoldMove:()=>moved++}});
  rotate(.3);assert.equal(held.yaw,1.3);assert.equal(moved,1);held.surface='wall';rotate(.3);assert.equal(held.yaw,1.3);held.surface=null;held.group='g';rotate(.3);assert.equal(held.yaw,1.3);
});
test('E plus mouse rotation rejects an invalid yaw before changing spin, yaw or notifications',()=>{
  const held={kind:'placement',id:'p',xz:[2,2],yaw:1,turned:false,freeYaw:.5};let seen,moved=0;
  constant('onMove',{walk:null,boxDrag:null,wallHoverMode:false,stretchDrag:null,insideDrag:null,edgeDrag:null,ringDrag:null,lightDrag:null,grabbing:null,held,rotKey:true,SPIN_RAD_PER_PX:.012,SNAP_RAD:Math.PI/4,handlers:{canPose:it=>{seen=it;return false;},onHoldMove:()=>moved++}})({movementX:10});
  assert.ok(seen,'E rotation must check the proposed pose');assert.equal(seen.yaw,1.12);assert.equal(held.yaw,1);assert.equal(held.spin,undefined);assert.equal(held.turned,false);assert.equal(held.freeYaw,.5);assert.equal(moved,0);
});
test('E plus mouse still accepts Shift snapping when a pose hook permits it',()=>{
  const held={kind:'placement',id:'p',xz:[2,2],yaw:1};let moved=0;
  constant('onMove',{walk:null,boxDrag:null,wallHoverMode:false,stretchDrag:null,insideDrag:null,edgeDrag:null,ringDrag:null,lightDrag:null,grabbing:null,held,rotKey:true,SPIN_RAD_PER_PX:.012,SNAP_RAD:Math.PI/4,handlers:{canPose:()=>true,onHoldMove:()=>moved++}})({movementX:10,shiftKey:true});
  assert.equal(held.spin,1.12);assert.equal(held.yaw,Math.PI/4);assert.equal(held.turned,true);assert.equal(moved,1);
});
