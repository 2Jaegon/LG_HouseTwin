import test from 'node:test';
import assert from 'node:assert/strict';
import {mountLaundryPanel} from '../../apps/web/js/laundrypanel.js';
class Input{
 constructor(attrs){this.attrs=attrs;this.value=attrs.value;this.listeners=new Map();this.dataset={};for(const [k,v] of Object.entries(attrs))if(k.startsWith('data-'))this.dataset[k.slice(5).replace(/-([a-z])/g,(_,x)=>x.toUpperCase())]=v;}
 addEventListener(type,fn){this.listeners.set(type,fn);}removeEventListener(type){this.listeners.delete(type);}getAttribute(n){return this.attrs[n];}
 fire(value){this.value=String(value);this.listeners.get('input')?.({target:this});}
}
class Motion{
 constructor(){this._html='';this.inputs=[];}
 set innerHTML(s){this._html=s;this.inputs=[...s.matchAll(/<input\b([^>]+)>/g)].map(m=>new Input(Object.fromEntries([...m[1].matchAll(/([\w-]+)="([^"]*)"/g)].map(x=>[x[1],x[2]]))));}get innerHTML(){return this._html;}
 querySelectorAll(s){return s==='[data-laundry-door-input]'?this.inputs:[];}querySelector(){return null;}
}
class Host{
 constructor(){this.motion=new Motion();this.scrollTop=0;this.ownerDocument={activeElement:null};}
 set innerHTML(s){this._html=s;}get innerHTML(){return this._html;}querySelector(s){return s==='[data-laundry-motion]'?this.motion:null;}querySelectorAll(){return [];}contains(){return false;}
}
const tick=()=>new Promise(r=>setImmediate(r));
async function open(t,{sku='FX25GAR',category='washer',doors,ready=true,upper=null}={}){
 const host=new Host(),calls=[],placement={placement_id:'selected',sku},map=new Map([['selected',doors]]);if(upper)map.set(upper.placement_id,upper.doors);let loaded=ready;
 const handle=mountLaundryPanel(host,{pid:'qa',api:async()=>({sku,category,one_body:category==='wash_tower',candidates:[],current_stack:upper}),placements:()=>upper?[placement,upper]:[placement],getDoors:id=>loaded?map.get(id):null,setDoorPart:(id,part,value)=>{calls.push({id,part,value});map.get(id).state[part]=value;return value;}},placement);
 t.after(()=>handle.dispose());await tick();return {host,calls,map,handle,setReady:()=>{loaded=true;}};
}
test('actual rig maximum creates a unit slider; integer50 then0 drives that exact door',async t=>{
 const h=await open(t,{doors:{parts:[{id:'DoorHinge',kind:'door',label:'문',max:137}],state:{DoorHinge:0}}});
 assert.equal(h.host.motion.inputs.length,1,'real UI must expose an individual door input');
 assert.equal(h.host.motion.inputs[0].attrs.max,'137');h.host.motion.inputs[0].fire(50);h.host.motion.inputs[0].fire(0);
 assert.deepEqual(h.calls,[{id:'selected',part:'DoorHinge',value:50},{id:'selected',part:'DoorHinge',value:0}]);
});
test('one-body washer and dryer have two independent controls',async t=>{
 const h=await open(t,{sku:'W2421EEAMR',category:'wash_tower',doors:{parts:[{id:'DoorHingeWasher',kind:'door',label:'세탁부 문',max:115},{id:'DoorHingeDryer',kind:'door',label:'건조부 문',max:120}],state:{DoorHingeWasher:25,DoorHingeDryer:80}}});
 assert.equal(h.host.motion.inputs.length,2);h.host.motion.inputs[0].fire(0);
 assert.deepEqual(h.map.get('selected').state,{DoorHingeWasher:0,DoorHingeDryer:80});
 assert.match(h.host.motion.innerHTML,/시각화 추정/);
});
test('late GLB readiness exposes controls without reloading the panel or changing the project',async t=>{
 const h=await open(t,{ready:false,doors:{parts:[{id:'DoorHinge',kind:'door',label:'문',max:115}],state:{DoorHinge:0}}});
 assert.equal(h.host.motion.inputs.length,0);h.setReady();h.handle.refreshMotion();assert.equal(h.host.motion.inputs.length,1);assert.equal(h.calls.length,0);
});
test('a confirmed stack exposes both existing unit doors without duplicating a product',async t=>{
 const h=await open(t,{doors:{parts:[{id:'DoorHinge',kind:'door',label:'문',max:115}],state:{DoorHinge:0}},upper:{placement_id:'upper',sku:'RD20ENER',stack_on:'selected',stack_review:{can_stack:true},doors:{parts:[{id:'DoorHinge',kind:'door',label:'문',max:120}],state:{DoorHinge:80}}}});
 assert.equal(h.host.motion.inputs.length,2);h.host.motion.inputs[1].fire(120);h.host.motion.inputs[0].fire(50);
 assert.deepEqual(h.calls,[{id:'upper',part:'DoorHinge',value:120},{id:'selected',part:'DoorHinge',value:50}]);assert.equal(h.map.size,2);
});
