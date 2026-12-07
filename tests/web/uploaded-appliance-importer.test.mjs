import test from 'node:test';
import assert from 'node:assert/strict';
const helper=()=>import('../../tools/catalog/import_uploaded_appliances.mjs');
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
