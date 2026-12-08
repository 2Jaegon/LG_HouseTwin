import test from 'node:test';
import assert from 'node:assert/strict';
import {layout} from '../../apps/web/js/cabinet.js';
const cab=(h=600)=>({kind:'wall',outer_mm:{w:600,h,d:370},parts:{style:'niche',side_l:18,side_r:18,back:9,niche_h:180,niche_dividers:1,doors:1,shelves:1},finish:{handle:'push'}});
test('상부장 하단은 실제 열린 칸이고 위쪽에만 문짝과 수납 선반이 있다',()=>{
  const before=cab(),p=layout(before);assert.deepEqual(p.cavity,[-282,18,-176,282,198,167]);
  assert.equal(p.parts.find(p=>p.name==='niche_separator').box[1],198);
  assert.equal(p.parts.find(p=>p.name==='niche_divider1').box[3]-p.parts.find(p=>p.name==='niche_divider1').box[0],18);
  assert.ok(p.parts.filter(p=>p.door).every(p=>p.box[1]>=216));assert.ok(!p.parts.some(p=>p.role==='handle'));
});
test('높이를 바꿔도 니치와 상부 문짝이 본체 안에 있으며 천장 마감은 별도 보존된다',()=>{
  for(const h of [400,600,840]){const c=cab(h);c.ceiling_finish={parts:[{name:'cap',role:'front',box:[-300,h,167,300,h+120,185]}]};
    const p=layout(c);assert.equal(p.parts.filter(p=>p.name==='niche_separator').length,1);
    assert.ok(p.parts.filter(p=>!p.ceiling_finish).every(p=>p.box[1]>=0&&p.box[4]<=h));
    assert.deepEqual(p.parts.find(p=>p.ceiling_finish).box,[-300,h,167,300,h+120,185]);}
});
