// 벽 개구부 문 판정 (apps/web/js/doorfit.js). 실행: node --test tests/web/*.test.mjs
// 기대값은 손으로 계산한 값이다: 벽 W1 (0,0)→(6,0) 두께 0.15, 오른쪽 면(+z)에 단다 → 문 틀 원점 = (개구부 가운데 x, 0.075).
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { evaluate, spaceText, pose, doorShapes, frameOf, toLocal } from "../../apps/web/js/doorfit.js";

const CAT = JSON.parse(fs.readFileSync(new URL("../../data/doors/doors.json", import.meta.url), "utf8"));
const M = (id) => CAT.models.find((m) => m.id === id);
const wall = (id, start, end, t = 0.15) => ({ wall_id: id, start, end, thickness_m: t, scanned: { length_m: Math.hypot(end[0] - start[0], end[1] - start[1]), height_m: 2.6 } });
const door = (id, offset, width, height, wid = "W1") => ({ opening_id: id, type: "door", wall_id: wid, offset_m: offset, width_m: width, height_m: height, sill_m: 0 });
const box = (id, cx, cz, w, d, h, { yaw = Math.PI / 2, base = 0 } = {}) => ({ placement_id: id, sku: "decor:test", label: id, center_xz: [cx, cz], yaw_rad: yaw, size_m: [w, h, d], base_m: base });
const slide = (opening_id, extra = {}) => ({ door_id: "D01", opening_id, face: "right", operation: "wall_slide", open_to: "end", ...extra });
const room = (walls, openings) => ({ walls, openings, objects: [] });
const R1 = room([wall("W1", [0, 0], [6, 0])], [door("O1", 2.0, 0.93, 2.2)]);

test("① 벽면형 정상 개방: 막는 것 없으면 모델링 이동거리 980 mm 끝까지, 통과 폭 = 개구부 930 mm", () => {
  const r = evaluate(M("D01"), slide("O1"), R1);
  assert.equal(r.status, "full");
  assert.equal(r.limit, 980);
  assert.equal(r.design, 980);
  assert.equal(r.clear, 930);
  assert.equal(r.clearAt(490), 440); // 중간: 490 − 겹침 50
  assert.equal(r.clearAt(0), 0);
  assert.equal(r.F.mirror, false);
  assert.match(spaceText(r), /끝까지 열림 · 통과 폭 930 mm/);
  assert.ok(r.notes.some((n) => n.includes("천장·보 데이터 없음")));
});

test("② 옆 수납장 때문에 중간에서 멈춘다: 통과하지 않고 320 mm, 통과 폭 270 mm, 걸린 곳을 알려 준다", () => {
  const r = evaluate(M("D01"), slide("O1"), R1, { placements: [box("수납장", 3.6, 0.375, 0.6, 0.6, 0.9)] });
  assert.equal(r.status, "partial");
  assert.equal(r.limit, 320);
  assert.equal(r.clear, 270);
  assert.equal(r.hit.part, "Leaf_Body");
  assert.equal(r.hit.label, "수납장");
  assert.match(spaceText(r), /문짝이 수납장에 걸려 320 mm에서 멈춰요.*완전 개방 아님/);
});

test("중간 경로의 작은 장애물(10×10 cm)도 거기서 멈춘다", () => {
  const r = evaluate(M("D01"), slide("O1"), R1, { placements: [box("화분", 3.5, 0.135, 0.1, 0.1, 0.3, { yaw: 0 })] });
  assert.equal(r.limit, 470);
  assert.equal(r.hit.label, "화분");
});

test("벽 끝: 레일을 걸 벽면이 모자라면 거기까지 (레일 끝 = 문짝 앞끝 + 50 mm)", () => {
  const r = evaluate(M("D01"), slide("O1"), room([wall("W1", [0, 0], [3.5, 0])], [door("O1", 2.0, 0.93, 2.2)]));
  assert.equal(r.limit, 470);
  assert.equal(r.hit.kind, "wall_end");
  assert.equal(r.hit.part, "rail");
});

test("같은 줄로 이어진 벽은 레일 고정면으로 잇는다", () => {
  const r = evaluate(M("D01"), slide("O1"), room([wall("W1", [0, 0], [3.5, 0]), wall("W1b", [3.5, 0], [7, 0])], [door("O1", 2.0, 0.93, 2.2)]));
  assert.equal(r.status, "full");
});

test('철거한 연장 벽을 레일 고정면으로 사용하지 않는다',()=>{
  const R=room([wall('W1',[0,0],[3.5,0]),wall('W1b',[3.5,0],[7,0])],[door('O1',2,.93,2.2)]);
  assert.equal(evaluate(M('D01'),slide('O1'),R,{hidden:['W1b']}).limit,470);
});
test('스캔에 있는 보도 레일의 중간 경로를 막는다',()=>{
  const R={...R1,beams:[{beam_id:'beam1',start:[3.4,-.2],end:[3.4,1],thickness_m:.2,bottom_m:2.26,top_m:2.6}]};
  const r=evaluate(M('D01'),slide('O1'),R);
  assert.equal(r.hit?.kind,'beam');assert.equal(r.limit,270);
});

test("안쪽 코너: 직각 벽에 레일 끝이 먼저 닿는다 (495 mm)", () => {
  const r = evaluate(M("D01"), slide("O1"), room([wall("W1", [0, 0], [6, 0]), wall("W2", [3.6, 0], [3.6, 3])], [door("O1", 2.0, 0.93, 2.2)]));
  assert.equal(r.limit, 495);
  assert.equal(r.hit.part, "rail");
  assert.equal(r.hit.kind, "wall");
  assert.equal(r.clear, 445);
});

test("상부 레일 높이에만 있는 것(문짝 윗면보다 위)은 레일·행거만 걸린다", () => {
  const r = evaluate(M("D01"), slide("O1"), R1, { placements: [box("상부장", 3.3, 0.225, 0.4, 0.3, 0.3, { base: 2.25 })] });
  assert.equal(r.hit.part, "rail");
  assert.equal(r.limit, 70);
});

test("천장이 레일보다 낮으면 처음부터 열 수 없다 (확인한 천장 높이)", () => {
  const r = evaluate(M("D01"), slide("O1"), R1, { ceiling: { height_m: 2.27 } });
  assert.equal(r.status, "blocked");
  assert.equal(r.hit.kind, "ceiling");
});

test("보: 레일 위치를 지나는 보 아래면이 레일보다 낮으면 보에서 멈춘다", () => {
  const beam = { id: "b1", kind: "beam", label: "보", polygon_m: [[3.4, -0.2], [3.7, -0.2], [3.7, 1], [3.4, 1]], height_m: 2.26 };
  const r = evaluate(M("D01"), slide("O1"), R1, { ceiling: { height_m: 2.6, zones: [beam] } });
  assert.equal(r.hit.label, "보");
  assert.equal(r.limit, Math.floor((3.4 - 2.465 - 0.565) * 1000 + 1e-6));
});

test("⑤ 반대 방향: 거울로 뒤집고 반대쪽 장애물에 걸린다", () => {
  const scene = { placements: [box("끝쪽 장", 3.6, 0.375, 0.6, 0.6, 0.9), box("시작쪽 장", 1.2, 0.375, 0.6, 0.6, 0.9)] };
  const toEnd = evaluate(M("D01"), slide("O1"), R1, scene), toStart = evaluate(M("D01"), slide("O1", { open_to: "start" }), R1, scene);
  assert.equal(toEnd.hit.label, "끝쪽 장");
  assert.equal(toStart.F.mirror, true);
  assert.equal(toStart.hit.label, "시작쪽 장");
  assert.equal(toStart.limit, 450);
  // 3D: 거울이면 루트 scale.x = -1, 문짝은 모델 +x로 (state mm)
  const p = pose(toStart, 450);
  assert.equal(p.root.mirror, true);
  assert.ok(Math.abs(p.leaf[0] - 0.45) < 1e-9);
});

test("설치 면을 바꾸면 반대쪽 방의 가구만 본다", () => {
  const scene = { placements: [box("수납장", 3.6, 0.375, 0.6, 0.6, 0.9)] };
  const r = evaluate(M("D01"), slide("O1", { face: "left" }), R1, scene);
  assert.equal(r.status, "full");
  assert.ok(Math.abs(r.F.origin[1] + 0.075) < 1e-9);
});

test("가구를 옮기면 판정 근거(basis)와 한계가 바뀐다 — 저장한 한계를 다시 쓰지 않게", () => {
  const a = evaluate(M("D01"), slide("O1"), R1, { placements: [box("수납장", 3.6, 0.375, 0.6, 0.6, 0.9)] });
  const b = evaluate(M("D01"), slide("O1"), R1, { placements: [box("수납장", 3.8, 0.375, 0.6, 0.6, 0.9)] });
  assert.notEqual(a.basis, b.basis);
  assert.equal(b.limit, 520);
  const same = evaluate(M("D01"), slide("O1"), R1, { placements: [box("수납장", 3.6, 0.375, 0.6, 0.6, 0.9)] });
  assert.equal(a.basis, same.basis);
});

test("다른 문(저장된 벽면형)의 레일·문짝도 장애물이다", () => {
  const R = room([wall("W1", [0, 0], [8, 0])], [door("O1", 2.0, 0.93, 2.2), door("O2", 4.5, 0.93, 2.2)]);
  const A = { install_id: "dA", status: "installed", ...slide("O1"), state: { value: 0, unit: "mm" }, limit: { value: 980, unit: "mm" } };
  const shapes = doorShapes([A], CAT.models, R, "dB");
  const r = evaluate(M("D01"), slide("O2", { open_to: "start" }), R, { doorShapes: shapes });
  assert.equal(r.hit.kind, "door");
  assert.equal(r.hit.part, "rail");
  assert.equal(r.limit, 390);
});

test("다른 출입구를 가리면 문선 바깥에서 멈춘다", () => {
  const R = room([wall("W1", [0, 0], [8, 0])], [door("O1", 2.0, 0.93, 2.2), door("O3", 4.0, 0.8, 2.1)]);
  const r = evaluate(M("D01"), slide("O1"), R);
  assert.equal(r.hit.kind, "doorway");
  assert.equal(r.limit, Math.floor((3.95 - 2.465 - 0.515) * 1000 + 1e-6));
});

// 지예 12-15: 미닫이는 형식·포켓을 확인하지 않았어도 3D에서 열어 본다. 확인이 필요하다는 것은 안내로만
test("③ 포켓 공간을 확인하지 않아도 열어 보고, '포켓 공간 현장 확인 필요'를 단다", () => {
  const R = room([wall("W1", [0, 0], [6, 0])], [door("O1", 2.0, 0.95, 2.28)]);
  const r = evaluate(M("D02"), { door_id: "D02", opening_id: "O1", face: "right", operation: "pocket", open_to: "end" }, R);
  assert.equal(r.status, "full");
  assert.ok(r.limit > 0);
  assert.ok(r.notes.some((n) => n.includes("포켓 공간 현장 확인 필요")));
  assert.ok(r.notes.some((n) => n.includes("형식 확인 필요")));
});

test("포켓 확인값: 길이·깊이·벽 접합부 안에서만 움직인다", () => {
  const R = room([wall("W1", [0, 0], [6, 0])], [door("O1", 2.0, 0.95, 2.28)]);
  const ins = (pocket) => ({ door_id: "D02", opening_id: "O1", face: "right", operation: "pocket", operation_evidence: "시공사 방식 확인", open_to: "end", pocket: { confirmed: true, structure_ok: true, services_ok: true, by: "builder", evidence: "현장 실측", ...pocket } });
  const short = evaluate(M("D02"), ins({ length_mm: 700, depth_mm: 60 }), R);
  assert.equal(short.status, "partial");
  assert.equal(short.limit, 687); // 475 + 700 − 488
  assert.equal(short.hit.kind, "pocket_len");
  const full = evaluate(M("D02"), ins({ length_mm: 1200, depth_mm: 60 }), R);
  assert.equal(full.status, "full");
  assert.equal(full.limit, 926);
  assert.equal(full.clear, 926);
  const thin = evaluate(M("D02"), ins({ length_mm: 1200, depth_mm: 30 }), R);
  assert.equal(thin.status, "blocked");
  assert.equal(thin.hit.kind, "pocket_depth");
  const tee = evaluate(M("D02"), ins({ length_mm: 1200, depth_mm: 60 }), room([wall("W1", [0, 0], [6, 0]), wall("W3", [3.9, 0], [3.9, 2], 0.1)], [door("O1", 2.0, 0.95, 2.28)]));
  assert.equal(tee.hit.label, "포켓 구간 안 벽 접합부");
  assert.equal(tee.limit, 887);
});

test("형식 미확정(D03)은 벽면형·포켓형 둘 다 고를 수 있고 '형식 확인 필요'를 단다", () => {
  const R = room([wall("W1", [0, 0], [6, 0])], [door("O1", 2.0, 1.1, 2.25)]);
  const ws = evaluate(M("D03"), { door_id: "D03", opening_id: "O1", face: "right", operation: "wall_slide", operation_evidence: "시공사 벽면형 확인", open_to: "end" }, R);
  assert.equal(ws.status, "full");
  assert.ok(ws.notes[0].includes("형식 확인 필요"));
  const pk = evaluate(M("D03"), { door_id: "D03", opening_id: "O1", face: "right", operation: "pocket", open_to: "end" }, R);
  assert.equal(pk.status, "full");
});

test("숨긴 개구부와 벽에는 렌더·설치 판정을 하지 않는다", () => {
  assert.equal(evaluate(M('D01'), slide('O1'), R1, {hiddenOpenings:['O1']}).status,'invalid');
  assert.equal(evaluate(M('D01'), slide('O1'), R1, {hidden:['W1']}).status,'invalid');
});

test("포켓 confirmed 플래그만으로 확인값을 대신하지 않는다 (열어 보기는 되고 확인 필요 안내)", () => {
  const ins={door_id:'D02',opening_id:'O1',face:'right',operation:'pocket',open_to:'end',pocket:{confirmed:true,length_mm:1200,depth_mm:70}};
  assert.ok(evaluate(M('D02'),ins,R1).notes.some((n) => n.includes("포켓 공간 현장 확인 필요")));
});

test("D03·D04는 방식이 없으면 그리지 않고, 벽면형은 확인 근거 없이도 열어 본다 ('형식 확인 필요')", () => {
  for(const id of ['D03','D04']) {
    const m=M(id), R=room(R1.walls,[door('O1',2,m.nominal.op_w/1000,m.nominal.op_h/1000)]);
    assert.equal(evaluate(m,{...slide('O1'),door_id:id,operation:null},R).status,'invalid');
    const r=evaluate(m,{...slide('O1'),door_id:id},R);
    assert.ok(r.limit > 0, r.reason);
    assert.ok(r.notes.some((n) => n.includes("형식 확인 필요")));
  }
});

const R7 = room([wall("W1", [0, 0], [6, 0])], [door("O7", 2.0, 1.24, 2.3)]);
const swing = (extra = {}) => ({ door_id: "D07", opening_id: "O7", face: "right", operation: "swing", hinge: "start", ...extra });

test("여닫이: 빈 방에서는 문짝이 힌지 옆 걸레받이에 닿는 각도까지 (180°보다 작게), 제품 최대 각도는 미확인", () => {
  const r = evaluate(M("D07"), swing(), R7);
  assert.equal(r.status, "partial");
  assert.equal(r.hit.kind, "baseboard");
  // 힌지(개구부 끝에서 28 mm 안) → 걸레받이 모서리 (28 mm, 12 mm): 180° − atan(12/28) = 156.8°
  assert.ok(Math.abs(r.limit - 156.8) <= 0.1, String(r.limit));
  assert.ok(r.clearAt(90) > 800 && r.clearAt(90) < 830, String(r.clearAt(90)));
});

test("④ 여닫이가 중간 각도에서 손잡이부터 수납장에 닿는다 (≈125°, 문짝 면은 129.8°)", () => {
  const cab = box("수납장", 2.62 - 0.592 - 0.5 - 0.3, 0.375, 0.6, 0.6, 0.9);
  const r = evaluate(M("D07"), swing(), R7, { placements: [cab] });
  assert.equal(r.hit.part, "Leaf_Handle");
  assert.equal(r.hit.label, "수납장");
  assert.ok(r.limit > 124.5 && r.limit < 125.5, String(r.limit));
  assert.match(spaceText(r), /손잡이가 수납장에 12[45](\.\d)?°에서 닿아요/);
});

test("⑤ 여닫이 반대 힌지: 거울로 뒤집고, 반대쪽 장은 안 걸린다", () => {
  const cab = box("수납장", 2.62 - 0.592 - 0.5 - 0.3, 0.375, 0.6, 0.6, 0.9);
  const r = evaluate(M("D07"), swing({ hinge: "end" }), R7, { placements: [cab] });
  assert.equal(r.F.mirror, true);
  assert.equal(r.hit.kind, "baseboard");
  const F = frameOf(R7.walls[0], R7.openings[0], swing({ hinge: "end" }), M("D07"));
  assert.ok(Math.abs(toLocal(F, [2.62 + 0.592, 0.075])[0] - -0.592) < 1e-9); // 모델 힌지(-x) = 벽 end 쪽
});

test("D08(힌지 +x)도 +Z로 열린다", () => {
  const R = room([wall("W1", [0, 0], [6, 0])], [door("O8", 2.0, 1.2, 2.3)]);
  const free = evaluate(M("D08"), { door_id: "D08", opening_id: "O8", face: "right", operation: "swing", hinge: "end" }, R);
  assert.equal(free.F.mirror, false);
  assert.equal(free.hit.kind, "baseboard");
  const p = pose(free, 30);
  assert.ok(p.rotY > 0); // lambda = −1 → rotation.y = +a
});

test("못 다는 경우: 창 자리, 맞춤 범위 밖 크기, 모델에 없는 작동 방식", () => {
  const R = room([wall("W1", [0, 0], [6, 0])], [{ ...door("Ow", 2, 1, 1.2), type: "window", sill_m: 0.9 }, door("Os", 2, 0.5, 2.2)]);
  assert.equal(evaluate(M("D01"), slide("Ow"), R).status, "invalid");
  const small = evaluate(M("D01"), slide("Os"), R);
  assert.equal(small.status, "invalid");
  assert.match(small.reason, /맞출 수 없어요/);
  assert.equal(evaluate(M("D01"), { ...slide("O1"), operation: "swing" }, R1).status, "invalid");
});

test('방식 미정 모델은 작동 방식을 선택하도록 안내한다',()=>{
  const r=evaluate(M('D03'),{...slide('O1'),door_id:'D03',operation:null},R1);
  assert.equal(r.status,'invalid');assert.match(r.reason,/작동 방식을 선택/);assert.doesNotMatch(r.reason,/null/);
});
