import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL,fileURLToPath} from 'node:url';
const helper=()=>import('../../tools/catalog/import_uploaded_appliances.mjs');
const deps=process.env.LGB_MODEL_IMPORT_DEPS || path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../../model-import-deps');
const optionalTools={skip:!process.env.LGB_MODEL_IMPORT_DEPS&&!fs.existsSync(path.join(deps,'node_modules/@gltf-transform/core/package.json'))
  ? 'optional model-import dependencies not installed' : false};
const plan=()=>({archives:[{name:'batch.zip',sha256:'a'.repeat(64)}],baseline:{},
  glbs:{G:{archive:'batch.zip',pack:'family.zip',file:'web/model.glb',source_sha256:'b'.repeat(64),variants:['INCOMING.AKOR'],bbox_mm:{w:100,h:200,d:300,y0:0,cx:0,cz:0}}},
  models:[{sku:'CANONICAL',incoming_sku:'INCOMING',archive:'batch.zip',pack:'family.zip',source_key:'G',index:{file:'model.glb',variant:'INCOMING.AKOR',bbox_mm:{w:100,h:200,d:300}},images:[]}]});
test('canonical app SKU and incoming variant are distinct but exact bindings',async()=>{const {validatePlan}=await helper();assert.doesNotThrow(()=>validatePlan(plan()));});
test('duplicate canonical keys or unverified variant/source/companion are rejected',async()=>{
  const {validatePlan}=await helper();let p=plan();p.models.push({...p.models[0]});assert.throws(()=>validatePlan(p),/duplicate/i);
  p=plan();p.models[0].index.variant='OTHER';assert.throws(()=>validatePlan(p),/variant/i);
  p=plan();p.models[0].companion_source_key='missing';assert.throws(()=>validatePlan(p),/source/i);
  p=plan();p.glbs.G.source_sha256='bad';assert.throws(()=>validatePlan(p),/hash/i);
});
test('plan path traversal and hidden extra files cannot reach assets',async()=>{
  const {validatePlan}=await helper();let p=plan();p.models[0].sku='../overwrite';assert.throws(()=>validatePlan(p),/SKU/i);
  p=plan();p.glbs.G.file='../secret.glb';assert.throws(()=>validatePlan(p),/path/i);
  p=plan();p.glbs.EXTRA={...p.glbs.G};assert.throws(()=>validatePlan(p),/unused/i);
});
test('dry-run leaves public assets unchanged, apply preserves shared binaries and archives originals',optionalTools,async t=>{
  const {importPlan}=await helper();const {createTools,sha256}=await import('../../tools/catalog/uploaded_appliance_packer.mjs');
  const tools=await createTools(deps);
  const req=createRequire(path.join(deps,'package.json')),{Document}=await import(pathToFileURL(req.resolve('@gltf-transform/core')).href);
  const doc=new Document(),buffer=doc.createBuffer(),pos=doc.createAccessor().setType('VEC3').setArray(new Float32Array([0,0,0,.1,.2,0,0,0,.3])).setBuffer(buffer);
  const prim=doc.createPrimitive().setAttribute('POSITION',pos),mesh=doc.createMesh('Body').addPrimitive(prim);
  doc.createScene('Scene').addChild(doc.createNode('Product').setMesh(mesh));const raw=Buffer.from(await tools.io.writeBinary(doc));
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'appliance-import-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const models=path.join(root,'apps/web/models/products'),images=path.join(root,'apps/web/img/products'),inputs=path.join(root,'inputs'),stage=path.join(root,'stage');
  for(const d of [models,images,inputs,path.join(root,'data/catalog')])fs.mkdirSync(d,{recursive:true});
  const save=(file,data)=>fs.writeFileSync(file,JSON.stringify(data));
  save(path.join(models,'index.json'),{models:{KEEP:{file:'shared.glb'},CANONICAL:{file:'old.glb'}}});
  save(path.join(models,'handoff.json'),{models:{KEEP:{datum:'floor_center'}}});save(path.join(models,'companions.json'),{models:{KEEP:{file:'faucet.glb'}}});
  save(path.join(root,'data/catalog/products.json'),{products:[]});
  fs.writeFileSync(path.join(models,'old.glb'),'old');fs.writeFileSync(path.join(models,'shared.glb'),'shared');fs.writeFileSync(path.join(models,'faucet.glb'),'faucet');
  fs.writeFileSync(path.join(inputs,'raw.glb'),raw);fs.writeFileSync(path.join(inputs,'thumb.png'),Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10" fill="red"/></svg>'));
  const p=plan();delete p.models[0].index.variant;p.glbs.G.variants=[];p.glbs.G.source_sha256=sha256(raw);p.glbs.G.bbox_mm={w:100,h:200,d:300,y0:0,cx:50,cz:150};
  p.models[0].images=['qa/INCOMING-front.png'];p.baseline.old_models={'old.glb':sha256(Buffer.from('old'))};
  p.models[0].metadata={official_spec:{body_mm:{w:80,h:200,d:300}},official_url:'https://www.lge.co.kr/product/test',checked_at:'2026-12-07'};
  save(path.join(inputs,'inputs.json'),{glbs:{G:'raw.glb'},images:{'batch.zip::family.zip::qa/INCOMING-front.png':'thumb.png'}});
  const before=fs.readFileSync(path.join(models,'index.json'));
  await importPlan({plan:p,inputsDir:inputs,repo:root,deps,stage});assert.deepEqual(fs.readFileSync(path.join(models,'index.json')),before);assert.ok(fs.existsSync(path.join(models,'old.glb')));
  const result=await importPlan({plan:p,inputsDir:inputs,repo:root,deps,stage,apply:true});
  assert.equal(result.models[0].app_sku,'CANONICAL');assert.equal(result.models[0].incoming_sku,'INCOMING');assert.equal(result.files.length,1);
  assert.equal(fs.readFileSync(path.join(models,'shared.glb'),'utf8'),'shared');assert.equal(fs.readFileSync(path.join(models,'faucet.glb'),'utf8'),'faucet');
  assert.equal(result.archived_models[0].sha256,sha256(Buffer.from('old')));assert.equal(fs.readFileSync(path.join(root,result.archived_models[0].archive_file),'utf8'),'old');
  assert.ok(fs.existsSync(path.join(images,'CANONICAL.webp')));assert.ok(!fs.existsSync(path.join(images,'INCOMING.webp')));
  const info=JSON.parse(fs.readFileSync(path.join(models,'handoff.json'),'utf8')).models.CANONICAL;
  assert.equal(info.model_review.state,'check');assert.equal(info.model_review.delta_mm.w,20);
  assert.equal(info.model_review.official_dims_mm.w,80);assert.equal(info.model_review.model_bbox_mm.w,100);
  assert.equal(result.budget.previous_active_bytes,15);
  assert.equal(result.budget.archived_bytes,3);
  assert.equal(result.budget.active_bytes,fs.readdirSync(models).filter(f=>f.endsWith('.glb')).reduce((n,f)=>n+fs.statSync(path.join(models,f)).size,0));
});
