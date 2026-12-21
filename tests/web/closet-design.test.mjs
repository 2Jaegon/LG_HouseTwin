// 붙박이장 디자인 판: 고른 문에 맞는 손잡이만, 지금 고른 것 표시, 글은 이름·숫자만
import test from "node:test";
import assert from "node:assert/strict";
import { PRESETS, closetPanelHtml, elevation, focusKey, nextDesign, sameLook, shareable, wireClosetPanel } from "../../apps/web/js/closetdesign.js";

const front = { id: "warmwhite_matte", label: "웜화이트 무광", hex: "#F3EFE7", kind: "matte" };
const metal = { id: "black", label: "블랙", hex: "#262626", kind: "metal" };
const base = { door: "flat", open: "hinged", opens: ["hinged", "sliding"], handle: "bar_long", handles: ["bar_long", "bar_short", "edge", "groove", "knob", "push"],
  fits: { flat: ["bar_long", "push"], slim: ["edge"], shaker: ["knob", "push"], rib: ["push"], mirror: ["push"], glass: ["edge"] }, doors: 4, doors_min: 4, doors_max: 8, front, metal, custom: false };
const finishes = { panel: [front, { id: "walnut", label: "월넛", hex: "#6E4C34", kind: "wood" }, { id: "marble", label: "결 대리석", hex: "#eee", kind: "stone_veined" }],
  handle: [{ id: "steel", label: "스테인리스", hex: "#B9BBBC", kind: "metal" }, metal, { id: "brass", label: "골드", hex: "#B79A63", kind: "metal" }, { id: "push", label: "손잡이 없음", hex: null, kind: "none" }] };
const html = (d = {}, more = {}) => closetPanelHtml({ name: "붙박이장", size: { w: 2.4, h: 2.4, d: 0.6 }, d: { ...base, ...d }, tab: "door", finishes, count: 3, ...more });
const pane = (s, k) => s.split(`data-pane="${k}"`)[1].split('class="cab-page"')[0];

test("탭마다 한 기능: 추천 · 문 · 색 · 손잡이 · 자리", () => {
  const s = html();
  assert.deepEqual([...s.matchAll(/data-pane-tab="(\w+)"/g)].map((m) => m[1]), ["set", "door", "front", "handle", "spot"]);
  assert.equal((s.match(/role="tabpanel" data-pane="\w+">/g) || []).length, 1); // 고른 탭만 보인다
});

test("문 스타일 여섯 가지와 문짝 수를 고르고, 지금 것에 표시가 된다", () => {
  const p = pane(html({ door: "shaker" }), "door");
  assert.equal((p.match(/data-door="/g) || []).length, 6);
  assert.match(p, /data-door="shaker"[^>]*aria-pressed="true"/);
  assert.match(p, /4짝/);
  assert.match(p, /data-doors="3"[^>]*disabled/); // 문 한 짝이 너무 넓어지는 수는 못 고른다
  assert.match(p, /data-doors="5"(?![^>]*disabled)/);
});

test("스타일 그림에는 그 문에 달릴 손잡이를 그린다", () => {
  const knob = /<circle/;
  const art = (door) => pane(html({ door: "shaker", handle: "knob" }), "door").split(`data-door="${door}"`)[1].split("</button>")[0];
  assert.match(art("shaker"), knob);
  assert.doesNotMatch(art("mirror"), knob);
});

test("손잡이는 그 문에 달 수 있는 것만, 미닫이는 틀 색만 고른다", () => {
  assert.deepEqual([...pane(html({ door: "rib", handles: ["bar_long", "push"] }), "handle").matchAll(/data-handle="(\w+)"/g)].map((m) => m[1]), ["bar_long", "push"]);
  const slide = pane(html({ open: "sliding", handles: [], handle: null }), "handle");
  assert.doesNotMatch(slide, /data-handle=/);
  assert.equal((slide.match(/data-fpart="metal"/g) || []).length, 3); // '손잡이 없음'은 색이 아니다
});

test("좁은 장은 미닫이를 못 고른다", () => {
  assert.match(html({ opens: ["hinged"] }), /data-open="sliding"[^>]*disabled/);
  assert.doesNotMatch(html(), /data-open="sliding"[^>]*disabled/);
});

test("장이 여럿이고 서로 다를 때만 모두 같게 단추가 나온다", () => {
  assert.match(html(), /붙박이장 3개 모두 같게/);
  assert.doesNotMatch(html({}, { count: 1 }), /id="closetAll"/);
  assert.match(html({}, { same: true }), /id="closetAll"[^>]*disabled/);
  assert.doesNotMatch(html(), /id="closetReset"/);
  assert.match(html({ custom: true }), /id="closetReset"/);
});

test("보이는 글에 설명 문장이 없다 (설명은 title)", () => {
  const text = html({ custom: true }).replace(/<svg[\s\S]*?<\/svg>/g, "").replace(/<[^>]+>/g, "\n").split("\n").map((s) => s.trim()).filter(Boolean);
  for (const t of text) assert.ok(t.length <= 28, t);
});

test("여는 방식을 바꾸면 문짝 수는 폭에 맞게 다시 정한다", () => {
  assert.deepEqual(nextDesign({ door: "rib", doors: 6 }, { open: "sliding" }), { door: "rib", open: "sliding" });
  assert.deepEqual(nextDesign({ door: "rib", doors: 6 }, { front: "walnut" }), { door: "rib", doors: 6, front: "walnut" });
});

test("모두 같게는 문짝 수를 빼고 나눈다 (장마다 폭이 다르다)", () => {
  assert.deepEqual(shareable({ ...base, custom: true }), { door: "flat", open: "hinged", handle: "bar_long", front: "warmwhite_matte", metal: "black" });
  assert.equal(shareable({ ...base, front: { id: "hex_#2F5D62", hex: "#2F5D62", kind: "matte" } }).front, "hex_#2F5D62"); // 예전에 칠한 색도 나눠 준다
});

test("그림은 스타일·손잡이·색마다 다르다", () => {
  const seen = new Set();
  for (const door of ["flat", "slim", "shaker", "rib", "mirror", "glass"]) seen.add(elevation({ ...base, door }));
  for (const handle of ["bar_short", "edge", "groove", "knob", "push"]) seen.add(elevation({ ...base, handle }));
  seen.add(elevation({ ...base, open: "sliding", handle: null }));
  seen.add(elevation({ ...base, front: finishes.panel[1] }));
  assert.equal(seen.size, 13);
});

test("추천 조합은 실제 있는 마감 id만 쓴다", async () => {
  const { readFile } = await import("node:fs/promises");
  const all = JSON.parse(await readFile(new URL("../../data/finishes/cabinet_finishes.json", import.meta.url), "utf8"));
  for (const p of PRESETS) {
    assert.ok(all.panel.some((f) => f.id === p.design.front), p.name);
    assert.ok(all.handle.some((f) => f.id === p.design.metal), p.name);
  }
});

test("색이 다르면 같은 디자인이 아니고, 미닫이를 못 다는 좁은 장은 나머지가 같으면 같다", () => {
  const painted = (hex) => ({ ...base, front: { id: `hex_${hex}`, hex, kind: "matte" } });
  assert.equal(sameLook(painted("#2F5D62"), painted("#AA3322")), false);
  assert.equal(sameLook(painted("#2F5D62"), painted("#2F5D62")), true);
  const slide = { ...base, open: "sliding", handle: null };
  assert.equal(sameLook({ ...base, opens: ["hinged"] }, slide), true);
  assert.equal(sameLook(base, slide), false);
});

test("다시 그린 뒤 돌아갈 단추를 안다: 문짝 수는 값이 바뀌어도 같은 단추", () => {
  const b = (o) => ({ id: "", dataset: {}, attributes: [], getAttribute: () => null, ...o });
  assert.equal(focusKey(b({ id: "closetAll" })), "#closetAll");
  assert.equal(focusKey(b({ dataset: { doors: "5" }, getAttribute: () => "문짝 늘리기" })), '[aria-label="문짝 늘리기"]');
  assert.equal(focusKey(b({ attributes: [{ name: "class", value: "x" }, { name: "data-fpart", value: "front" }, { name: "data-fin", value: "walnut" }] })), '[data-fpart="front"][data-fin="walnut"]');
});

// 답이 오기 전까지 화면의 '고른 것' 표시는 옛것이다. 세이지 → 네이비 → 세이지를 빠르게 누르면 마지막 세이지가 빠졌다
test("저장하는 동안에는 골라져 보이는 것도 다시 고를 수 있다", () => {
  const tile = { dataset: { fpart: "front", fin: "sage_matte" }, classList: { contains: (k) => k === "on" } };
  const box = { querySelectorAll: (q) => (q === "[data-fpart]" ? [tile] : []), querySelector: (q) => (q === "#inspClose" ? {} : null) };
  const picks = []; let saving = false;
  wireClosetPanel(box, { tab() {}, pick: (p) => picks.push(p), busy: () => saving });
  tile.onclick();
  assert.deepEqual(picks, []); // 쉬고 있을 때는 이미 고른 것이라 저장하지 않는다
  saving = true; tile.onclick();
  assert.deepEqual(picks, [{ front: "sage_matte" }]);
});
