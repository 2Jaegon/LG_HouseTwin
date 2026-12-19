// 속성 패널의 문 열어 보기 칸 (apps/web/js/doorpanel.js). 실행: node --test tests/web/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { doorPanelHtml, interferenceText, tapDoors, wireDoorPanel } from "../../apps/web/js/doorpanel.js";
import { driveRig, partOf, rigParts } from "../../apps/web/js/rigs/parts.js";

const spec = (sku) => JSON.parse(fs.readFileSync(new URL(`../../apps/web/models/products/rigs/${sku}.json`, import.meta.url), "utf8"));
const doorsFor = (sku, state = {}) => {
  const parts = rigParts(spec(sku));
  return { open: Object.values(state).some((v) => v > 0), knock: false, parts, state: { ...Object.fromEntries(parts.map((p) => [p.id, 0])), ...state } };
};

test("문 없는 제품(공기청정기 등)에는 아무것도 안 보인다", () => {
  assert.equal(doorPanelHtml({ category: "air_purifier", doors: null }), "");
});

test("문이 있는데 데이터가 없는 모델은 '준비 중'이라고만 하고 버튼은 없다", () => {
  const h = doorPanelHtml({ category: "washer", doors: null });
  assert.match(h, /문 열림 미리보기 준비 중/);
  assert.doesNotMatch(h, /<button/);
});

test("여러 문·서랍도 버튼은 하나: 닫혀 있으면 '모두 열기', 열려 있으면 '모두 닫기'. 공식 최대각 안내는 유지한다", () => {
  const shut = doorPanelHtml({ category: "refrigerator", doors: doorsFor("G646GBB021") });
  assert.equal((shut.match(/<button\b/g)||[]).length,1);
  assert.match(shut, /id="doorToggle"[^>]*aria-pressed="false"[^>]*>모두 열기/);
  const h = doorPanelHtml({ category: "refrigerator", doors: {...doorsFor("G646GBB021", { door_upper_left: 55 }),knock:true} });
  assert.equal((h.match(/<button\b/g)||[]).length,1);
  assert.match(h, /id="doorToggle"[^>]*aria-pressed="true"[^>]*>모두 닫기/);
  assert.doesNotMatch(h, /data-part=|dp-stop|dp-more|<details|노크온|중간|완전 열림/);
  assert.match(h,/공식 최대/);assert.match(h,/110°/);
});

test("공식 근거 없는 식기세척기는 미리보기로 남기며 자동문열림·래크 개별 조작은 숨긴다", () => {
  const h = doorPanelHtml({ category: "dishwasher", doors: doorsFor("DUE6BGE") });
  assert.match(h, /미리보기/);
  assert.equal((h.match(/<button\b/g)||[]).length,1);
  assert.doesNotMatch(h,/data-part=|자동문열림|dp-more|아래 래크/);
});

test("문 간섭: 맞춤장 근사 검사 결과가 있으면 걸린 각도를, 없으면 확인 필요", () => {
  assert.match(interferenceText({ clear: false, hits: [{ label: "측판", fromDeg: 48 }], openDeg: 90, stepDeg: 3 }), /측판.*48°/);
  assert.match(interferenceText({ clear: true, hits: [], openDeg: 90, stepDeg: 3 }), /걸리는 곳 없음/);
  assert.match(interferenceText(null), /확인 필요/);
});

test("문 상태와 판정은 따로라는 안내가 있다", () => {
  const h = doorPanelHtml({ category: "refrigerator", doors: doorsFor("A202S") });
  assert.match(h, /설치 판정은 바뀌지 않아요/);
});

test("v2 가구(generic): 열기·닫기 버튼 하나는 같고, 가전 공식 각도·맞춤장 간섭 문구 대신 가구 안내를 단다", async () => {
  const { f2Parts } = await import("../../apps/web/js/rigs/furniture2.js");
  const parts = f2Parts([{ node: "Door_00", type: "hinge", axis: "Y", closed: 0, open: -Math.PI / 2 }]);
  const doors = { open: false, knock: false, parts, state: { Door_00: 0 } };
  const h = doorPanelHtml({ category: undefined, doors, generic: true });
  assert.equal((h.match(/<button\b/g) || []).length, 1);
  assert.match(h, /id="doorToggle"[^>]*>모두 열기/);
  assert.doesNotMatch(h, /맞춤장|LGE\.COM|공식 최대|문 간섭/);
  assert.match(h, /사진 참고 가구/);
});

test("v2 가구(generic): 다시 그려도 가구 안내를 유지한다", () => {
  const doors = { open: false, knock: false, parts: [], state: {} };
  const box = new Box(), calls = [];
  const viewer = { doorsOf: () => doors, setDoorsOpen: (id, v) => calls.push([id, v]) };
  box.render(doorPanelHtml({ category: undefined, doors, generic: true }));
  wireDoorPanel(box, "pl_1", viewer, { generic: true });
  box.click("doorToggle");
  assert.deepEqual(calls, [["pl_1", true]]);
  assert.match(box.html, /사진 참고 가구/);
  assert.doesNotMatch(box.html, /문 간섭/);
});

test('버튼 하나로 여닫기: 닫힌 문은 모두 열고, 열린 뒤 같은 버튼이 모두 닫기로 바뀌어 전부 닫는다',()=>{
  const parts=rigParts(spec('G646GBB021')),calls=[];
  const controller={setDoor:(id,value)=>{calls.push(['door',id,value]);return value;},setDrawer:(id,value)=>{calls.push(['drawer',id,value]);return value;},update(){}};
  const driver=driveRig(controller,parts);
  const viewer={doorsOf:id=>({parts,state:driver.state(),open:driver.anyOpen(),knock:true}),setDoorsOpen:(id,value)=>{calls.push(['all',id,value]);driver.setAll(value);},setDoorPart(){throw Error('개별 조작 금지');}};
  const box=new Box(),after=[];box.render(doorPanelHtml({category:'refrigerator',doors:viewer.doorsOf('selected')}));
  wireDoorPanel(box,'selected',viewer,{category:'refrigerator',after:()=>after.push(true)});
  box.click('doorToggle');
  assert.deepEqual(calls.find(c=>c[0]==='all'),['all','selected',true]);
  for(const p of parts)assert.equal(driver.state()[p.id],p.max,p.id);
  assert.match(box.html,/id="doorToggle"[^>]*>모두 닫기/);
  box.click('doorToggle');for(const value of Object.values(driver.state()))assert.equal(value,0);
  assert.deepEqual(calls.filter(c=>c[0]==='all').map(c=>c[2]),[true,false]);
  assert.match(box.html,/id="doorToggle"[^>]*>모두 열기/);
  assert.equal(after.length,2);assert.equal(parts.filter(p=>p.kind==='drawer').length,10);
});

test('wire는 없는 패널과 준비 중인 세탁·건조 모델에서 조작하지 않는다',()=>{
  const box=new Box(),viewer={setDoorsOpen(){throw Error('준비 중 모델 조작 금지');}};
  assert.doesNotThrow(()=>wireDoorPanel(box,'p',viewer));
  for(const category of ['washer','dryer','wash_tower','washer_dryer']){
    box.render(doorPanelHtml({category,doors:null}));assert.doesNotThrow(()=>wireDoorPanel(box,'p',viewer,{category}));
    assert.match(box.html,/준비 중/);assert.equal(box.buttons.size,0);
  }
});

class Box {
  html='';buttons=new Map();
  render(html){this.html=html;this.buttons.clear();for(const m of html.matchAll(/<button\b[^>]*id="([^"]+)"[^>]*>/g))this.buttons.set(m[1],{addEventListener(type,fn){this[type]=fn;}});const box=this;this.section={classList:{contains:name=>name==='pending'&&html.includes('door-panel pending')},querySelector:s=>box.buttons.get(s.slice(1))||null,querySelectorAll:()=>[]};Object.defineProperty(this.section,'outerHTML',{set:value=>this.render(value)});}
  querySelector(selector){return selector==='#doorPanel'&&this.html?this.section:null;}
  click(id){const button=this.buttons.get(id);assert.ok(button,id);button.click();}
}

// 지예 12-09: 요소를 눌렀을 때 뜨는 글이 너무 많다 → 본문에는 버튼·판정만, 긴 안내는 마우스를 올리면(title) 보이게
const visible = (h) => h.replace(/<span class="sr">[^<]*<\/span>/g, "").replace(/\stitle="[^"]*"/g, "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
test("문 열어 보기 칸 본문은 짧다: 안내 문장은 title로만", () => {
  const h = doorPanelHtml({ category: "dishwasher", doors: doorsFor("DUE6BGE") });
  assert.doesNotMatch(visible(h), /화면 재현 동작|설치 판정은 바뀌지|공식 개방 치수/);
  assert.ok(visible(h).length <= 40, visible(h));
  const r = doorPanelHtml({ category: "dishwasher", doors: doorsFor("DUE6BGE"), report: { clear: false, hits: [{ label: "스캔한 가구", fromDeg: 51 }], openDeg: 90, stepDeg: 3 } });
  assert.match(visible(r), /스캔한 가구에 51°부터 걸려요/);
  assert.doesNotMatch(visible(r), /근사|간격/);
});

test("문 간섭 풀이는 마우스 없이도(화면 읽기) 닿는다", () => {
  const h = doorPanelHtml({ category: "dishwasher", doors: doorsFor("DUE6BGE") });
  assert.match(h, /<span class="sr">[^<]*공식 개방 치수/);
});

test("3D 위 메뉴 '문 열기'는 팝업 없이 바로 모든 문을 열고, 다시 누르면 닫는다", async () => {
  const { toggleDoorsNow } = await import("../../apps/web/js/doorpanel.js");
  let open = false;
  const calls = [];
  const viewer = { doorsOf: () => ({ ...doorsFor("G646GBB021"), open }), setDoorsOpen: (id, v) => { calls.push([id, v]); open = v; return true; } };
  assert.equal(toggleDoorsNow(viewer, "pl1", "refrigerator"), "");
  assert.deepEqual(calls, [["pl1", true]]);
  toggleDoorsNow(viewer, "pl1", "refrigerator");
  assert.deepEqual(calls[1], ["pl1", false]);
});

test("문 자료가 없는 모델은 안 움직이고 '준비 중' 안내만 돌려준다", async () => {
  const { toggleDoorsNow } = await import("../../apps/web/js/doorpanel.js");
  const viewer = { doorsOf: () => null, setDoorsOpen: () => { throw new Error("불리면 안 됨"); } };
  assert.match(toggleDoorsNow(viewer, "pl1", "washer"), /준비 중/);
  assert.equal(toggleDoorsNow(viewer, "pl1", "air_purifier"), "");
});

// 2026-12-19 지예: 걸어 보기에서 가전을 누르면 문·서랍이 열린다. 누른 문·서랍 하나만 움직이고, 몸통을 누르면 모두 함께.
const node = (name, parent = null) => ({ name, parent });
test("누른 메시에서 위로 올라가 가장 가까운 문·서랍을 찾는다", () => {
  const parts = [{ id: "door_left" }, { id: "door_magic_left" }];
  const left = node("door_left", node("root")), magic = node("door_magic_left", left);
  assert.equal(partOf(node("glass", node("shell", left)), parts), "door_left");
  assert.equal(partOf(node("shelf", magic), parts), "door_magic_left");
  assert.equal(partOf(node("body", node("root")), parts), null);
  assert.equal(partOf(left, undefined), null);
});

const walkViewer = (sku) => {
  const driver = driveRig({ setDoor: (_, v) => v, setDrawer: (_, v) => v, update() {} }, rigParts(spec(sku)));
  return { driver, doorsOf: () => ({ parts: driver.parts, state: driver.state(), open: driver.anyOpen() }),
    setDoorPart: (id, part, v) => driver.set(part, v), setDoorsOpen: (id, v) => driver.setAll(v) };
};
test("걸어 보기: 누른 문만 끝까지 열리고 다시 누르면 닫힌다", () => {
  const v = walkViewer("G646GBB021"), max = v.driver.parts.find((p) => p.id === "door_upper_left").max;
  assert.deepEqual(tapDoors(v, "a", "door_upper_left", "refrigerator"), { used: true, message: "" });
  assert.equal(v.driver.state().door_upper_left, max);
  assert.equal(Object.values(v.driver.state()).filter((x) => x > 0).length, 1);
  tapDoors(v, "a", "door_upper_left", "refrigerator");
  assert.equal(v.driver.anyOpen(), false);
});
test("걸어 보기: 몸통을 누르면 모두 함께 여닫는다", () => {
  const v = walkViewer("G646GBB021");
  tapDoors(v, "a", null, "refrigerator");
  assert.ok(Object.values(v.driver.state()).every((x) => x > 0));
  tapDoors(v, "a", null, "refrigerator");
  assert.equal(v.driver.anyOpen(), false);
});
test("걸어 보기: 문 자료가 없는 모델은 준비 중이라고 알리고, 문 없는 제품은 누르지 않은 셈", () => {
  const v = { doorsOf: () => null };
  const styler = tapDoors(v, "a", null, "styler");
  assert.equal(styler.used, true);
  assert.match(styler.message, /준비 중/);
  assert.deepEqual(tapDoors(v, "a", null, "tv"), { used: false, message: "" });
});
