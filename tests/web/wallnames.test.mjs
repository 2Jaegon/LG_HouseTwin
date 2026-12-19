// 벽 이름 (apps/web/js/wallnames.js): 방 이름 + 방향/역할, 괄호 안 길이(mm), 어디부터 어디까지
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { wallNames, wallTitle, wallSpan, roomNames, isMainWall } from "../../apps/web/js/wallnames.js";

const wall = (id, s, e, t = 0.1) => ({ wall_id: id, start: s, end: e, thickness_m: t, scanned: { length_m: Math.hypot(e[0] - s[0], e[1] - s[1]) } });
// 왼쪽 거실(0~4), 오른쪽 침실(4~7). 화면 y는 아래로
const home = {
  walls: [wall("top1", [0, 0], [4, 0], 0.2), wall("top2", [4, 0], [7, 0], 0.2), wall("right", [7, 0], [7, 3], 0.2),
    wall("bot2", [7, 3], [4, 3], 0.2), wall("bot1", [4, 3], [0, 3], 0.2), wall("left", [0, 3], [0, 0], 0.2), wall("mid", [4, 0], [4, 3])],
  labels: [{ text: "거실", at: [2, 1.5] }, { text: "침실", at: [5.5, 1.5] }],
};

test("바깥벽은 방 이름 + 그 방의 어느 쪽인지, 안쪽 벽은 양쪽 방 사이", () => {
  const n = wallNames(home);
  assert.equal(n.top1.name, "거실 위쪽 바깥벽");
  assert.equal(n.top2.name, "침실 위쪽 바깥벽");
  assert.equal(n.right.name, "침실 오른쪽 바깥벽");
  assert.equal(n.left.name, "거실 왼쪽 바깥벽");
  assert.equal(n.bot1.name, "거실 아래쪽 바깥벽");
  assert.equal(n.mid.name, "거실·침실 사이 벽");
  assert.equal(n.mid.exterior, false);
  assert.deepEqual([n.mid.rooms, n.top1.rooms], [["거실", "침실"], ["거실"]]);
  assert.equal(n.top1.exterior, true);
});

test("이름에 괄호 안 길이를 mm 천 단위 쉼표로 붙인다", () => {
  assert.equal(wallTitle("현관 옆 벽", 3.42), "현관 옆 벽 (3,420)");
  assert.equal(wallTitle("거실 위쪽 바깥벽", 0.9), "거실 위쪽 바깥벽 (900)");
});

test("벽이 어디부터 어디까지인지: 왼쪽(위) 끝부터 만나는 벽 이름", () => {
  const n = wallNames(home);
  assert.deepEqual(n.top1.ends, ["거실 왼쪽 바깥벽", "거실·침실 사이 벽"]);
  assert.deepEqual(n.mid.ends, ["거실 위쪽 바깥벽", "거실 아래쪽 바깥벽"]); // 위 → 아래
  assert.deepEqual(n.bot1.ends, ["거실 왼쪽 바깥벽", "거실·침실 사이 벽"]); // 그린 방향과 상관없이 왼쪽 → 오른쪽
});

test("같은 방 이름은 위·왼쪽부터 번호를 붙이고, 같은 벽 이름도 번호로 가른다", () => {
  const twin = { ...home, labels: [{ text: "침실", at: [2, 1.5] }, { text: "침실", at: [5.5, 1.5] }] };
  assert.deepEqual(roomNames(twin).map((l) => l.text), ["침실 1", "침실 2"]);
  const n = wallNames(twin);
  assert.equal(n.top1.name, "침실 1 위쪽 바깥벽");
  assert.equal(n.top2.name, "침실 2 위쪽 바깥벽");
  const split = { ...home, walls: [...home.walls.filter((w) => w.wall_id !== "top1"), wall("ta", [0, 0], [2, 0], 0.2), wall("tb", [2, 0], [4, 0], 0.2)] };
  const m = wallNames(split);
  assert.deepEqual([m.ta.name, m.tb.name], ["거실 위쪽 바깥벽 1", "거실 위쪽 바깥벽 2"]);
  assert.equal(new Set(Object.values(m).map((v) => v.name)).size, split.walls.length);
});

test("방 이름을 모르면 '바깥벽 1' · '안쪽 벽 1' 식", () => {
  const n = wallNames({ walls: home.walls, labels: [] });
  assert.deepEqual([n.top1.name, n.top2.name], ["바깥벽 1", "바깥벽 2"]);
  assert.equal(n.mid.name, "안쪽 벽 1");
});

test("방향은 화면에 돌려 그린 대로: 90° 돌리면 집의 위쪽 벽이 화면 오른쪽 벽", () => {
  assert.equal(wallNames(home, 90).top1.name, "거실 오른쪽 바깥벽");
});

test("기본으로 이름을 보이는 벽: 바깥벽과 긴 벽", () => {
  assert.equal(isMainWall(true, 3), true);
  assert.equal(isMainWall(true, 0.5), false); // 짧은 바깥벽 토막
  assert.equal(isMainWall(false, 2), false); // 짧은 안쪽 칸막이
  assert.equal(isMainWall(false, 3.5), true);
});

test("지예 집: 벽마다 서로 다른 이름이 있고 w1 같은 번호표는 없다", () => {
  const h = JSON.parse(fs.readFileSync(new URL("./fixtures/house-plan.json", import.meta.url)));
  const n = Object.values(wallNames(h));
  assert.equal(n.length, h.walls.length);
  assert.equal(new Set(n.map((v) => v.name)).size, n.length);
  assert.ok(n.every((v) => !/\bf?w\d+\b/.test(v.name)));
  assert.ok(n.filter((v) => /거실|침실|발코니|주방|욕실|현관|드레스룸|붙박이장/.test(v.name)).length > h.walls.length * 0.7);
});

test("발코니 창 밖 턱처럼 바깥 선이 한 겹 더 있으면 그 안쪽 방 이름을 쓴다", () => {
  const ledged = { ...home, walls: [...home.walls, wall("ledge", [0, 3.35], [4, 3.35], 0.1), wall("capL", [0, 3], [0, 3.35]), wall("capR", [4, 3], [4, 3.35])] };
  assert.equal(wallNames(ledged).ledge.name, "거실 아래쪽 바깥벽");
});

test("어디부터 어디까지: 양 끝에서 만나는 벽 이름, 없으면 열린 끝", () => {
  const n = wallNames(home);
  assert.equal(wallSpan(n.top1), "거실 왼쪽 바깥벽부터 거실·침실 사이 벽까지");
  assert.equal(wallSpan({ ends: [null, "거실 위쪽 바깥벽"] }), "열린 끝부터 거실 위쪽 바깥벽까지");
});

test("영역 이름이 있으면 벽 이름도 그 영역 이름을 따른다 (영역 창과 치수 재기 창의 방 번호가 같게)", async () => {
  const { withZoneNames } = await import("../../apps/web/js/wallnames.js");
  const twin = { ...home, labels: [{ text: "침실", at: [2, 1.5] }, { text: "침실", at: [5.5, 1.5] }] };
  // 서버는 오른쪽 위부터 번호를 붙인다 (worker.rooms.reading_order): 오른쪽 방이 침실 1
  const zones = [{ zone_id: "z1", name: "침실 1", polygon_m: [[4, 0], [7, 0], [7, 3], [4, 3]] },
    { zone_id: "z2", name: "아이방", polygon_m: [[0, 0], [4, 0], [4, 3], [0, 3]] }];
  const named = withZoneNames(twin, zones);
  assert.deepEqual(roomNames(named).map((l) => l.text), ["아이방", "침실 1"]);
  const n = wallNames(named);
  assert.equal(n.top1.name, "아이방 위쪽 바깥벽");
  assert.equal(n.top2.name, "침실 1 위쪽 바깥벽");
  assert.equal(n.mid.name, "아이방·침실 1 사이 벽");
  assert.equal(withZoneNames(twin, zones), named); // 같은 집·영역이면 같은 결과 (벽 이름 캐시가 살아 있게)
  assert.equal(withZoneNames(twin, []), twin);
});

test("영역이 없는 같은 이름 방은 원래 번호를 지키되, 영역이 쓴 번호와 겹치면 빈 번호를 쓴다", async () => {
  const { withZoneNames } = await import("../../apps/web/js/wallnames.js");
  const twin = { ...home, labels: [{ text: "침실", at: [2, 1.5] }, { text: "침실", at: [5.5, 1.5] }] };
  const right = [[4, 0], [7, 0], [7, 3], [4, 3]], left = [[0, 0], [4, 0], [4, 3], [0, 3]];
  // 오른쪽 방만 영역 '침실 1': 왼쪽 방은 원래 번호 1이 겹치니 2
  assert.deepEqual(roomNames(withZoneNames(twin, [{ name: "침실 1", polygon_m: right }])).map((l) => l.text), ["침실 2", "침실 1"]);
  // 왼쪽 방만 영역 '아이방': 오른쪽 방은 원래대로 침실 2
  assert.deepEqual(roomNames(withZoneNames(twin, [{ name: "아이방", polygon_m: left }])).map((l) => l.text), ["아이방", "침실 2"]);
});
