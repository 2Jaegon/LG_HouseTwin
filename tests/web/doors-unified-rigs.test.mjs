// 실제 전달 GLB·컨트롤러·rig 사양으로 전체 문/서랍을 검증한다. 이미지 재질만 Node에서 읽지 않는다.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {MeshoptDecoder} from '../../apps/web/vendor/meshopt/meshopt_decoder.module.js';
import {driveRig,partOf,rigParts} from '../../apps/web/js/rigs/parts.js';

const WEB=new URL('../../apps/web/',import.meta.url),THREE_URL=new URL('vendor/three/three.module.min.js',WEB).href;
const rewritten=new Map();
// 브라우저 import-map의 bare `three`를 같은 vendored Three로 해석한다. 컨트롤러 코드는 변경하지 않는다.
async function moduleUrl(file){
  if(rewritten.has(file.href))return rewritten.get(file.href);
  const source=fs.readFileSync(file,'utf8'),dependencies=new Map();
  const imports=/(^\s*import\s+[\s\S]*?\sfrom\s+)(["'])([^"']+)\2/gm;
  for(const m of source.matchAll(imports)){
    const name=m[3];if(dependencies.has(name))continue;
    assert.ok(name==='three'||name.startsWith('.'),`지원되지 않은 import ${name}`);
    dependencies.set(name,name==='three'?THREE_URL:await moduleUrl(new URL(name,file)));
  }
  const code=source.replace(imports,(_,prefix,q,name)=>prefix+JSON.stringify(dependencies.get(name)));
  const url=`data:text/javascript;base64,${Buffer.from(code+'\n//# sourceURL='+file.href).toString('base64')}`;
  rewritten.set(file.href,url);return url;
}
const {RIG_MAKERS}=await import(await moduleUrl(new URL('js/rigs/handoff.js',WEB)));
const {GLTFLoader}=await import(await moduleUrl(new URL('vendor/three/addons/loaders/GLTFLoader.js',WEB)));
const loader=new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const modelIndex=JSON.parse(fs.readFileSync(new URL('models/products/index.json',WEB),'utf8')).models;
const readSpec=sku=>JSON.parse(fs.readFileSync(new URL(`models/products/rigs/${sku}.json`,WEB),'utf8'));
async function model(sku,spec){
  assert.ok(modelIndex[sku]?.file,`${sku} 실제 모델 매핑`);
  const raw=fs.readFileSync(new URL(`models/products/${modelIndex[sku].file}`,WEB)),jsonLength=raw.readUInt32LE(12);
  assert.equal(raw.readUInt32LE(0),0x46546c67,'실제 GLB 입력');
  const json=JSON.parse(raw.subarray(20,20+jsonLength).toString('utf8'));
  // 형상·계층·관절·애니메이션·BIN은 그대로 두고 Node 이미지 디코딩만 생략한다.
  json.materials=(json.materials||[]).map(()=>({}));delete json.images;delete json.textures;
  const text=Buffer.from(JSON.stringify(json)),pad=Buffer.alloc(Math.ceil(text.length/4)*4,0x20);text.copy(pad);
  const header=Buffer.from(raw.subarray(0,12)),chunk=Buffer.alloc(8),binary=raw.subarray(20+jsonLength);
  header.writeUInt32LE(12+8+pad.length+binary.length,8);chunk.writeUInt32LE(pad.length,0);chunk.writeUInt32LE(0x4e4f534a,4);
  const bytes=Buffer.concat([header,chunk,pad,binary]);
  const gltf=await loader.parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),'');
  gltf.scene.userData.sku=spec.sku; // viewer가 전달하는 실제 모델 식별값
  return {root:gltf.scene,spec:{...spec,clips:gltf.animations}};
}
function observed(snapshot,p,spec){
  if(spec.nodes?.[p.id])return snapshot[p.id]*(p.kind==='door'?p.max:1);
  if(p.kind==='door')return snapshot.doors?.[p.id]??snapshot.door_deg;
  return snapshot.drawers?.[p.id]??snapshot.racks?.[p.id]??(p.id==='OvenTray'?snapshot.tray:undefined);
}
const near=(actual,expected,label)=>assert.ok(Number.isFinite(actual)&&Math.abs(actual-expected)<1e-5,`${label}: ${actual} / ${expected}`);

test('모두 열기는 4개 문 뒤 10개 서랍까지 목표에 포함한다',()=>{
  const parts=rigParts(readSpec('G646GBB021')),driver=driveRig({setDoor:(_,v)=>v,setDrawer:(_,v)=>v,update(){}},parts);
  driver.setAll(true);
  assert.equal(parts.filter(p=>p.kind==='drawer').length,10);
  for(const p of parts)assert.equal(driver.state()[p.id],p.max,p.id);
});

for(const [sku,make] of Object.entries(RIG_MAKERS))test(`실제 ${sku}: 모두 열기·닫기가 모든 문·서랍과 부모 조건을 지킨다`,async()=>{
  const source=readSpec(sku),loaded=await model(sku,source),parts=rigParts(loaded.spec);
  const controller=make(loaded.root,loaded.spec),driver=driveRig(controller,parts);
  const pose=[loaded.root.position.toArray(),loaded.root.quaternion.toArray(),loaded.root.scale.toArray()];
  const checkSequence=()=>{
    const snapshot=controller.snapshot();
    for(const p of parts.filter(p=>p.kind==='drawer')){
      const value=observed(snapshot,p,source);
      if(value>1e-6&&p.door){const door=parts.find(q=>q.id===p.door);assert.ok(observed(snapshot,door,source)>=p.needDeg-1e-6,`${sku}/${p.id} 문이 먼저 열려야 함`);}
      if(value>1e-6&&p.parent){const parent=parts.find(q=>q.id===p.parent);assert.ok(observed(snapshot,parent,source)>=p.needFrac-1e-6,`${sku}/${p.id} 바깥 서랍이 먼저 나와야 함`);}
    }
  };
  try{
    driver.setAll(true);
    // viewer.setDoorsOpen은 1.8초 동안 애니메이션을 깨운다. 그 예산 안에 실제 부재가 도착해야 한다.
    for(let i=0;i<36;i++){driver.update(.05);checkSequence();}
    const opened=controller.snapshot();for(const p of parts){near(observed(opened,p,source),p.max,`${sku}/${p.id} 실제 열림`);assert.equal(driver.state()[p.id],p.max);}
    driver.setAll(false);
    for(let i=0;i<36;i++){driver.update(.05);checkSequence();}
    const closed=controller.snapshot();for(const p of parts)near(observed(closed,p,source),0,`${sku}/${p.id} 실제 닫힘`);
    assert.equal(driver.anyOpen(),false);
    assert.deepEqual([loaded.root.position.toArray(),loaded.root.quaternion.toArray(),loaded.root.scale.toArray()],pose,'실제 배치 변환은 유지');
    assert.deepEqual(JSON.parse(fs.readFileSync(new URL(`models/products/rigs/${sku}.json`,WEB),'utf8')),source,'공식 각도·원본 사양 유지');
  }finally{controller.dispose();loaded.root.traverse(node=>{node.geometry?.dispose();});}
});

// 걸어 보기에서 누르기: 실제 모델의 문·서랍 메시를 맞히면 그 부위가 잡혀야 한다 (이름이 어긋나면 늘 모두 열기가 된다)
for(const sku of Object.keys(RIG_MAKERS))test(`실제 ${sku}: 문·서랍마다 그 부위로 잡히는 면이 있다`,async()=>{
  const loaded=await model(sku,readSpec(sku)),parts=rigParts(loaded.spec),controller=RIG_MAKERS[sku](loaded.root,loaded.spec),hit=new Set();
  try{
    loaded.root.traverse(node=>{if(node.isMesh)hit.add(partOf(node,parts));});
    for(const p of parts)assert.ok(hit.has(p.id),`${sku}/${p.id}`);
  }finally{controller.dispose();loaded.root.traverse(node=>{node.geometry?.dispose();});}
});

test('바깥 문을 닫으면 안쪽 매직스페이스도 닫힌 것으로 친다 (다음에 누르면 바로 열린다)',async()=>{
  const sku='S834MEE111',loaded=await model(sku,readSpec(sku)),parts=rigParts(loaded.spec);
  const controller=RIG_MAKERS[sku](loaded.root,loaded.spec),driver=driveRig(controller,parts);
  const [magic,hinge]=Object.entries(loaded.spec.hinges).find(([,h])=>h.parent);
  try{
    driver.set(magic,110);driver.set(hinge.parent,90);driver.set(hinge.parent,0);
    for(let i=0;i<40;i++)driver.update(.05);
    assert.equal(controller.snapshot().doors[magic],0);
    assert.equal(driver.state()[magic],0);assert.equal(driver.anyOpen(),false);
  }finally{controller.dispose();loaded.root.traverse(node=>{node.geometry?.dispose();});}
});
