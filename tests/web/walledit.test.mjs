// 도면 벽 확인 화면의 계산: 스냅, 지우기·그리기·되돌리기, 화면 맞춤 (apps/web/js/walledit.js)
import test from "node:test";
import assert from "node:assert/strict";
import { snapPoint, createEdit, viewBox, hitWall, hitOpening } from "../../apps/web/js/walledit.js";

const wall = (id, start, end) => ({ id, start, end, thickness_m: 0.2, height_m: 2.4 });
// 4 × 3 m 방
const ROOM = [wall("w1", [0, 0], [4, 0]), wall("w2", [4, 0], [4, 3]), wall("w3", [4, 3], [0, 3]), wall("w4", [0, 3], [0, 0])];
const near = (got, want) => assert.ok(Math.hypot(got[0] - want[0], got[1] - want[1]) < 1e-6, `${got} != ${want}`);

test("첫 점은 가까운 벽 끝(모서리)에 붙는다", () => {
  const s = snapPoint([3.9, 0.12], ROOM);
  assert.equal(s.kind, "end");
  near(s.point, [4, 0]);
});

test("첫 점이 벽 가까이면 벽 위로 붙는다", () => {
  const s = snapPoint([1.5, 0.15], ROOM);
  assert.equal(s.kind, "line");
  near(s.point, [1.5, 0]);
});

test("벽에서 멀면 찍은 자리 그대로", () => {
  const s = snapPoint([1.5, 1.5], ROOM);
  assert.equal(s.kind, "free");
  near(s.point, [1.5, 1.5]);
});

test("둘째 점은 직각으로 반듯해지고, 맞은편 벽에 가까우면 그 벽에 닿는다", () => {
  const s = snapPoint([1.62, 2.9], ROOM, { from: [1.5, 0] });
  near(s.point, [1.5, 3]);
  assert.equal(s.kind, "line");
});

test("둘째 점은 다른 벽 끝과 줄을 맞춘다", () => {
  const walls = [...ROOM, wall("w5", [3, 2], [4, 2])];
  const s = snapPoint([1.03, 1.9], walls, { from: [1, 0] });
  near(s.point, [1, 2]);
});

test("둘째 점이 벽 끝에 가까우면 그 끝에 붙는다", () => {
  const s = snapPoint([3.9, 2.9], ROOM, { from: [4, 0] });
  assert.equal(s.kind, "end");
  near(s.point, [4, 3]);
});

test("시작점 자신에게는 붙지 않는다", () => {
  const s = snapPoint([0.1, 0.9], ROOM, { from: [0, 0], tol: 1 });
  assert.ok(Math.hypot(s.point[0], s.point[1]) > 0.5);
});

test("벽을 누르면 지우고, 다시 누르면 살린다", () => {
  const e = createEdit(ROOM);
  e.toggle("w2");
  assert.deepEqual(e.standing().map((w) => w.id), ["w1", "w3", "w4"]);
  assert.deepEqual(e.payload(), { remove: ["w2"], add: [] });
  e.toggle("w2");
  assert.deepEqual(e.payload(), { remove: [], add: [] });
  assert.equal(e.dirty(), false);
});

test("그린 벽은 저장할 목록에 들어가고, 그린 벽을 누르면 없어진다", () => {
  const e = createEdit(ROOM);
  const id = e.add([2, 0], [2, 3]);
  assert.deepEqual(e.payload(), { remove: [], add: [{ start: [2, 0], end: [2, 3] }] });
  assert.equal(e.standing().length, 5);
  e.toggle(id);
  assert.deepEqual(e.payload(), { remove: [], add: [] });
});

test("너무 짧은 벽은 그리지 않는다", () => {
  const e = createEdit(ROOM);
  assert.equal(e.add([1, 1], [1.1, 1]), null);
  assert.equal(e.canUndo(), false);
});

test("되돌리기는 마지막 일부터 하나씩", () => {
  const e = createEdit(ROOM);
  e.toggle("w1");
  const id = e.add([2, 0], [2, 3]);
  e.toggle(id); // 그린 벽 지우기
  e.undo();
  assert.equal(e.added().length, 1);
  e.undo();
  assert.equal(e.added().length, 0);
  e.undo();
  assert.deepEqual(e.payload(), { remove: [], add: [] });
  assert.equal(e.canUndo(), false);
});

test("저장 값은 mm까지만", () => {
  const e = createEdit(ROOM);
  e.add([2.00000001, 0], [2, 2.99999999]);
  assert.deepEqual(e.payload().add, [{ start: [2, 0], end: [2, 3] }]);
});

test("집 전체가 보이는 화면 크기는 돌린 각도를 따른다", () => {
  const [x, y, w, h] = viewBox(ROOM, 0, 0.5);
  assert.deepEqual([x, y, w, h], [-0.5, -0.5, 5, 4]);
  const [, , w90, h90] = viewBox(ROOM, 90, 0.5);
  assert.ok(Math.abs(w90 - 4) < 1e-6 && Math.abs(h90 - 5) < 1e-6);
});

test("누른 자리에서 가장 가까운 벽을 고른다. 멀면 없다", () => {
  assert.equal(hitWall([2, 0.15], ROOM, 0.2).id, "w1");
  assert.equal(hitWall([3.9, 1.5], ROOM, 0.2).id, "w2");
  assert.equal(hitWall([2, 1.5], ROOM, 0.2), null);
});

test("모서리가 조금 어긋나 있으면 비스듬히 잇지 않고 직각을 지키며 길이만 맞춘다", () => {
  const walls = [...ROOM, wall("w5", [3, 1.15], [3, 3])];
  const s = snapPoint([2.95, 1.1], walls, { from: [0, 1] });
  near(s.point, [3, 1]);
});

test("대각선으로 크게 벗어난 모서리를 누르면 그 모서리로 잇는다", () => {
  const s = snapPoint([3.9, 2.9], ROOM, { from: [0, 0] });
  assert.equal(s.kind, "end");
  near(s.point, [4, 3]);
});


// ── 문·창 넣기 ──
test("벽을 누른 자리를 가운데로 문이 들어가고, 벽 끝을 넘으면 안으로 들어온다", () => {
  const e = createEdit(ROOM);
  const id = e.putOpening(ROOM[0], "door", [1.5, 0.05]);
  const [o] = e.openings();
  assert.equal(o.id, id);
  assert.deepEqual([o.wall, o.type, o.offset_m, o.width_m], ["w1", "door", 1.05, 0.9]);
  e.putOpening(ROOM[1], "window", [4, 2.9]); // w2 길이 3 m, 끝 가까이
  const win = e.openings()[1];
  assert.equal(win.width_m, 1.2);
  assert.ok(Math.abs(win.offset_m - 1.8) < 1e-9);
});

test("벽이 문보다 짧으면 넣지 않는다", () => {
  const e = createEdit([...ROOM, wall("w5", [1, 1], [1.5, 1])]);
  assert.equal(e.putOpening({ id: "w5", start: [1, 1], end: [1.5, 1] }, "door", [1.2, 1]), null);
  assert.equal(e.openings().length, 0);
});

test("새로 그린 벽에 넣은 문은 그 벽과 같이 보내고, 벽을 지우면 같이 없어진다", () => {
  const e = createEdit(ROOM);
  const wid = e.add([2, 0], [2, 3]);
  e.putOpening(e.added()[0], "door", [2, 1.5]);
  e.putOpening(ROOM[2], "window", [1, 3]);
  const body = e.payload();
  assert.deepEqual(body.add[0].openings, [{ type: "door", offset_m: 1.05, width_m: 0.9 }]);
  assert.deepEqual(body.openings, [{ wall_id: "w3", type: "window", offset_m: 2.4, width_m: 1.2 }]);
  e.toggle(wid); // 새 벽 지우기
  assert.equal(e.openings().length, 1);
  e.undo();
  assert.equal(e.openings().length, 2);
});

test("원래 벽을 지우면 거기 넣은 문은 보내지 않는다", () => {
  const e = createEdit(ROOM);
  e.putOpening(ROOM[0], "door", [1.5, 0]);
  e.toggle("w1");
  assert.equal(e.payload().openings, undefined);
  assert.equal(e.openings().length, 0);
});

test("읽힌 문을 누르면 빼고 다시 누르면 살린다. 넣은 문은 누르면 없어진다. 모두 되돌릴 수 있다", () => {
  const e = createEdit(ROOM);
  assert.equal(e.dirty(), false);
  e.toggleOpening("d1");
  assert.deepEqual(e.payload().remove_openings, ["d1"]);
  assert.equal(e.dirty(), true);
  e.toggleOpening("d1");
  assert.equal(e.payload().remove_openings, undefined);
  const id = e.putOpening(ROOM[0], "door", [1.5, 0]);
  e.toggleOpening(id);
  assert.equal(e.openings().length, 0);
  e.undo();
  assert.equal(e.openings().length, 1);
  e.undo();
  assert.equal(e.openings().length, 0);
});

test("누른 자리에 가장 가까운 문·창을 고른다", () => {
  const ops = [{ id: "a", wall: "w1", offset_m: 0.5, width_m: 0.9 }, { id: "b", wall: "w1", offset_m: 2.5, width_m: 0.9 }];
  assert.equal(hitOpening([2.9, 0.05], ops, ROOM, 0.2)?.id, "b");
  assert.equal(hitOpening([2.0, 1.5], ops, ROOM, 0.2), null);
});

test("zoomBox: 누른 자리는 그대로 두고 크게·작게, 집 전체의 1/8~1.6배 사이로만", async () => {
  const { zoomBox } = await import("../../apps/web/js/walledit.js");
  const home = [0, 0, 10, 8];
  const z = zoomBox(home, home, 0.5, { x: 2, y: 2 });
  assert.deepEqual(z, [1, 1, 5, 4]); // (2,2)는 화면에서 같은 비율 자리에 남는다
  assert.equal(zoomBox(home, home, 0.01)[2], 10 / 8); // 아무리 키워도 1/8까지
  assert.equal(zoomBox(home, home, 100)[2], 16); // 아무리 줄여도 1.6배까지
  const c = zoomBox(home, home, 0.8); // 자리를 안 주면 가운데 기준
  assert.deepEqual(c.map((v) => +v.toFixed(3)), [1, 0.8, 8, 6.4]);
});

test("이미 문·창이 있던 자리에 넣으면 새로 넣은 것이 그 자리를 차지하고, 되돌리면 원래대로", () => {
  const e = createEdit(ROOM);
  const read = [{ id: "win1", wall: "w1", type: "window", offset_m: 1.0, width_m: 1.2 }, { id: "win2", wall: "w1", type: "window", offset_m: 2.8, width_m: 1.0 }];
  const id = e.putOpening(ROOM[0], "door", [1.6, 0], read);
  assert.ok(e.gone.has("win1"), "겹친 읽힌 창은 뺀다");
  assert.ok(!e.gone.has("win2"), "옆 창은 그대로");
  assert.deepEqual(e.openings().map((o) => o.id), [id]);
  const win = e.putOpening(ROOM[0], "window", [1.7, 0], read); // 넣은 문 자리에 다시 창
  assert.deepEqual(e.openings().map((o) => [o.id, o.type]), [[win, "window"]]);
  e.undo();
  assert.deepEqual(e.openings().map((o) => o.id), [id], "되돌리면 넣었던 문이 돌아온다");
  e.undo();
  assert.equal(e.gone.size, 0, "되돌리면 읽힌 창도 돌아온다");
  assert.equal(e.openings().length, 0);
});

test("미닫이 문 자리에 문을 넣으면 미닫이가 빠지고 새 문이 들어간다 (드레스룸, 지예 2026-12-09)", () => {
  const e = createEdit(ROOM);
  const read = [{ id: "d14", wall: "w2", type: "door", operation: "sliding", offset_m: 0.593, width_m: 1.071 }];
  const id = e.putOpening(ROOM[1], "door", [4, 1.13], read);
  assert.ok(id, "같은 문이라도 새로 넣는다");
  assert.ok(e.gone.has("d14"), "원래 미닫이는 뺀다");
  assert.deepEqual(e.openings().map((o) => [o.id, o.type]), [[id, "door"]]);
  assert.deepEqual(e.payload().remove_openings, ["d14"]);
});

// 지예 (12-15): 본 화면 '벽 수정'(평면도에서 고치기)에서 창문·문이 안 보였다. 문은 벽을 비운 빈칸뿐이라 표가 안 났다.
// 문은 문짝과 열리는 호를, 창은 가운데 유리 선을 같이 그린다 (편집기 평면도 plan.js와 같은 모양)
import { openingSymbol } from "../../apps/web/js/walledit.js";

test("문은 경첩에서 문짝과 열리는 호를, 창은 유리 선을, 트인 곳은 아무것도 더 그리지 않는다", () => {
  const w = { id: "w1", start: [0, 0], end: [4, 0], thickness_m: 0.2 };
  const door = openingSymbol({ type: "door", wall: "w1", offset_m: 1, width_m: 0.9, hinge: "start", swing: "left" }, w, [2, 2]);
  assert.match(door, /class="wc-swing"/);
  assert.match(door, /d="M 1 0 L 1 0\.9 A 0\.9 0\.9/); // 시작 쪽 경첩, 집 가운데(+y) 쪽으로 문짝
  const win = openingSymbol({ type: "window", wall: "w1", offset_m: 1, width_m: 1.2 }, w, [2, 2]);
  assert.match(win, /class="wc-glass"/);
  assert.equal(openingSymbol({ type: "opening", wall: "w1", offset_m: 1, width_m: 1 }, w, [2, 2]), "");
});

// 지예 (12-16): '벽 수정하기'에서 그려진 문짝·여는 호를 누르면 옆 다른 벽이 빠지거나 아무 일도 없었다.
// 벽을 고르는 곳에서는 문을 눌러도 그 문이 달린 벽 (그린 벽을 바로 누른 것은 그 벽)
import { pickWall } from "../../apps/web/js/walledit.js";

test("벽 고르기: 문짝·여는 호 안을 누르면 문이 달린 벽, 옆 벽 가까이여도 문이 먼저", () => {
  // w1 아래 벽(0,0)-(4,0), 문은 시작 쪽 경첩(1,0)에서 집 가운데(+y)로 열린다. 옆 벽 w2는 x=0.8에 세로로
  const w1 = { id: "w1", start: [0, 0], end: [4, 0], thickness_m: 0.2 }, w2 = { id: "w2", start: [0.8, 0], end: [0.8, 3], thickness_m: 0.1 };
  const ops = [{ id: "d1", type: "door", wall: "w1", offset_m: 1, width_m: 0.9, hinge: "start", swing: "left" }];
  const at = (p) => pickWall(p, [w1, w2], 0.3, { ops, centre: [2, 2] })?.id ?? null;
  assert.equal(at([1.02, 0.6]), "w1"); // 문짝 바로 옆 (예전엔 옆 벽 w2가 빠졌다)
  assert.equal(at([0.99, 0.6]), "w1"); // 문짝 선 위 (부채꼴 가장자리를 살짝 넘어도)
  assert.equal(at([1.5, 0.5]), "w1"); // 호 안
  assert.equal(at([1.6, 0.66]), "w1"); // 호 선 가까이
  assert.equal(at([0.8, 0.6]), "w2"); // 그린 옆 벽을 바로 누르면 그 벽
  assert.equal(at([1.45, 0]), "w1"); // 문 빈칸
  assert.equal(at([3, 2]), null); // 멀면 없다
  assert.equal(at([1.5, -0.5]), null); // 문이 안 열리는 쪽은 문 자리가 아니다
});

test("벽 고르기: 양개문은 두 문짝 다, 미닫이·창은 호가 없다", () => {
  const w = { id: "w1", start: [0, 0], end: [4, 0], thickness_m: 0.2 };
  const at = (o, p) => pickWall(p, [w], 0.1, { ops: [{ wall: "w1", offset_m: 1, width_m: 1.2, ...o }], centre: [2, 2] })?.id ?? null;
  assert.equal(at({ type: "door", hinge: "both" }, [1.15, 0.4]), "w1");
  assert.equal(at({ type: "door", hinge: "both" }, [2.05, 0.4]), "w1");
  assert.equal(at({ type: "door", operation: "sliding" }, [1.5, 0.5]), null);
  assert.equal(at({ type: "window" }, [1.5, 0.5]), null);
});

// 지예 (12-16): 제거하기에서 누른 자리에 문·창이 있으면 벽/문/창 중 무엇을 지울지 고른다.
import { pickOpening } from "../../apps/web/js/walledit.js";

test("누른 자리의 문·창: 빈칸 위, 문짝·여는 호 안. 벽의 다른 곳·문이 안 열리는 쪽은 없다", () => {
  const w1 = { id: "w1", start: [0, 0], end: [4, 0], thickness_m: 0.2 };
  const ops = [
    { id: "d1", type: "door", wall: "w1", offset_m: 1, width_m: 0.9, hinge: "start", swing: "left" },
    { id: "n1", type: "window", wall: "w1", offset_m: 2.5, width_m: 1 },
  ];
  const at = (p) => pickOpening(p, ops, [w1], 0.1, [2, 2])?.id ?? null;
  assert.equal(at([1.4, 0.02]), "d1"); // 빈칸
  assert.equal(at([1.3, 0.5]), "d1"); // 호 안
  assert.equal(at([3, 0]), "n1");
  assert.equal(at([0.5, 0]), null); // 벽만 있는 곳
  assert.equal(at([1.4, -0.5]), null);
});
