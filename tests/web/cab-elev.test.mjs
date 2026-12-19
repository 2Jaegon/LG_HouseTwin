// 맞춤장 정면도 (지예 12-17): 벽 기준 가로·높이, 뒤집힌 벽의 창 자리, 끌 때 옆 장에 붙기
import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document ??= { getElementById: () => null, dispatchEvent() {} }; globalThis.window ??= {}; // wallrun.js가 불러올 때 찾는다
const { elevWall, elevItems, elevOpenings, slideTo, liftTo, elevSvg } = await import('../../apps/web/js/cabelev.js');

// 4 m × 3 m 방. 아래 벽(z=0)은 시작→끝이 +x, 위 벽(z=3)도 +x라 방 안에서 보면 뒤집혀 있다
const W = (id, s, e) => ({ wall_id: id, start: s, end: e, thickness_m: 0.1, scanned: { height_m: 2.4 } });
const room = { walls: [W('S', [0, 0], [4, 0]), W('N', [0, 3], [4, 3]), W('Wst', [0, 0], [0, 3]), W('E', [4, 0], [4, 3])],
  openings: [{ opening_id: 'o1', wall_id: 'N', type: 'window', offset_m: 0.5, width_m: 1, sill_m: 0.9, height_m: 1.2 }] };
// 위 벽에 등을 댄 장: 정면이 -z (yaw = -90°)
const cab = (id, x, extra = {}) => ({ placement_id: id, center_xz: [x, 3 - 0.05 - 0.3], yaw_rad: -Math.PI / 2, size_m: [0.6, 0.85, 0.6], cab: { kind: 'drawer' }, ...extra });

test('장이 등을 댄 벽을 찾고, 벽에서 떨어진 장은 없다', () => {
  assert.equal(elevWall(room, cab('a', 2)).w.wall_id, 'N');
  assert.equal(elevWall(room, { ...cab('a', 2), center_xz: [2, 1.5] }), null);
});

test('뒤집힌 벽에서도 창은 방 안에서 본 자리에 그린다 (장과 같은 기준)', () => {
  const wall = elevWall(room, cab('a', 2));
  const [win] = elevOpenings(room, wall);
  const [c] = elevItems(room, [cab('a', 1)], wall); // x=1 m 장 (벽 시작점 기준 0.7~1.3 m)
  // 창은 x 0.5~1.5 m. 같은 기준이면 장(0.7~1.3)이 창 안쪽에 든다
  assert.ok(c.s0 >= win.s0 && c.s1 <= win.s1, JSON.stringify({ c, win }));
  assert.equal(win.y0, 900);
});

test('끌면 벽 밖으로 못 나가고, 옆 장 끝 30 mm 안이면 딱 붙는다', () => {
  const me = [{ s0: 1000, s1: 1600 }], other = [{ s0: 2000, s1: 2600 }];
  assert.equal(slideTo(me, other, 380, 4000), 400); // 오른쪽 끝 1980 → 2000에 붙음
  assert.equal(slideTo(me, other, 300, 4000), 300);
  assert.equal(slideTo(me, [], -5000, 4000), -1000);
  assert.equal(slideTo(me, [], 9000, 4000), 2400);
});

test('거는 장 높이는 바닥과 벽 높이 안에서 10 mm 단위', () => {
  assert.equal(liftTo(1450, 700, 123, 2400), 1570);
  assert.equal(liftTo(1450, 700, 900, 2400), 1700);
  assert.equal(liftTo(100, 700, -500, 2400), 0);
});

test('정면도: 고른 장과 같은 세트를 표시하고 장이 아닌 것은 회색', () => {
  const wall = elevWall(room, cab('a', 2));
  const items = elevItems(room, [cab('a', 2), cab('b', 2.6), { ...cab('c', 3.3), cab: null, sku: 'F1' }], wall);
  const svg = elevSvg({ wall, items, ops: elevOpenings(room, wall), sel: 'a', set: ['b'], labels: { a: '서랍장' } });
  assert.match(svg, /class="el-mod on" data-eid="a"/);
  assert.match(svg, /class="el-mod pend" data-eid="b"/);
  assert.match(svg, /class="el-other" data-eid="c"/);
  assert.match(svg, /el-win/);
});

test('긴 벽은 세트 둘레만 크게 보여 준다', () => {
  const wall = elevWall(room, cab('a', 2));
  const svg = elevSvg({ wall, items: [], ops: [], sel: null, focus: [1000, 2500] });
  assert.match(svg, /viewBox="880 /);
});

test('끌어 놓은 장은 같은 높이에 있는 장과 겹치지 않게 가까운 쪽 끝에 붙는다', async () => {
  const { dropAt } = await import('../../apps/web/js/cabelev.js');
  const tall = [{ s0: 1000, s1: 1958, y0: 0, y1: 2300 }];
  assert.equal(dropAt(tall, 900, 800, 1450, 700, 4000), 200);   // 가운데 900 → 왼쪽 끝 500이 겹침 → 왼쪽에 붙어 200
  assert.equal(dropAt(tall, 1800, 800, 1450, 700, 4000), 1958); // 오른쪽이 가까우면 오른쪽에
  assert.equal(dropAt([{ s0: 1000, s1: 1600, y0: 0, y1: 850 }], 1300, 800, 1450, 700, 4000), 900); // 높이가 안 겹치면 그대로
  assert.equal(dropAt(tall, 2050, 800, 1450, 700, 4000), 1958); // 30 mm 안 틈은 딱 붙인다
});

test('끌어 놓을 자리가 줄지어 막혀 있으면 가장 가까운 빈 자리로 간다', async () => {
  const { dropAt } = await import('../../apps/web/js/cabelev.js');
  const row = [{ s0: 1000, s1: 1958, y0: 0, y1: 2300 }, { s0: 1958, s1: 2758, y0: 1450, y1: 2150 }];
  assert.equal(dropAt(row, 2358, 800, 1450, 700, 5000), 2758); // 이미 붙은 상부장 자리를 눌러도 그 옆으로
  assert.equal(dropAt(row, 2358, 800, 0, 850, 5000), 1958);    // 바닥 장은 상부장과 높이가 안 겹쳐 그 자리에
});

test('그림에서 놓을 때는 붙는 거리를 넓게 줄 수 있다', async () => {
  const { dropAt } = await import('../../apps/web/js/cabelev.js');
  const tall = [{ s0: 2000, s1: 2958, y0: 0, y1: 2300 }];
  assert.equal(dropAt(tall, 1300, 800, 1450, 700, 5000), 900);       // 100 mm 틈: 기본(30 mm)은 그대로
  assert.equal(dropAt(tall, 1300, 800, 1450, 700, 5000, 300), 1200); // 300 mm 안이면 붙임
});

test('정면도에 새 장을 놓은 알림: 제품을 넣는 장에만 제품 탭 안내, 조사는 이름에 맞게', async () => {
  const src = (await import('node:fs')).readFileSync(new URL('../../apps/web/js/remodel.js', import.meta.url), 'utf8');
  const line = src.split('\n').find((l) => l.includes('놓았어요') && l.includes('sp.k'));
  assert.match(line, /sp\.k\.host\?\.length/);
  assert.match(line, /eul\(/);
});

// 지예 12-18: 한 줄로 이어진 벽이 여러 조각(도면 T자 이음, 고친 벽, 두께가 다른 벽)으로 나뉘어 있으면
// 장이 등을 댄 얇은 조각 하나만 정면도로 보여 붙일 자리가 모자라 보였다. 방 쪽 면이 한 줄이면 한 벽으로 본다
const split = { walls: [W('N1', [0, 3], [1, 3]), W('N2', [1, 3], [1.15, 3]), { ...W('N3', [4, 3.05], [1.15, 3.05]), thickness_m: 0.2 },
  W('S', [0, 0], [4, 0]), W('Wst', [0, 0], [0, 3]), W('E', [4, 0], [4, 3]), W('stub', [1.1, 3], [1.1, 3.6])],
  openings: [{ opening_id: 'o2', wall_id: 'N3', type: 'window', offset_m: 0.5, width_m: 1, sill_m: 0.9, height_m: 1.2 }] };

test('조각난 벽: 방 쪽 면이 한 줄로 이어지면 한 벽으로 보고, 벽에 꽂힌 짧은 벽은 고르지 않는다', () => {
  const me = cab('a', 1.1); // 얇은 조각 N2와 수직 토막 stub 바로 앞
  const wall = elevWall(split, me);
  assert.ok(wall, '벽을 찾아야 한다');
  assert.equal(Math.round(wall.ax.L * 1000), 4000);
  assert.deepEqual([...wall.ids].sort(), ['N1', 'N2', 'N3']);
  const items = elevItems(split, [me, cab('b', 0.4), cab('c', 3.2)], wall);
  assert.deepEqual(items.map((m) => m.id).sort(), ['a', 'b', 'c']);
  const [b, c] = ['b', 'c'].map((id) => items.find((m) => m.id === id));
  assert.ok(Math.abs(b.s1 - 3900) <= 1 && Math.abs(c.s0 - 500) <= 1, JSON.stringify(items)); // 방 안에서 위 벽을 보면 왼쪽 끝이 x 4 m
  const [win] = elevOpenings(split, wall); // N3은 거꾸로 그린 벽: offset 0.5 m는 x 3.5 m에서 시작해 2.5 m까지
  assert.ok(Math.abs(win.s0 - 500) <= 1 && Math.abs(win.s1 - 1500) <= 1, JSON.stringify(win));
});

test('벽 반대쪽에 등을 댄 장은 그쪽 면으로 본다', () => {
  const out = { placement_id: 'o', center_xz: [2, 3 + 0.05 + 0.3], yaw_rad: Math.PI / 2, size_m: [0.6, 0.85, 0.6], cab: { kind: 'drawer' } };
  const wall = elevWall(room, out);
  assert.ok(wall);
  assert.deepEqual(elevItems(room, [out, cab('a', 2)], wall).map((m) => m.id), ['o']);
});

test('숨긴 벽은 이어 붙이지 않는다', () => {
  const wall = elevWall(split, cab('a', 1.1), ['N3']);
  assert.equal(Math.round(wall.ax.L * 1000), 1150);
});

test('조각난 벽에서도 w.wall_id는 장이 실제로 기댄 조각', () => {
  assert.equal(elevWall(split, cab('a', 1.1)).w.wall_id, 'N2');
  assert.equal(elevWall(split, cab('a', 3)).w.wall_id, 'N3');
});

test('새 장이 안 들어가는 좁은 틈에는 겹쳐 놓지 않고 가장 가까운 빈자리로 간다 (12-19: 붙이기에서 옆 장과 겹쳤다)', async () => {
  const { dropAt } = await import('../../apps/web/js/cabelev.js');
  const two = [{ s0: 1000, s1: 1800, y0: 1400, y1: 2100 }, { s0: 2000, s1: 2800, y0: 1400, y1: 2100 }]; // 틈 200
  assert.equal(dropAt(two, 2200, 800, 1400, 700, 6000), 2800);
  assert.equal(dropAt(two, 1500, 800, 1400, 700, 6000), 200);
  assert.equal(dropAt(two, 2200, 800, 1400, 700, 3000), 200, '오른쪽 벽에 자리가 없으면 왼쪽');
});
