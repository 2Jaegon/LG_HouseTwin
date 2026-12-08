import test from 'node:test';
import assert from 'node:assert/strict';
import * as laundry from '../../apps/web/js/laundrypanel.js';
globalThis.document={getElementById:()=>null};globalThis.window={};
const {shownVerdict}=await import('../../apps/web/js/core.js');
const {fitCardHtml}=await import('../../apps/web/js/guide.js');
const site={code:'laundry_site_unknown',verdict:'conditional',label:'급수·배수·전원 및 바닥 현장 확인 필요',source:{status:'check',field_installation_approved:false}};
test('a shared laundry unknown reason stays conditional and is visible in the generic installation card',()=>{
 const p={sku:'FG24EN',verdict:'conditional',reasons:[site]};assert.equal(shownVerdict(p.verdict,p.reasons),'conditional');
 const html=fitCardHtml(p);assert.doesNotMatch(html,/설치 가능합니다/);assert.match(html,/현장 확인/);assert.match(html,/급수·배수·전원/);
});
test('intermediate manual angle is open even when generic open=false; original other appliance behavior is preserved',()=>{
 assert.equal(typeof laundry.hasLaundryOpenDoor,'function');
 assert.equal(laundry.hasLaundryOpenDoor({sku:'FG24EN',laundry_door_state:{DoorHinge:50}},{open:false,state:{DoorHinge:50}}),true);
 assert.equal(laundry.hasLaundryOpenDoor({sku:'FG24EN',laundry_door_state:{DoorHinge:0}},{open:false,state:{DoorHinge:0}}),false);
 assert.equal(laundry.hasLaundryOpenDoor({sku:'DUBJ4EL',laundry_door_state:{DoorHinge:50}},{open:true}),false);
});
test('motion bounds are display-only and cannot become closed-size mismatch or physical collision approval',()=>{
 assert.equal(typeof laundry.laundryOpenBoundsHtml,'function');
 const html=laundry.laundryOpenBoundsHtml({w:1.1002,h:.99,d:1.189});assert.match(html,/1,100/);assert.match(html,/현재 문 열림 표시 범위/);assert.match(html,/시각화/);assert.doesNotMatch(html,/warn|치수.*달라|설치 적합/);
});
