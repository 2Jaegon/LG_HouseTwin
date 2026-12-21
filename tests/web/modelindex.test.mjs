import test from 'node:test';
import assert from 'node:assert/strict';
import {mergeModelIndex,MODEL_INDEXES} from '../../apps/web/js/modelindex.js';

const main={_note:'x',models:{A:{file:'A-1.glb',layout:'handoff',rig:'rigs/A.json'}}};
const demo={models:{'DEMO-WM-01':{file:'DEMO-WM-01-demo-abc123.glb',layout:'drum',bbox_mm:{w:284,h:487,d:329}}}};

test('demo models are found beside delivered models, with a path from the product model folder',()=>{
  const m=mergeModelIndex(main,demo).models;
  assert.deepEqual(m.A,main.models.A);
  assert.equal(m['DEMO-WM-01'].file,'../demo/DEMO-WM-01-demo-abc123.glb');
  assert.deepEqual(m['DEMO-WM-01'].bbox_mm,{w:284,h:487,d:329});
});
test('a delivered model wins over a demo model with the same name',()=>{
  assert.equal(mergeModelIndex(main,{models:{A:{file:'other.glb'}}}).models.A.file,'A-1.glb');
});
test('a missing or broken demo list leaves the delivered models as they are',()=>{
  for(const bad of [undefined,null,{},{models:null}])assert.deepEqual(mergeModelIndex(main,bad).models,main.models);
  assert.deepEqual(mergeModelIndex(null,demo).models['DEMO-WM-01'].layout,'drum');
});
test('both lists are read: delivered first, demo second',()=>{
  assert.deepEqual(MODEL_INDEXES,['models/products/index.json','models/demo/index.json']);
});
