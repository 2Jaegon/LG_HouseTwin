import test from 'node:test';
import assert from 'node:assert/strict';
import {mountLighting} from '../../apps/web/js/pendant.js';
import {mountLaundryPanel} from '../../apps/web/js/laundrypanel.js';

const host=()=>({innerHTML:'',scrollTop:0,scrollLeft:0,querySelectorAll:()=>[],querySelector:()=>null});
const tick=()=>new Promise(resolve=>setImmediate(resolve));

for(const base of ['', 'https://api.example.test/'])test(`lighting and laundry keep authenticated relative routes with API_BASE=${base||'same origin'}`,async t=>{
  const saved=Object.fromEntries(['window','document','location','localStorage','fetch'].map(k=>[k,Object.getOwnPropertyDescriptor(globalThis,k)]));
  t.after(()=>{for(const [key,descriptor] of Object.entries(saved))descriptor?Object.defineProperty(globalThis,key,descriptor):delete globalThis[key];});
  globalThis.window={LGB_API:base};
  globalThis.document={getElementById:()=>null};
  globalThis.location={hash:'#/c/p?t=share-fixture'};
  globalThis.localStorage={getItem:key=>key==='lgb.auth'?JSON.stringify({token:'auth-fixture',user:{}}):null,setItem(){},removeItem(){}};
  const calls=[],paths=[];
  globalThis.fetch=async(url,options)=>{
    calls.push({url,options});
    const data=url.endsWith('/models')?{models:[]}:url.endsWith('/ceiling')?{base:{mm:null},mounts:{walls:[],supports:[]}}:{candidates:[]};
    return {ok:true,status:200,json:async()=>data};
  };
  // Import a fresh core instance so each case reads its own configured API host.
  const core=await import(new URL(`../../apps/web/js/core.js?panel-api-base=${encodeURIComponent(base)}`,import.meta.url));
  const ctx={pid:'p',api:(path,options)=>{paths.push(path);return core.api(path,options);},getScene:()=>({ceiling_lights:[]})};
  const lighting=mountLighting(host(),ctx);
  const laundry=mountLaundryPanel(host(),ctx,{placement_id:'washer',sku:'W'});
  t.after(()=>{lighting.dispose();laundry.dispose();});
  await lighting.ready;await tick();
  assert.deepEqual([...paths].sort(),['/api/ceiling-lights/models','/api/projects/p/ceiling','/api/projects/p/placements/washer/laundry'].sort());
  const prefix=base.replace(/\/+$/,'');
  for(const path of paths){
    const call=calls.find(c=>c.url===prefix+path);
    assert.ok(call,`configured host is applied exactly once: ${path}`);
    assert.equal(call.options.headers.authorization,'Bearer auth-fixture');
    if(path.startsWith('/api/projects/'))assert.equal(call.options.headers['x-share-token'],'share-fixture');
  }
});
