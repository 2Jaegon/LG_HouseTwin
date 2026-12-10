// 3D로 만드는 동안 보여 주는 그림: 모형 작업대 위 도면을 스캐너 갠트리가 지나가면 그 뒤로 벽이 올라오고,
// 마지막에 창과 가전이 자리에 내려앉는다. 게이지와 같은 진행값(0~1) 하나로 모든 부품이 움직인다.
// 그림은 Anatomy 아이소메트릭 키트(vendor/anatomy)로 그린다. 판정·계산과는 상관없는 보여 주기용이다.
import * as k from "../vendor/anatomy/iso-kit.js";
import { planeMatrix } from "./letterfold.js";

const W = 640, H = 420;
const PLATE = { x: -122, y: -92, w: 244, d: 184, r: 8 };
const PLATE_H = 10, FOOT_H = 5;
const SHEET = { x: -98, y: -68, w: 196, d: 136, r: 1 };
// 방: 뒤 두 벽은 높게, 앞 두 벽은 낮게 잘라(모형 집처럼) 안이 보이게
const R = { x0: -84, x1: 84, y0: -56, y1: 56 }, T = 4, WALL_H = 44, CUT_H = 9;
const DOOR = [30, 54]; // 앞 벽 현관 자리
const GZ = WALL_H + 20; // 갠트리 가로대 높이
const RAIL_Y = [-80, 80];
const X_PARK = -106, X_END = 102;

const P = k.fitProjection(
  [...k.boxCorners(PLATE, -PLATE_H - FOOT_H, 0), [X_END, RAIL_Y[0], GZ + 8], [X_PARK, RAIL_Y[0], GZ + 8], [X_END, RAIL_Y[1], GZ + 8]],
  W, H, { pad: 18, azimuth: 45 },
);
const at = (p) => k.iso(p, P);
const S = (paths, style) => k.solidSvg(paths, style);
const L = (d, style) => k.lineSvg(d, style);
const D = (pts, style) => k.dotsSvg(pts, style);
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const ease = (t) => { t = clamp(t); return t * t * (3 - 2 * t); };
const depth = (plan) => k.depthOf([plan.x + plan.w / 2, plan.y + plan.d / 2, 0], P);
const box = (x, y, w, d) => ({ x, y, w, d, r: 0 });

// ---- 접힌 편지: 홈 화면이 세 번 접혀 날아와(letterfold.js) 작업대에 내려앉은 뒤 위 날개, 아래 날개 순서로 펼쳐져 도면 종이가 된다 ----
const THIRD = SHEET.d / 3, HINGE = [SHEET.y + THIRD, SHEET.y + 2 * THIRD];
const PAPER_Z = 0.5, LETTER_Z = PAPER_Z + 0.6; // 접힌 위 날개 높이 (letter()와 같게)
export const UNFOLD_SEC = 1.3;
/** 내려앉은 뒤 t초: 위·아래 날개 각도(π = 접힘, 0 = 평평)와 도면 선이 보이는 정도 */
export function unfoldAt(t) {
  const f = t / UNFOLD_SEC;
  return { top: Math.PI * (1 - ease(f / 0.45)), bottom: Math.PI * (1 - ease((f - 0.4) / 0.45)), plan: ease((f - 0.8) / 0.2) };
}
/** 접힌 편지 윗면의 왼쪽 위·오른쪽 위·왼쪽 아래 (그림 좌표). 날아오는 편지가 이 자리에 맞춰 내려앉는다 */
export function letterCorners() {
  const x0 = SHEET.x, x1 = SHEET.x + SHEET.w;
  return { tl: at([x0, HINGE[0], LETTER_Z]), tr: at([x1, HINGE[0], LETTER_Z]), bl: at([x0, HINGE[1], LETTER_Z]) };
}
/** 편지가 다 펼쳐지기 전에는 스캐너가 출발하지 않게 그림 진행값을 도면이 들어오는 구간에 묶어 둔다 */
export const sceneProgress = (q, landed) => (landed ? q : Math.min(q, 0.08)); // 0.08 아래면 스캐너 빛도 꺼져 있다

// LG 공식 로고(img/lg-logo.svg, 709:312)와 얼굴 마크(img/lg-mark.svg). F(a, b)는 그림을 놓을 면 위 3D 점: 이미지 가로 a, 세로 b
const LOGO = { href: "img/lg-logo.svg", ratio: 312.25 / 709 }, MARK = { href: "img/lg-mark.svg", ratio: 1 };
const COVER_W = 52; // 편지 겉면 로고 너비 (그림 단위)
/** 편지 겉면 로고가 접힌 편지에서 차지하는 너비·높이 비율. 날아오는 편지(letterfold.js)도 같은 비율로 그린다 */
export const COVER = { w: COVER_W / SHEET.w, h: (COVER_W * LOGO.ratio) / THIRD, ratio: LOGO.ratio };
const folded = (a, s) => [a, HINGE[0] + s, LETTER_Z]; // 접힌 위 날개 겉면 위 점 (flap()에서 th = π)
/** 접힌 편지 겉면 로고의 왼쪽 위·오른쪽 위·왼쪽 아래 (그림 좌표) */
export function letterLogo() {
  const a0 = -COVER_W / 2, b0 = (THIRD - COVER_W * LOGO.ratio) / 2;
  return { tl: at(folded(a0, b0)), tr: at(folded(a0 + COVER_W, b0)), bl: at(folded(a0, b0 + COVER_W * LOGO.ratio)) };
}
function logoOn(F, a0, b0, w, { href, ratio } = LOGO) {
  const o = at(F(a0, b0)), m = planeMatrix(o, at(F(a0 + 1, b0)), at(F(a0, b0 + 1)));
  return `<image class="mk-logo" href="${href}" width="${w}" height="${(w * ratio).toFixed(3)}" transform="matrix(${m.map((v) => +v.toFixed(4)).join(" ")})"/>`;
}

// ---- 벽: 갠트리가 지나간 자리부터 올라오게 길이 방향으로 잘라 둔다 ----
function chunks(plan, axis, size, height) {
  const out = [], len = axis === "x" ? plan.w : plan.d, n = Math.max(1, Math.round(len / size));
  for (let i = 0; i < n; i++) {
    const a = (len / n) * i, b = (len / n) * (i + 1);
    const c = axis === "x" ? box(plan.x + a, plan.y, b - a, plan.d) : box(plan.x, plan.y + a, plan.w, b - a);
    // 뒤쪽 높은 두 벽은 길어서 중심 깊이로 줄 세우면 앞의 가전을 덮는다. 먼저 그린다
    out.push({ plan: c, height, cx: c.x + c.w / 2, back: (axis === "x" && plan.y === R.y0) || (axis === "y" && plan.x === R.x0) });
  }
  return out;
}
const WALLS = [
  ...chunks(box(R.x0, R.y0, R.x1 - R.x0, T), "x", 21, WALL_H),                 // 뒤 긴 벽
  ...chunks(box(R.x0, R.y0 + T, T, R.y1 - R.y0 - T), "y", 112, WALL_H),        // 뒤 왼쪽 벽
  ...chunks(box(8, R.y0 + T, T, 30), "y", 30, WALL_H),                          // 주방·거실 사이 벽 (가운데에 문)
  ...chunks(box(8, R.y0 + 54, T, 16), "y", 16, WALL_H),
  ...chunks(box(R.x0 + T, R.y1 - T, DOOR[0] - R.x0 - T, T), "x", 22, CUT_H),   // 앞 긴 벽
  ...chunks(box(DOOR[1], R.y1 - T, R.x1 - T - DOOR[1], T), "x", 30, CUT_H),
  ...chunks(box(R.x1 - T, R.y0 + T, T, R.y1 - R.y0 - 2 * T), "y", 104, CUT_H), // 앞 오른쪽 벽
];
const WINDOW = { x0: 34, x1: 72, z0: 16, z1: 36 }; // 뒤 긴 벽 거실 쪽 창

// ---- 가전·가구: 마지막 단계에 위에서 내려앉는다 ----
const FRIDGE = box(R.x0 + T + 1, R.y0 + T + 1, 17, 15);
const COUNTER = box(FRIDGE.x + FRIDGE.w + 1, R.y0 + T + 1, 46, 13);
const TV = box(36, R.y0 + T + 1, 32, 7);
const SOFA = box(40, 26, 34, 12);
const RUG = box(30, -24, 46, 36);

function fridge(z) {
  const o = [], f = FRIDGE, top = z + 40, front = f.y + f.d, seam = f.x + f.w * 0.52;
  o.push(S(k.slabOf(f, z, 40, P, 3, 0.5), { tone: "hi", lit: true, crease: "lo" }));
  o.push(L(k.pathOf([at([seam, front, z + 1]), at([seam, front, top - 1])]), { tone: "lo" })); // 양문 사이
  o.push(L(k.pathOf([at([f.x, front, z + 14]), at([f.x + f.w, front, z + 14])]), { tone: "faint" }));
  for (const hx of [seam - 1.6, seam + 1.6]) o.push(L(k.pathOf([at([hx, front, z + 20]), at([hx, front, z + 30])]), { tone: "mid", free: true }));
  o.push(D([at([f.x + f.w - 2.5, front, top - 4])], { size: 0.7, tone: "lit" }));
  return o.join("");
}
function counter(z) {
  const o = [], c = COUNTER, top = z + 17, front = c.y + c.d - 0.4;
  o.push(S(k.slabOf(k.insetPlan(c, 0.4), z, 15.5, P, 2, 0.3), { tone: "mid" }));
  for (const x of [c.x + 14, c.x + 30]) o.push(L(k.pathOf([at([x, front, z]), at([x, front, z + 15.5])]), { tone: "lo" })); // 문짝 이음
  o.push(L(k.pathOf([at([c.x + 30, front, z + 12]), at([c.x + c.w - 0.4, front, z + 12])]), { tone: "faint" })); // 식기세척기 손잡이 홈
  o.push(S(k.slabOf(box(c.x - 0.6, c.y, c.w + 1.2, c.d + 1), z + 15.5, 1.5, P, 2, 0.3), { tone: "mid" }));
  o.push(L(k.planOutline({ x: c.x + 4, y: c.y + 3, w: 10, d: 7, r: 1.5 }, top, P, 4), { tone: "mid" })); // 싱크
  o.push(D([at([c.x + 9, c.y + 2.2, top])], { size: 0.6 }));
  for (const [x, y] of [[c.x + 26, c.y + 4.5], [c.x + 33, c.y + 4.5], [c.x + 29.5, c.y + 9]]) o.push(L(k.ring(x, y, 2.2, top, P, 18), { tone: "lo" })); // 인덕션
  return o.join("");
}
function tv(z) {
  const o = [], t = TV;
  o.push(S(k.slabOf(t, z, 7, P, 2, 0.4), { tone: "mid" }));
  o.push(L(k.pathOf([at([t.x + t.w / 2, t.y + t.d, z]), at([t.x + t.w / 2, t.y + t.d, z + 7])]), { tone: "lo" }));
  o.push(S(k.slabOf(box(t.x + 4, t.y + 1.5, t.w - 8, 1.6), z + 7, 14, P, 2), { tone: "hi", crease: "none" }));
  return o.join("");
}
function sofa(z) {
  const o = [], s = SOFA;
  o.push(S(k.slabOf(box(s.x, s.y + 8, s.w, 4), z, 12, P, 2, 0.6), { tone: "mid" })); // 등받이
  o.push(S(k.slabOf({ ...box(s.x, s.y, s.w, 9), r: 1.5 }, z, 6, P, 3, 0.6), { tone: "mid" }));
  o.push(L(k.lineOnTop([s.x + s.w / 2, s.y], [s.x + s.w / 2, s.y + 9], z + 6, P), { tone: "faint" }));
  for (const x of [s.x, s.x + s.w - 4]) o.push(S(k.slabOf({ ...box(x, s.y, 4, 12), r: 1.2 }, z, 9, P, 3, 0.5), { tone: "mid" }));
  return o.join("");
}
const FURNITURE = [
  { plan: FRIDGE, draw: fridge, at: 0.84 },
  { plan: COUNTER, draw: counter, at: 0.865 },
  { plan: TV, draw: tv, at: 0.89 },
  { plan: SOFA, draw: sofa, at: 0.91 },
];

// ---- 고정 부품: 받침판, 다리, 눈금자, 이름판, 레일 ----
function bench() {
  const o = [`<path class="iso-halo" d="${k.haloOf(PLATE, -PLATE_H - FOOT_H, PLATE_H, P)}"/>`];
  const feet = k.corners(PLATE, 22).sort((a, b) => k.depthOf([...a, 0], P) - k.depthOf([...b, 0], P));
  for (const [x, y] of feet) {
    o.push(S(k.cylinder(x, y, 7, -PLATE_H - FOOT_H, 1.6, P, 28), { tone: "lo" }));
    o.push(S(k.cylinder(x, y, 5.4, -PLATE_H - FOOT_H + 1.6, FOOT_H - 1.6, P, 28), { tone: "mid" }));
  }
  o.push(S(k.slabOf(PLATE, -PLATE_H, PLATE_H, P, 8, 1.6), { tone: "mid" }));
  o.push(L(k.planOutline(k.insetPlan(PLATE, 5), 0, P), { tone: "lo" }));
  const screws = k.corners(PLATE, 10);
  o.push(L(screws.map(([x, y]) => k.ring(x, y, 2.2, 0, P, 16)).join(""), { tone: "lo" }));
  o.push(D(screws.map(([x, y]) => at([x, y, 0])), { size: 0.5 }));
  // 앞쪽 눈금자
  const strip = { x: -96, y: PLATE.y + PLATE.d - 13, w: 192, d: 6, r: 1 };
  o.push(S(k.slabOf(strip, 0, 0.6, P, 3), { tone: "lo", crease: "none" }));
  const ticks = k.topTicks(strip.x + 4, strip.x + strip.w - 4, 4, 5, strip.y, 0.6, [1.8, 3.4], P);
  o.push(L(ticks.minor, { tone: "lo" }), L(ticks.major, { tone: "mid" }));
  o.push(D([at([strip.x + 2, strip.y + 3, 0.6]), at([strip.x + strip.w - 2, strip.y + 3, 0.6])], { size: 0.45 }));
  // 오른쪽 이름판
  const tag = { x: PLATE.x + PLATE.w - 20, y: -30, w: 12, d: 60, r: 1.5 };
  o.push(S(k.slabOf(tag, 0, 0.8, P, 3, 0.3), { tone: "lo" }));
  for (const dx of [4, 7]) o.push(L(k.lineOnTop([tag.x + dx, tag.y + 30], [tag.x + dx, tag.y + tag.d - 6], 0.8, P), { tone: "faint", free: true }));
  o.push(logoOn((a, b) => [tag.x + 9.6 - b, tag.y + 5 + a, 0.8], 0, 0, 7.2, MARK)); // 이름판 글씨와 같은 방향
  o.push(k.faceTextSvg(k.topMatrix([tag.x + 9, tag.y + 15], 0.8, P, "y"), "LG BUILT-IN", { size: 2.6, tone: "mid" }));
  o.push(D([at([tag.x + 6, tag.y + 2, 0.8]), at([tag.x + 6, tag.y + tag.d - 2, 0.8])], { size: 0.4 }));
  // 레일 두 줄과 끝 멈춤쇠
  for (const y of RAIL_Y) {
    o.push(S(k.slabOf({ x: -112, y: y - 2.5, w: 224, d: 5, r: 1 }, 0, 3, P, 3, 0.4), { tone: "mid" }));
    for (const x of [-115, 112]) o.push(S(k.slabOf({ x, y: y - 4, w: 3, d: 8, r: 0.8 }, 0, 6, P, 2, 0.4), { tone: "mid" }));
    o.push(D([-100, -50, 0, 50, 100].map((x) => at([x, y, 3])), { size: 0.4, tone: "lo" }));
  }
  return o.join("");
}

// 도면 종이: 처음엔 작업대 앞에서 미끄러져 들어온다
function sheet() {
  const o = [];
  o.push(S(k.slabOf(SHEET, 0, 0.5, P, 2), { tone: "lo", crease: "none" }));
  o.push(L(k.planOutline(k.insetPlan(SHEET, 4), 0.5, P, 2), { tone: "faint" }));
  const walls = [[R.x0, R.y0, R.x1, R.y0], [R.x0, R.y0, R.x0, R.y1], [R.x0, R.y1, DOOR[0], R.y1], [DOOR[1], R.y1, R.x1, R.y1],
    [R.x1, R.y0, R.x1, R.y1], [10, R.y0, 10, -22], [10, -2, 10, 14]];
  o.push(L(walls.map(([a, b, c, d]) => k.lineOnTop([a, b], [c, d], 0.5, P)).join(""), { tone: "mid" }));
  // 치수선 두 줄과 끝점
  o.push(L(k.lineOnTop([R.x0, R.y0 - 7], [R.x1, R.y0 - 7], 0.5, P), { tone: "lo" }));
  o.push(L(k.lineOnTop([R.x0 - 7, R.y0], [R.x0 - 7, R.y1], 0.5, P), { tone: "lo" }));
  o.push(D([[R.x0, R.y0 - 7], [R.x1, R.y0 - 7], [R.x0 - 7, R.y0], [R.x0 - 7, R.y1]].map(([x, y]) => at([x, y, 0.5])), { size: 0.55 }));
  // 현관문 여닫이 호와 문짝
  const r = DOOR[1] - DOOR[0];
  const arc = Array.from({ length: 12 }, (_, i) => { const a = (i / 11) * Math.PI / 2; return [DOOR[0] + r * Math.cos(a), R.y1 - r * Math.sin(a)]; });
  o.push(L(k.onTop(arc, 0.5, P), { tone: "lo" }));
  o.push(L(k.lineOnTop([DOOR[0], R.y1], [DOOR[0], R.y1 - r], 0.5, P), { tone: "mid" }));
  o.push(logoOn((a, b) => [a, b, PAPER_Z], 79, 57.6, 13)); // 도면 오른쪽 아래 표제란 자리
  return o.join("");
}

// 바닥: 벽이 다 서면 마루·타일 결이 떠오른다
function floor(alpha) {
  if (alpha <= 0.02) return "";
  const o = [`<g opacity="${alpha.toFixed(2)}">`];
  const inner = box(R.x0 + T, R.y0 + T, R.x1 - R.x0 - 2 * T, R.y1 - R.y0 - 2 * T);
  o.push(S(k.slabOf(inner, 0.5, 0.6, P, 2), { tone: "faint", crease: "none", flat: true }));
  const planks = [];
  for (let y = R.y0 + T + 6; y < R.y1 - T; y += 6) planks.push(k.lineOnTop([12, y], [R.x1 - T, y], 1.1, P));
  o.push(L(planks.join(""), { tone: "faint" }));
  const tiles = [];
  for (let x = R.x0 + T + 10; x < 8; x += 10) tiles.push(k.lineOnTop([x, R.y0 + T], [x, R.y1 - T], 1.1, P));
  for (let y = R.y0 + T + 10; y < R.y1 - T; y += 10) tiles.push(k.lineOnTop([R.x0 + T, y], [8, y], 1.1, P));
  o.push(L(tiles.join(""), { tone: "faint" }));
  o.push(S(k.slabOf({ ...RUG, r: 2 }, 1.1, 0.5, P, 3), { tone: "lo", crease: "none" }));
  o.push(L(k.planOutline(k.insetPlan({ ...RUG, r: 2 }, 2.5), 1.6, P, 3), { tone: "faint" }));
  o.push("</g>");
  return o.join("");
}

// 뒤 긴 벽 안쪽 면에 창. 벽이 올라온 만큼만 보인다
function windowOn(h) {
  const top = Math.min(WINDOW.z1, h);
  if (top <= WINDOW.z0 + 1) return "";
  const y = R.y0 + T + 0.05, { x0, x1, z0 } = WINDOW, mid = (x0 + x1) / 2;
  const quad = (a, b, c, d) => k.pathOf([at([a, y, c]), at([b, y, c]), at([b, y, d]), at([a, y, d])], true);
  return `<path class="mk-glass" d="${quad(x0, x1, z0, top)}"/>`
    + L(quad(x0, x1, z0, top), { tone: "mid" })
    + L(k.pathOf([at([mid, y, z0]), at([mid, y, top])]), { tone: "lo" });
}

// ---- 갠트리: 레일 위 두 기둥과 가로대, 가운데 스캐너 머리 ----
const POST = (y) => ({ x: -3, y: y - 3, w: 6, d: 6, r: 1 });
function gantryBack() {
  const o = [], y = RAIL_Y[0];
  o.push(S(k.slabOf({ x: -7, y: y - 5, w: 14, d: 10, r: 1.5 }, 3, 5, P, 3, 0.5), { tone: "mid" }));
  o.push(S(k.slabOf(POST(y), 8, GZ - 8, P, 3, 0.4), { tone: "mid", inner: L(k.sideSeam(POST(y), GZ * 0.55, P, 3), { tone: "faint" }) }));
  return o.join("");
}
function gantryFront() {
  const o = [], y = RAIL_Y[1];
  o.push(S(k.slabOf({ x: -7, y: y - 5, w: 14, d: 10, r: 1.5 }, 3, 5, P, 3, 0.5), { tone: "mid" }));
  o.push(D([at([-4, y + 5, 8]), at([4, y + 5, 8])], { size: 0.45 }));
  o.push(S(k.slabOf(POST(y), 8, GZ - 8, P, 3, 0.4), { tone: "mid", inner: L(k.sideSeam(POST(y), GZ * 0.55, P, 3), { tone: "faint" }) }));
  o.push(S(k.cylinder(0, y + 7.6, 2.6, 3, 5, P, 20), { tone: "mid" })); // 손잡이 노브
  o.push(L(k.knurl(0, y + 7.6, 2.6, 3, 8, 18, P), { tone: "lo" }));
  const bar = { x: -4, y: RAIL_Y[0] - 4, w: 8, d: RAIL_Y[1] - RAIL_Y[0] + 8, r: 1 };
  o.push(S(k.slabOf(bar, GZ, 6, P, 3, 0.5), { tone: "mid" }));
  o.push(L(k.lineOnTop([0, bar.y + 6], [0, bar.y + bar.d - 6], GZ + 6, P), { tone: "faint" }));
  o.push(D([bar.y + 6, bar.y + bar.d - 6].map((yy) => at([0, yy, GZ + 6])), { size: 0.45 }));
  return o.join("");
}
// 스캐너 빛: 렌즈에서 바닥으로 퍼지는 원뿔. 본 화면 도면의 시야 부채꼴처럼 렌즈 가까이 진하고 멀어질수록 옅어진다 (테두리 선 없이)
const LENS_Z = GZ - 15, SPOT = { rx: 13, ry: 30, z: 0.8 };
function hull(pts) { // 화면 좌표 볼록 껍질 (원뿔 옆모습 = 꼭짓점 + 바닥 타원)
  const a = [...pts].sort((p, q) => p[0] - q[0] || p[1] - q[1]);
  const cross = (o, p, q) => (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0]);
  const half = (list) => list.reduce((h, p) => { while (h.length > 1 && cross(h[h.length - 2], h[h.length - 1], p) <= 0) h.pop(); h.push(p); return h; }, []);
  const lo = half(a), up = half(a.reverse());
  return [...lo.slice(0, -1), ...up.slice(0, -1)];
}
function beam() {
  const ring = Array.from({ length: 48 }, (_, i) => { const t = (i / 48) * Math.PI * 2; return at([SPOT.rx * Math.cos(t), SPOT.ry * Math.sin(t), SPOT.z]); });
  const apex = at([0, 0, LENS_Z]), foot = at([0, 0, SPOT.z]), far = ring.reduce((m, p) => (Math.hypot(p[0] - apex[0], p[1] - apex[1]) > Math.hypot(m[0] - apex[0], m[1] - apex[1]) ? p : m));
  const stop = (o, a) => `<stop offset="${o}" style="stop-color:var(--anatomy-lit);stop-opacity:${a}"/>`;
  const f = (v) => v.toFixed(1);
  return `<defs>
      <linearGradient id="mkBeam" gradientUnits="userSpaceOnUse" x1="${f(apex[0])}" y1="${f(apex[1])}" x2="${f(far[0])}" y2="${f(far[1])}">${stop(0, 0.62)}${stop(0.35, 0.3)}${stop(0.75, 0.08)}${stop(1, 0)}</linearGradient>
      <radialGradient id="mkSpot" gradientUnits="userSpaceOnUse" cx="${f(foot[0])}" cy="${f(foot[1])}" r="${f(Math.hypot(far[0] - foot[0], far[1] - foot[1]))}">${stop(0, 0.24)}${stop(0.55, 0.08)}${stop(1, 0)}</radialGradient>
    </defs>
    <path class="mk-spot" d="${k.pathOf(ring, true)}" fill="url(#mkSpot)"/>
    <path class="mk-beam" d="${k.pathOf(hull([apex, ...ring]), true)}" fill="url(#mkBeam)"/>`;
}
function head() {
  const o = [];
  o.push(`<g class="mk-laser">${beam()}</g>`);
  o.push(S(k.slabOf({ x: -7, y: -8, w: 14, d: 16, r: 2 }, GZ - 9, 9, P, 4, 0.6), { tone: "hi", crease: "lo" }));
  o.push(L(k.planOutline({ x: -4.5, y: -5.5, w: 9, d: 11, r: 1.2 }, GZ, P, 3), { tone: "faint" }));
  o.push(S(k.cylinder(0, 0, 3.6, GZ - 13, 4, P, 28, 0.3), { tone: "mid" }));
  o.push(`<g class="mk-lens">${S(k.cylinder(0, 0, 2.2, LENS_Z, 2, P, 24), { tone: "lit", lit: true, crease: "none" })}</g>`);
  o.push(D([at([5, 8, GZ])], { size: 0.8, tone: "lit" }));
  return o.join("");
}

// 접힌 편지가 펼쳐지는 모습. 날개 하나는 경첩(hy)에서 s만큼 떨어진 점이 각도 th만큼 들린다 (dir: 펼친 쪽 y 방향)
function flap(hy, dir, th, z, logo) {
  const F = (a, s) => [a, hy + dir * s * Math.cos(th), z + s * Math.sin(th)];
  const quad = k.pathOf([at(F(SHEET.x, 0)), at(F(SHEET.x + SHEET.w, 0)), at(F(SHEET.x + SHEET.w, THIRD)), at(F(SHEET.x, THIRD))], true);
  const outside = th > Math.PI / 2; // 접힌 쪽이 위로 보이면 편지 겉면
  const lw = COVER_W, lh = lw * LOGO.ratio;
  return `<path class="mk-paper${outside ? " out" : ""}" d="${quad}"/>` + L(quad, { tone: "mid" })
    + (logo && outside ? logoOn(F, -lw / 2, (THIRD - lh) / 2, lw) : "");
}
function letter(st) {
  const mid = box(SHEET.x, HINGE[0], SHEET.w, THIRD);
  const top = flap(HINGE[0], -1, st.top, PAPER_Z + 0.6 * (st.top / Math.PI), true);
  const bottom = flap(HINGE[1], 1, st.bottom, PAPER_Z + 0.3 * (st.bottom / Math.PI), false);
  // 위 날개가 아직 들려 있으면 아래 날개 위에 있고, 다 펼쳐진 뒤에 일어서는 아래 날개는 앞에 있다
  return S(k.slabOf(mid, 0, PAPER_Z, P, 2), { tone: "lo", crease: "none" }) + (st.top > 0.001 ? bottom + top : top + bottom);
}

/** host 안에 그림을 그리고 {set(0~1), finish(), destroy()}를 돌려준다. 진행값이 그대로 갠트리 위치와 벽 높이가 된다. */
export function createScene(host, { letter: asLetter = false } = {}) {
  host.innerHTML = k.figureSvg({
    width: W, height: H, className: "mk-fig",
    label: "작업대 위 도면을 스캐너가 지나가면 그 뒤로 벽이 올라오고, 마지막에 창과 가전이 자리에 놓이는 그림",
    body: [
      bench(),
      `<g data-part="sheet">${sheet()}</g>`,
      `<g data-part="letter"></g>`,
      `<g data-part="gback">${gantryBack()}</g>`,
      `<g data-part="floor"></g>`,
      `<g data-part="room"></g>`,
      `<g data-part="gfront">${gantryFront()}<g data-part="head">${head()}</g></g>`,
    ],
  });
  const svg = host.querySelector("svg");
  const part = (n) => svg.querySelector(`[data-part="${n}"]`);
  const letterG = part("letter"), sheetG = part("sheet"), floorG = part("floor"), roomG = part("room"), gback = part("gback"), gfront = part("gfront"), headG = part("head");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let p = 0, shown = -1, frame = 0, done = false;
  const t0 = performance.now();
  // 편지로 시작하면: 내려앉기 전에는 작업대만, 내려앉으면(land) 펼쳐진 뒤에 스캐너가 출발한다. 멈췄던 만큼은 부드럽게 따라잡는다
  let landedAt = asLetter ? null : -Infinity, qv = 0, last = t0;

  const roomAt = (sx, q) => {
    const items = [];
    let backH = WALL_H, hasBack = false;
    for (const w of WALLS) {
      const h = w.height * ease((sx - w.cx) / 26);
      if (w.back && w.plan.y === R.y0 && w.cx > WINDOW.x0 - 12 && w.cx < WINDOW.x1 + 12) { backH = Math.min(backH, h); hasBack = true; }
      if (h > 0.4) items.push({ d: depth(w.plan), back: w.back, svg: S(k.slabOf(w.plan, 0, h, P, 2, 0.4), { tone: w.height === WALL_H ? "mid" : "lo" }) });
    }
    for (const f of FURNITURE) {
      const a = ease((q - f.at) / 0.06);
      if (a <= 0.01) continue;
      items.push({ d: depth(f.plan) + 0.01, svg: `<g opacity="${Math.min(1, a * 1.6).toFixed(2)}">${f.draw((1 - a) * 46)}</g>` });
    }
    items.sort((a, b) => (!!b.back - !!a.back) || (a.d - b.d)); // 뒤 긴 벽은 먼저, 그 안쪽 면에 창, 그다음 앞쪽부터
    const n = items.filter((i) => !!i.back).length;
    return items.slice(0, n).map((i) => i.svg).join("") + (hasBack ? windowOn(backH) : "") + items.slice(n).map((i) => i.svg).join("");
  };

  const draw = (now) => {
    const dt = Math.min(0.1, Math.max(0, (now - last) / 1000));
    last = now;
    let q = p;
    if (asLetter) {
      const st = landedAt == null ? null : unfoldAt((now - landedAt) / 1000);
      letterG.innerHTML = st && st.plan < 1 ? letter(st) : "";
      sheetG.setAttribute("opacity", st ? st.plan.toFixed(2) : "0");
      qv += (sceneProgress(p, !!st && st.plan >= 1) - qv) * (1 - Math.exp(-dt / 0.35));
      q = Math.min(qv, p);
    }
    // 0~12 %: 도면이 들어온다 · 12~80 %: 갠트리가 지나가며 벽이 선다 · 80~100 %: 창·가전이 놓인다
    if (!asLetter) {
      const slide = 1 - ease(q / 0.1);
      sheetG.setAttribute("transform", k.translateAlong(P, [0, slide * 70, 0]));
      sheetG.setAttribute("opacity", (1 - slide * 0.7).toFixed(2));
    }
    const sx = X_PARK + (X_END - X_PARK) * ease((q - 0.12) / 0.68);
    const g = k.translateAlong(P, [sx, 0, 0]);
    gback.setAttribute("transform", g);
    gfront.setAttribute("transform", g);
    const wob = still || done ? 0 : Math.sin((now - t0) / 700) * 22;
    headG.setAttribute("transform", k.translateAlong(P, [0, wob, 0]));
    svg.classList.toggle("mk-scanning", q > 0.08 && q < 0.82 && !done);
    const key = Math.round(q * 1000);
    if (key !== shown) {
      shown = key;
      floorG.innerHTML = floor(ease((q - 0.72) / 0.12));
      roomG.innerHTML = roomAt(sx, q);
    }
  };
  const tick = (now) => { draw(now); frame = requestAnimationFrame(tick); };
  frame = requestAnimationFrame(tick);
  return {
    set(v) { p = clamp(v); },
    land() { if (landedAt == null) landedAt = performance.now(); },
    finish() { done = true; svg.classList.add("mk-done"); },
    destroy() { cancelAnimationFrame(frame); host.innerHTML = ""; },
  };
}

export const ISO_CSS = k.ISO_CSS;
