import test from "node:test";
import assert from "node:assert/strict";
import {layout} from "../../apps/web/js/cabinet.js";

const rear = [
  {name:"rear_grille",role:"body",box:[-400,80,-368,400,104,-350],removable:true},
  {name:"rear_counter",role:"top",box:[-400,880,-368,400,910,-300],removable:true},
];
const cab = {kind:"sink",outer_mm:{w:800,h:910,d:600},parts:{island:true,counter:30,toe_kick:80},
  asm:{counter:true},rear_finish:{state:"check",parts:rear,installation_verified:false}};
test("분리형 후면 마감과 상판 strip은 공통 부재대로 그리고 실제 문짝으로 만들지 않는다",()=>{
  const parts = layout(cab).parts.filter(p=>p.rear_finish);
  assert.deepEqual(parts.map(({rear_finish,...p})=>p),rear);
  assert.ok(parts.every(p=>!p.door));
  assert.deepEqual(cab.outer_mm,{w:800,h:910,d:600});
});
test("후면 마감 빈 배열은 옛 가림판이나 문짝으로 채우지 않는다",()=>{
  assert.deepEqual(layout({...cab,rear_finish:{state:"check",parts:[]}}).parts.filter(p=>p.rear_finish),[]);
});
