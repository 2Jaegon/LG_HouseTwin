// 맞춤장 추가 부품·검사 공간 (팀원 키트 1단계): 서버가 장 좌표(mm)로 준 부재를 기존 생성기가 그대로 그린다.
import test from "node:test";
import assert from "node:assert/strict";
import { layout } from "../../apps/web/js/cabinet.js";
import { addonPanelHtml, cylinderPose, motionAt, movesWith, VOLUME_HEX } from "../../apps/web/js/cabaddons.js";

const drawer = (extra = {}) => ({ kind: "drawer", mode: "new", outer_mm: { w: 600, h: 850, d: 600 },
  parts: { side_l: 18, side_r: 18, back: 0, filler_l: 0, filler_r: 0, end_l: 0, end_r: 0, counter: 30, toe_kick: 150, toe_recess: 50, drawers: 3 },
  finish: { front: "warmwhite_matte", body: "warmwhite_matte", top: "stone_white", handle: "steel" }, ...extra });
const ADDON = { addons: [{ id: "ad_1", addon: "04_drawer_box", host_id: "pl_1", mirror: false, origin_mm: [0, 0, 0], dimension_status: "demo" }],
  addon_parts: [
    { name: "ad_1:outer_rail_left", role: "addon", material: "steel", group: "fixed", addon_id: "ad_1", box: [-282, 186, -220, -269, 226, 280] },
    { name: "ad_1:box_bottom", role: "addon", material: "wood", group: "drawer", addon_id: "ad_1", box: [-269, 160, -220, 269, 172, 280] },
    { name: "ad_1:pipe", role: "addon", material: "steel", group: "fixed", addon_id: "ad_1", box: [-20, 300, -20, 20, 520, 20], cyl: { a: [0, 300, 0], b: [0, 520, 0], r: 20, inner_r: 16 } }],
  reserved_volumes: [{ id: "ad_1:hand_access", addon_id: "ad_1", name: "hand_access", kind: "service", role: "serviceEnvelope", purchasable: false, box: [-300, 150, 300, 300, 850, 1050] }],
  addon_motions: [{ addon_id: "ad_1", group: "drawer", type: "translation", axis: [0, 0, 1], travel_mm: 450, with: ["drawer1", "drawer1_handle"] }],
  addon_notes: [] };
const CATALOG = { enabled: true, note: "검사용 데모 치수예요.", addons: [
  { id: "04_drawer_box", title: "서랍 상자·레일", hosts: ["drawer", "base"], moves: true, dimension_status: "demo" },
  { id: "08_corner_carousel", title: "코너장 회전선반", hosts: ["corner"], moves: true, dimension_status: "demo" }] };

test("추가 부품은 기존 부재 뒤에 한 번씩만 붙고, 기존 앞판·손잡이는 그대로다", () => {
  const plain = layout(drawer()).parts, withAddon = layout(drawer(ADDON)).parts;
  assert.deepEqual(withAddon.slice(0, plain.length), plain);
  const added = withAddon.slice(plain.length);
  assert.deepEqual(added.map((p) => p.name), ["ad_1:outer_rail_left", "ad_1:box_bottom", "ad_1:pipe"]);
  assert.ok(added.every((p) => p.role === "addon" && p.addon_id === "ad_1"));
  assert.equal(withAddon.filter((p) => p.name === "drawer1").length, 1);
  assert.equal(added[0].box[3] - added[0].box[0], 13); // 서버가 준 mm 그대로: 늘이지 않는다
  assert.ok(!withAddon.some((p) => p.name.includes("hand_access"))); // 검사 공간은 부재가 아니다
});

test("450 mm 인출은 정확히 앞쪽(+z) 0.45 m다", () => {
  const m = ADDON.addon_motions[0];
  assert.deepEqual(motionAt(m, 1), { type: "translation", offset: [0, 0, 0.45] });
  assert.deepEqual(motionAt(m, 0.5).offset, [0, 0, 0.225]);
  assert.deepEqual(motionAt(m, 7).offset, [0, 0, 0.45]); // 범위를 넘지 않는다
  assert.deepEqual(motionAt(m, -1).offset, [0, 0, 0]);
  const turn = motionAt({ type: "rotation", axis: [0, 1, 0], pivot_mm: [-300, 60, 360], angle_deg: -110 }, 1);
  assert.equal(turn.type, "rotation"); assert.deepEqual(turn.pivot, [-0.3, 0.06, 0.36]); assert.deepEqual(turn.axis, [0, 1, 0]);
  assert.ok(Math.abs(turn.angle + 110 * Math.PI / 180) < 1e-9);
});

test("움직이는 부재: 그 부품의 가동 그룹과 같이 움직이기로 한 기존 앞판·손잡이만", () => {
  const m = ADDON.addon_motions[0];
  assert.equal(movesWith(m, { addon: "ad_1", addonGroup: "drawer" }), true);
  assert.equal(movesWith(m, { addon: "ad_1", addonGroup: "fixed" }), false); // 레일은 장에 붙어 있다
  assert.equal(movesWith(m, { cabPart: "drawer1" }), true);
  assert.equal(movesWith(m, { cabPart: "drawer1_handle" }), true);
  assert.equal(movesWith(m, { cabPart: "drawer2" }), false);
  assert.equal(movesWith(m, { addon: "ad_2", addonGroup: "drawer" }), false);
});

test("관은 두 끝점으로 길이·방향·가운데를 정한다 (m)", () => {
  const p = cylinderPose({ a: [0, 300, 0], b: [0, 520, 0], r: 20 });
  assert.deepEqual(p, { center: [0, 0.41, 0], length: 0.22, radius: 0.02, dir: [0, 1, 0] });
  const slant = cylinderPose({ a: [0, 0, 0], b: [300, 400, 0], r: 8 });
  assert.equal(slant.length, 0.5); assert.deepEqual(slant.dir, [0.6, 0.8, 0]);
});

test("개발용 패널: 이 장에 붙일 수 있는 부품만, 데모라는 말과 함께", () => {
  const html = addonPanelHtml({ cab: drawer(ADDON), catalog: CATALOG, view: { volumes: true, open: 1 } });
  assert.match(html, /추가 부품 \(개발용 데모\)/); assert.match(html, /검사용 데모 치수/); assert.match(html, /구매 목록에 들어가지 않아요/);
  assert.match(html, /data-ad-toggle="04_drawer_box"[^>]*checked/); assert.doesNotMatch(html, /08_corner_carousel/);
  assert.match(html, /data-ad-volumes[^>]*checked/); assert.match(html, /data-ad-open[^>]*checked/);
  assert.match(html, /검사 공간 1곳/);
  const off = addonPanelHtml({ cab: drawer(), catalog: CATALOG, view: {} });
  assert.match(off, /data-ad-toggle="04_drawer_box"/); assert.doesNotMatch(off, /data-ad-toggle="04_drawer_box"[^>]*checked/);
  assert.doesNotMatch(off, /data-ad-volumes/); // 붙인 것이 없으면 보기 단추도 없다
});

test("꺼진 서버: 붙인 부품이 없으면 패널이 없고, 있으면 보기만 된다", () => {
  const closed = { ...CATALOG, enabled: false };
  assert.equal(addonPanelHtml({ cab: drawer(), catalog: closed, view: {} }), "");
  assert.equal(addonPanelHtml({ cab: { kind: "wall", outer_mm: { w: 600, h: 700, d: 350 } }, catalog: CATALOG, view: {} }), ""); // 붙일 부품이 없는 장
  const html = addonPanelHtml({ cab: drawer({ ...ADDON, addon_notes: ["<b>표본 치수가 장보다 커요</b>"] }), catalog: closed, view: {} });
  assert.match(html, /data-ad-toggle="04_drawer_box"[^>]*disabled/); assert.match(html, /data-ad-volumes/);
  assert.match(html, /&lt;b&gt;표본 치수가 장보다 커요/);
});

test("검사 공간 종류마다 표시 색이 있다", () => {
  for (const k of ["service", "airflow", "utility", "appliance_opening", "operation", "mechanism", "heat_steam", "structure", "cutout_template"]) assert.match(VOLUME_HEX[k], /^#[0-9a-f]{6}$/i);
});
