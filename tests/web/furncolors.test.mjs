// 가구 색: 가구마다 칠할 부분과 고를 수 있는 색
import test from "node:test";
import assert from "node:assert/strict";
import { paintParts, coloursFor } from "../../apps/web/js/furncolors.js";

test("소파는 천을, 수납장은 문짝을, 식탁은 나무를 칠한다", () => {
  assert.deepEqual(paintParts("sofa"), ["fabric"]);
  assert.deepEqual(paintParts("basecab"), ["white"]);
  assert.deepEqual(paintParts("table"), ["top"]);
});

test("칠할 데가 없는 것은 색을 고르지 않는다", () => {
  assert.deepEqual(paintParts("없는 것"), []);
  assert.deepEqual(coloursFor("없는 것"), []);
});

test("재질에 맞는 색만 보여 준다: 천은 천 색, 나무는 나무 색", () => {
  const fabric = coloursFor("sofa").map((c) => c.name), wood = coloursFor("table").map((c) => c.name);
  assert.ok(fabric.includes("세이지 그린") && !fabric.includes("월넛"));
  assert.ok(wood.includes("월넛") && !wood.includes("세이지 그린"));
  for (const c of [...coloursFor("sofa"), ...coloursFor("table"), ...coloursFor("basecab")]) assert.match(c.hex, /^#[0-9A-F]{6}$/);
});

test("색 이름은 한 팔레트 안에서 겹치지 않는다", () => {
  for (const m of ["sofa", "table", "basecab", "wall"]) {
    const names = coloursFor(m).map((c) => c.name);
    assert.equal(new Set(names).size, names.length);
    assert.ok(names.length >= 6 && names.length <= 10, `${m}: ${names.length}`);
  }
});

test("붙어 있는 하부장 한 줄은 색을 같이 바꾼다. 떨어진 장이나 다른 가구는 그대로", async () => {
  const { runOf } = await import("../../apps/web/js/furncolors.js");
  const cab = (id, x, h = 0.9) => ({ object_id: id, category: "storage", position: [x, h / 2, 0.3], bbox_m: { w: 0.6, h, d: 0.6 } });
  const objects = [cab("a", 0.3), cab("b", 0.9), cab("c", 1.5), cab("far", 4.0), cab("tall", 2.1, 2.0),
    { object_id: "sofa", category: "sofa", position: [2.1, 0.4, 0.3], bbox_m: { w: 0.6, h: 0.8, d: 0.6 } }];
  assert.deepEqual(runOf(objects, "b").sort(), ["a", "b", "c"]);
  assert.deepEqual(runOf(objects, "far"), ["far"]);
  assert.deepEqual(runOf(objects, "none"), []);
});

test("의자·탁자처럼 따로 쓰는 가구는 붙어 있어도 고른 하나만 바꾼다", async () => {
  const { runOf } = await import("../../apps/web/js/furncolors.js");
  const chair = (id, x) => ({ object_id: id, category: "chair", position: [x, 0.4, 0.3], bbox_m: { w: 0.45, h: 0.8, d: 0.45 } });
  const table = (id, x) => ({ object_id: id, category: "table", position: [x, 0.37, 2], bbox_m: { w: 1.2, h: 0.74, d: 0.6 } });
  assert.deepEqual(runOf([chair("c1", 0.3), chair("c2", 0.78)], "c1"), ["c1"]);
  assert.deepEqual(runOf([table("t1", 0.6), table("t2", 1.8)], "t2"), ["t2"]);
});

test("가구마다 부위별로 색을 바꾼다: 의자는 방석·등받이·다리, 침대는 헤드부터", async () => {
  const { partsOf, partOfMaterial, partColours } = await import("../../apps/web/js/furncolors.js");
  assert.deepEqual(partsOf("chair").map((q) => q.label), ["방석", "등받이", "다리"]);
  assert.equal(partsOf("bed")[0].label, "헤드");
  assert.deepEqual(partsOf("basecab").map((q) => q.key), ["door", "top"]);
  assert.equal(partOfMaterial("chair", "back").key, "back");   // 등받이를 누르면 등받이 색
  assert.equal(partOfMaterial("bed", "head").key, "head");
  assert.equal(partOfMaterial("chair", "없는 재질"), null);
  // 예전에 고른 색(hex)은 맨 앞 부위, 나머지는 part_colors
  assert.deepEqual(partColours("table", "#7A5638", { leg: "#2A2A2B", nope: "#000000" }), { top: "#7A5638", leg: "#2A2A2B" });
  assert.deepEqual(partColours("없는 것", "#7A5638", {}), {});
  // 장 상판 색은 top_hex 자리에서 읽는다
  assert.equal(partsOf("islandtable").find((q) => q.key === "top").field, "top_hex");
  assert.deepEqual(partColours("basecab", null, { top: "#000000" }, "#3A3B3D"), { top: "#3A3B3D" });
});

test("부위마다 색은 6~10가지, 이름은 겹치지 않고, 부위 이름은 서버가 받는 꼴", async () => {
  const { partsOf } = await import("../../apps/web/js/furncolors.js");
  for (const m of ["sofa", "chair", "bed", "table", "coffee", "desk", "shelf", "tvstand", "dresser", "storage", "wardrobe", "tallcab", "basecab", "sink", "island", "door", "window", "glassdoor"]) {
    const keys = partsOf(m).map((q) => q.key);
    assert.ok(keys.length >= 1 && new Set(keys).size === keys.length, m);
    for (const q of partsOf(m)) {
      assert.match(q.key, /^[a-z_]{1,20}$/);
      const names = q.colours.map((c) => c.name);
      assert.equal(new Set(names).size, names.length, `${m}.${q.key}`);
      assert.ok(names.length >= 4 && names.length <= 10, `${m}.${q.key}: ${names.length}`);
      for (const c of q.colours) assert.match(c.hex, /^#[0-9A-F]{6}$/);
    }
  }
});

test("스캔 수납장 모양: 천장까지 닿으면 키큰장(민문), 벽에 걸렸으면 상부장(민문), 허리 높이면 하부장, 그 밖은 가운데 칸 있는 수납장", async () => {
  const { lookOf } = await import("../../apps/web/js/furncolors.js");
  const ceiling = 2.313;
  assert.equal(lookOf("storage", 0.89), "basecab");
  assert.equal(lookOf("storage", 2.0, { base: 0, ceiling, width: 1.29 }), "storage");       // 천장에 안 닿는 거실 장
  assert.equal(lookOf("storage", 2.312, { base: 0, ceiling, width: 0.55 }), "tallcab");     // 좁은 키큰장: 한 칸
  assert.equal(lookOf("storage", 2.312, { base: 0, ceiling, width: 1.54 }), "wardrobe");    // 넓은 키큰장: 문 두 짝
  assert.equal(lookOf("storage", 0.855, { base: 1.52, ceiling, width: 2.25 }), "wardrobe"); // 벽에 건 상부장: 상판·걸레받이 없는 민문
  assert.equal(lookOf("storage", 2.312, { base: 0, width: 0.55 }), "storage");              // 천장 높이를 모르면 그대로
  assert.equal(lookOf("chair", 2.312, { base: 0, ceiling, width: 0.5 }), "chair");
});

test("욕실 개수대는 세면대 모양(basin)으로 그리고, 하부장 문·수전 색을 고를 수 있다", async () => {
  const { objectLooks, partsOf, lookOfObject } = await import("../../apps/web/js/furncolors.js");
  const sink = (id) => ({ object_id: id, category: "sink", position: [0, 0.45, 0], bbox_m: { w: 0.6, h: 0.85, d: 0.45 } });
  const objs = [sink("s1"), sink("s2"), { object_id: "c1", category: "chair", position: [0, 0.4, 0], bbox_m: { w: 0.5, h: 0.8, d: 0.5 } }];
  assert.deepEqual(objectLooks(objs, ["s1"]), { s1: "basin", s2: "sink" });
  assert.equal(lookOfObject(objs[0], 2.3, ["s1"]), "basin");
  assert.equal(lookOfObject(objs[1], 2.3, ["s1"]), "sink");
  assert.deepEqual(partsOf("basin").map((p) => p.key), ["door", "faucet"]);
});

test('도면 붙박이장은 낮거나 천장에 닿아도 실제 부재와 같은 문·안쪽 칸 색상을 쓴다', async()=>{
  const {lookOfObject,objectLooks,partsOf,runOf}=await import('../../apps/web/js/furncolors.js');
  for(const h of [.95,2.4]){
    const o={object_id:'builtin',category:'storage',position:[0,h/2,0],bbox_m:{w:1.2,h,d:.6},plan_builtin:{source_id:'a'}};
    const normal={...o,object_id:'normal',plan_builtin:null,position:[1.2,h/2,0]};
    assert.equal(lookOfObject(o,2.4),'storage');
    assert.deepEqual(objectLooks([o,normal]),{builtin:'storage'});
    assert.deepEqual(partsOf(lookOfObject(o,2.4)).map(p=>p.key),['door','niche']);
    assert.deepEqual(runOf([o,normal],'builtin',2.4),['builtin']);
    assert.deepEqual(runOf([normal,o],'normal',2.4),['normal']);
  }
});

test("룸스캔이 맞붙었다고 한 하부장 묶음만 상판을 이음매 없이 한 장으로 그린다", async () => {
  const { sharesTop } = await import("../../apps/web/js/furncolors.js");
  assert.equal(sharesTop({ band: "lower", group: 0 }, "basecab"), true);
  assert.equal(sharesTop({ band: "upper", group: 1 }, "tallcab"), false);
  assert.equal(sharesTop({ band: "lower", group: 0 }, "sink"), false); // 개수대 상판은 구멍 난 네 조각 그대로
  assert.equal(sharesTop(undefined, "basecab"), false);
});

test("바닥에 놓인 작은 수납장·의자·테이블(가로·깊이·높이 모두 60 cm 이하)은 가구 모델 없이 스캔 상자 그대로(box) 그린다", async () => {
  const { lookOf, lookOfObject, partsOf } = await import("../../apps/web/js/furncolors.js");
  const at = (width, depth, base = 0) => ({ base, width, depth, ceiling: 2.4 });
  assert.equal(lookOf("storage", 0.546, at(0.421, 0.453)), "box"); // 실제 스캔: 수납장으로 잡힌 상자
  assert.equal(lookOf("chair", 0.502, at(0.456, 0.432)), "box");   // 실제 스캔: 의자로 잡힌 상자
  assert.equal(lookOf("table", 0.4, at(0.5, 0.5)), "box");
  assert.equal(lookOf("storage", 0.6, at(0.6, 0.6)), "box");       // 딱 60 cm까지
  // 하나라도 60 cm를 넘으면 지금처럼 가구 모델
  assert.equal(lookOf("storage", 0.85, at(0.6, 0.58)), "basecab"); // 주방 하부장
  assert.equal(lookOf("storage", 0.5, at(0.9, 0.4)), "basecab");   // 낮고 넓은 장
  assert.equal(lookOf("storage", 0.5, at(0.4, 0.61)), "basecab");
  assert.equal(lookOf("chair", 0.85, at(0.45, 0.45)), "chair");
  // 벽에 걸린 작은 장은 상자가 아니다
  assert.equal(lookOf("storage", 0.5, at(0.5, 0.35, 1.5)), "tallcab");
  // 다른 종류는 작아도 그대로
  assert.equal(lookOf("sofa", 0.5, at(0.5, 0.5)), "sofa");
  assert.equal(lookOf("washer_dryer", 0.5, at(0.5, 0.5)), "washer_dryer");
  // 가로·깊이를 모르면 판단하지 않는다 (예전 호출 그대로)
  assert.equal(lookOf("storage", 0.5), "basecab");
  assert.equal(lookOf("chair", 0.5, { base: 0, width: 0.45 }), "chair");
  // room.json 물체로도 같다. 도면 붙박이장은 작아도 장이다
  const o = { object_id: "o1", category: "storage", bbox_m: { w: 0.421, h: 0.546, d: 0.453 }, position: [0, 0.273, 0] };
  assert.equal(lookOfObject(o, 2.4), "box");
  assert.equal(lookOfObject({ ...o, plan_builtin: { door_count: 2 } }, 2.4), "storage");
  assert.deepEqual(partsOf("box"), []); // 칠할 부품이 없어 색 고르기는 안 뜬다
});

test("2D 평면도에서 상자는 가구 기호 없이 사각형으로 그린다", async () => {
  const { isScanBox } = await import("../../apps/web/js/furncolors.js");
  assert.equal(isScanBox({ category: "storage", bbox_m: { w: 0.421, h: 0.546, d: 0.453 }, position: [0, 0.273, 0] }), true);
  assert.equal(isScanBox({ category: "storage", bbox_m: { w: 0.6, h: 0.85, d: 0.58 }, position: [0, 0.425, 0] }), false);
  assert.equal(isScanBox({ category: "storage", bbox_m: { w: 0.5, h: 0.5, d: 0.35 }, position: [0, 1.75, 0] }), false); // 벽에 걸림
  assert.equal(isScanBox({ category: "storage", bbox_m: { w: 0.4, h: 0.4, d: 0.4 }, position: [0, 0.2, 0], plan_builtin: {} }), false);
});
