import test from "node:test";
import assert from "node:assert/strict";
import {layout} from "../../apps/web/js/cabinet.js";

const cfg=(kind="base",profile="shaker",more={})=>({kind,outer_mm:{w:800,h:900,d:600},parts:{side_l:18,side_r:18,back:9,upper_h:200,doors:2,shelves:1,style:"door",toe_kick:80,counter:30,door_profile:profile,...more},finish:{front:"sage_matte",body:"warmwhite_matte",top:"stone_white",handle:"brass"}});

for(const kind of ["base","wall","glass_wall","glass_tall","sink","fridge"]){
 test(kind+": 몰딩 문은 네 테두리와 들어간 불투명 판, 전체18mm",()=>{
  const c=cfg(kind),parts=layout(c).parts;
  const panels=parts.filter(p=>p.door&&p.name.endsWith("_panel"));
  assert.ok(panels.length>0);
  assert.ok(!parts.some(p=>p.role==="glass"||p.role==="frame"));
  for(const panel of panels){const prefix=panel.name.slice(0,-6),rails=parts.filter(p=>p.name.startsWith(prefix+"_frame_"));assert.equal(rails.length,4);assert.equal(panel.box[5]-panel.box[2],6);for(const p of rails){assert.equal(p.role,"front");assert.equal(p.box[5]-p.box[2],18);}}
 });
}
test("기존 유리는 금속 프레임과 투명판, open은 문 없는 상태를 유지",()=>{
 const glass=layout(cfg("glass_wall","flat")).parts;
 assert.equal(glass.filter(p=>p.role==="glass").length,2);
 assert.equal(glass.filter(p=>p.role==="frame").length,8);
 const open=layout(cfg("base","flat",{style:"open"})).parts;
 assert.ok(!open.some(p=>p.door));
});
test("작은 문도 중앙판과 테두리가 양의 크기를 가진다",()=>{
 const c=cfg("wall");c.outer_mm={w:160,h:100,d:350};c.parts.doors=2;
 const fronts=layout(c).parts.filter(p=>p.door&&p.role==="front");assert.ok(fronts.length);
 for(const p of fronts)for(let axis=0;axis<3;axis++)assert.ok(p.box[axis+3]>p.box[axis],p.name);
});
