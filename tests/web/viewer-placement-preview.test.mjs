import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import * as THREE from '../../apps/web/vendor/three/three.module.min.js';
import {createVisibleFloorOrigin} from '../../apps/web/js/previeworigin.js';
const source=fs.readFileSync(new URL('../../apps/web/js/viewer.js',import.meta.url),'utf8');
function method(name,env){const start=source.indexOf(`    ${name}(`);assert.ok(start>=0,`${name} 메서드가 필요합니다`);const end=source.indexOf('\n    },',start);return vm.runInNewContext('({'+source.slice(start,end+6)+'})',env)[name];}
const rect={left:300,top:100,width:1000,height:600};
function setup(){
  const cam=new THREE.PerspectiveCamera(45,1000/600,.05,100);cam.position.set(0,8,8);cam.lookAt(0,0,0);cam.updateMatrixWorld();
  const floor=new THREE.Mesh(new THREE.PlaneGeometry(30,30),new THREE.MeshBasicMaterial({side:THREE.DoubleSide}));floor.rotation.x=-Math.PI/2;floor.updateMatrixWorld();
  const ghost=new THREE.Group(),calls=[];
  const env={THREE,cam,ghost,ctl:{enabled:true},catalogPreview:null,catalogDrag:null,stopEdgePan(){},structuredClone,renderer:{domElement:{getBoundingClientRect:()=>rect}},
    handlers:{editorViewport:()=>({rect:{...rect,width:600}})},visibleFloorOrigin:createVisibleFloorOrigin(THREE),previewFloorTargets:()=>({floors:[floor],walls:[]}),
    api:{setGhost(res){calls.push(res);ghost.clear();if(res)ghost.add(new THREE.Group());}}};
  return {env,calls};
}
test('최초 위치는 렌더러와 보이는 편집 영역을 구분한 중앙 바닥이다',()=>{
  const {env}=setup(),r=method('previewOrigin',env)();assert.ok(r);assert.ok(Math.abs(r.screen[0]-600)<1e-6);assert.ok(Math.abs(r.screen[1]-400)<1e-6);
});
test('보이는 바닥이 없으면 미리보기 좌표를 만들지 않는다',()=>{
  const {env}=setup();env.previewFloorTargets=()=>({floors:[],walls:[]});assert.equal(method('previewOrigin',env)(),null);
});
test('미확정 모델은 ghost에 하나만 표시하고 취소 시 완전히 제거한다',()=>{
  const {env,calls}=setup(),set=method('setPlacementPreview',env),res={sku:'DEE6BGE',size_m:[.598,.815,.567],pose:{center_xz:[2,3],yaw_rad:Math.PI/2},base_m:0};
  set(res);assert.equal(env.ghost.children.length,1);assert.equal(env.catalogPreview.sku,'DEE6BGE');
  set({...res,sku:'decor:table'});assert.equal(env.ghost.children.length,1);assert.equal(env.catalogPreview.sku,'decor:table');
  set(null);assert.equal(env.ghost.children.length,0);assert.equal(env.catalogPreview,null);assert.equal(calls.length,3);
});
