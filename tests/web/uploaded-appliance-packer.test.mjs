import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const helper = () => import('../../tools/catalog/uploaded_appliance_packer.mjs');
const deps = process.env.LGB_MODEL_IMPORT_DEPS || path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../../model-import-deps');
const optionalTools = {skip: !process.env.LGB_MODEL_IMPORT_DEPS && !fs.existsSync(path.join(deps,'node_modules/@gltf-transform/core/package.json'))
  ? 'optional model-import dependencies not installed' : false};
const fixture = () => {
  const bin=Buffer.alloc(56);
  [-.2,0,0,.2,.4,0,0,.2,.3].forEach((x,i)=>bin.writeFloatLE(x,i*4));
  [0,1,2].forEach((x,i)=>bin.writeUInt16LE(x,36+i*2));
  [0,1,2].forEach((x,i)=>bin.writeFloatLE(x,44+i*4));
  const json={asset:{version:'2.0'},scene:0,scenes:[{nodes:[0]}],
    nodes:[{name:'Mount',translation:[.1,0,.02],children:[1],extras:{keep:'origin'}},{name:'Glass',mesh:0,translation:[0,-.055,0]}],
    meshes:[{primitives:[{attributes:{POSITION:0},indices:1,material:0,extensions:{KHR_materials_variants:{mappings:[{material:1,variants:[0]}]}}}]}],
    materials:[{name:'glass',pbrMetallicRoughness:{baseColorFactor:[.1,.2,.3,1]}},{name:'finish',pbrMetallicRoughness:{baseColorFactor:[.4,.5,.6,1]}}],
    buffers:[{byteLength:56}],bufferViews:[{buffer:0,byteOffset:0,byteLength:36},{buffer:0,byteOffset:36,byteLength:6},{buffer:0,byteOffset:44,byteLength:12}],
    accessors:[{bufferView:0,componentType:5126,count:3,type:'VEC3',min:[-.2,0,0],max:[.2,.4,.3]},
      {bufferView:1,componentType:5123,count:3,type:'SCALAR'},{bufferView:2,componentType:5126,count:3,type:'SCALAR',min:[0],max:[2]}],
    animations:[{name:'motion',samplers:[{input:2,output:0,interpolation:'LINEAR'}],channels:[{sampler:0,target:{node:1,path:'translation'}}]}],
    extensionsUsed:['KHR_materials_variants'],extensions:{KHR_materials_variants:{variants:[{name:'SKU.AKOR'}]}}};
  return {json,bin};
};
function glb(json,bin){const js=Buffer.from(JSON.stringify(json));const j=Buffer.concat([js,Buffer.alloc((-js.length>>>0)%4,32)]);
  const out=Buffer.alloc(28+j.length+bin.length);out.write('glTF');out.writeUInt32LE(2,4);out.writeUInt32LE(out.length,8);
  out.writeUInt32LE(j.length,12);out.write('JSON',16);j.copy(out,20);out.writeUInt32LE(bin.length,20+j.length);out.write('BIN\0',24+j.length);bin.copy(out,28+j.length);return out;}
const temp=t=>{const dir=fs.mkdtempSync(path.join(os.tmpdir(),'appliance-packer-'));t.after(()=>fs.rmSync(dir,{recursive:true,force:true}));return dir;};

test('FILTER packing preserves origin, hierarchy, animation, variants and material values',optionalTools,async()=>{
  const {createTools,packGlb,glbJson}=await helper();const tools=await createTools(deps);const {json,bin}=fixture();
  const raw=glb(json,bin),a=await packGlb(raw,tools),b=await packGlb(raw,tools);
  assert.equal(a.output_sha256,b.output_sha256);assert.equal(a.raw_sha256.length,64);
  const out=glbJson(a.bytes);assert.ok(out.extensionsUsed.includes('EXT_meshopt_compression'));
  assert.deepEqual(out.nodes.map(n=>n.name),['Mount','Glass']);assert.deepEqual(out.nodes[0].translation,[.1,0,.02]);
  assert.deepEqual(out.nodes[1].translation,[0,-.055,0]);assert.deepEqual(out.nodes[0].children,[1]);
  assert.equal(out.animations[0].name,'motion');assert.equal(out.extensions.KHR_materials_variants.variants[0].name,'SKU.AKOR');
  assert.deepEqual(out.materials.map(m=>m.name),['handoff_glass','handoff_finish']);
  assert.deepEqual(out.materials[1].pbrMetallicRoughness.baseColorFactor,[.4,.5,.6,1]);
  assert.ok(Math.abs(a.bbox_mm.y0+55)<.001);assert.ok(Math.abs(a.bbox_mm.cx-100)<.001);
});
test('external resources and unknown extensions are rejected before reading',optionalTools,async()=>{
  const {createTools,packGlb}=await helper();const tools=await createTools(deps);const {json,bin}=fixture();
  json.images=[{uri:'https://example.invalid/tracker.png'}];await assert.rejects(packGlb(glb(json,bin),tools),/external/i);
  delete json.images;json.extensionsUsed.push('UNTRUSTED_script');await assert.rejects(packGlb(glb(json,bin),tools),/extension/i);
});
test('content hashes are filenames and existing different bytes are never overwritten',async t=>{
  const {writeHashedModel,sha256}=await helper();const dir=temp(t),bytes=Buffer.from('model');
  const name=writeHashedModel(dir,'MODEL',bytes);assert.equal(name,`MODEL-${sha256(bytes).slice(0,6)}.glb`);
  assert.equal(writeHashedModel(dir,'MODEL',bytes),name);fs.writeFileSync(path.join(dir,name),'other');
  assert.throws(()=>writeHashedModel(dir,'MODEL',bytes),/collision/i);assert.throws(()=>writeHashedModel(dir,'../bad',bytes),/stem/i);
});
test('thumbnail selection follows the incoming SKU and never selects comparison/other colour',async()=>{
  const {chooseThumbnail}=await helper();const model={incoming_sku:'M1',metadata:{family_id:'F'},images:['qa/compare/M1-oblique-compare.jpg','qa/renders/M2-oblique.png','qa/renders/M1-front.png','qa/renders/M1-oblique.png']};
  assert.equal(chooseThumbnail(model),'qa/renders/M1-oblique.png');model.images=['qa/renders/M2-oblique.png'];assert.equal(chooseThumbnail(model),null);
});
test('thumbnail output is a 360px webp from the uploaded image',optionalTools,async()=>{
  const {createTools,thumbnailBytes}=await helper();const tools=await createTools(deps);
  const image=Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="20" height="40"><rect x="2" y="2" width="16" height="36" fill="#123456"/></svg>');
  const data=await thumbnailBytes(image,tools);const info=await tools.sharp(data).metadata();assert.equal(info.format,'webp');assert.equal(info.width,360);assert.equal(info.height,360);
});
test('archive preserves shared files and byte hashes, and is idempotent',async t=>{
  const {archiveUnusedModels,sha256}=await helper();const root=temp(t),models=path.join(root,'models');fs.mkdirSync(models);
  fs.writeFileSync(path.join(models,'shared.glb'),'shared');fs.writeFileSync(path.join(models,'old.glb'),'original');
  const result=archiveUnusedModels(root,'models','archive/superseded',new Set(['shared.glb']));
  assert.deepEqual(result,[{file:'old.glb',sha256:sha256(Buffer.from('original')),archive_file:'archive/superseded/old.glb'}]);
  assert.equal(fs.readFileSync(path.join(root,result[0].archive_file),'utf8'),'original');assert.ok(fs.existsSync(path.join(models,'shared.glb')));
  assert.deepEqual(archiveUnusedModels(root,'models','archive/superseded',new Set(['shared.glb'])),[]);
});
test('archive path escape, symlinks and pre-existing different archive bytes never remove sources',async t=>{
  const {archiveUnusedModels}=await helper();const root=temp(t);fs.mkdirSync(path.join(root,'models'));fs.mkdirSync(path.join(root,'archive'));
  fs.writeFileSync(path.join(root,'models','old.glb'),'old');fs.writeFileSync(path.join(root,'archive','old.glb'),'different');
  assert.throws(()=>archiveUnusedModels(root,'models','../escape',new Set()),/outside|relative/i);
  assert.throws(()=>archiveUnusedModels(root,'models','archive',new Set()),/collision/i);assert.ok(fs.existsSync(path.join(root,'models','old.glb')));
});
