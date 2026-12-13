// v2 가구 카탈로그 (apps/web/models/furniture2/catalog.json, 스키마 3). 문서: docs/furniture-v2.md
// 사진을 참고해 만든 일반 가구다 (브랜드·가격 없음). 치수·좌석 수는 기획 추정값이다.
// 편집기에서는 꾸미기 가구와 같은 모양(decor 항목)으로 쓴다: sku = "decor:<v2 id>". 크기(S·M·L)마다 모델이 따로 있다.
// 서버(core/furniture2.py)도 같은 파일을 읽어 치수로 벽·겹침 판정을 한다. 벽에 거는 가구는 서버 벽걸이 판정이 붙을 때까지 뺀다
// GLB 약속: m 단위, Y-up, 정면 +Z, 원점 = 바닥 외곽 가운데. 모델을 늘이지 않고 그대로 그린다

// 모델 폴더. 다른 곳(예: 저장소 밖 파일 서버)에 두면 config.js에서 window.LGB_FURN2로 바꾼다
export const F2_BASE = globalThis.window?.LGB_FURN2 || "models/furniture2/";

// 분류 → [이름, 편집기 묶음]. 이 순서대로 칩을 보여 준다. 상부장(cupboard)은 벽걸이만 있어 아직 칩이 안 나온다
const CATEGORY = [
  ["sofa", "소파", "furniture"], ["armchair", "라운지체어", "furniture"], ["chair", "의자", "furniture"],
  ["dining_table", "식탁", "furniture"], ["coffee_table", "테이블", "furniture"],
  ["tv_console", "TV장", "storage"], ["storage", "수납장", "storage"], ["cupboard", "상부장", "storage"], ["island", "아일랜드", "storage"],
];
const GROUP = Object.fromEntries(CATEGORY.map(([k, , g]) => [k, g]));
export const SIZE_LABEL = { s: "S", m: "M", l: "L" };
const SIZES = ["s", "m", "l"];

/** 카탈로그 항목 하나 → 편집기 가구 항목. 바닥에 놓지 못하는 것·모르는 분류는 null */
function toDecor(a, base) {
  const group = GROUP[a.category];
  if (!group || a.mounting !== "floor" || !SIZES.includes(a.size)) return null;
  const mm = a.dimensionsMm;
  const r1 = (v) => Math.round(Number(v) * 10) / 10;
  return {
    sku: `decor:${a.id}`, label: a.label, name: a.label, group, model: null,
    size_mm: { w: r1(mm.width), h: r1(mm.height), d: r1(mm.depth) },
    flat: false, presets: [], hang: false, listed: false, cab: null,
    v2: {
      id: a.id, category: a.category, variant: a.variant, size: a.size,
      glb: base + a.glb, thumb: base + a.thumbnail, motions: a.motions || [],
      seatLabel: a.seatLabel ?? null, householdLabel: a.householdLabel ?? null,
      materialSlots: a.materialSlots || [], finishPresets: a.finishPresets || [],
    },
  };
}

/** catalog.json → 편집기 가구 항목 목록 (카탈로그 순서). 스키마 3이 아니면 던진다 */
export function decorFromCatalog(catalog, base = F2_BASE) {
  if (catalog?.schemaVersion !== 3 || !Array.isArray(catalog.assets)) throw new Error("지원하지 않는 가구 카탈로그 스키마예요");
  return catalog.assets.map((a) => toDecor(a, base)).filter(Boolean);
}

/** 묶음(furniture·storage)에 있는 분류 칩 [{key, label}] (정해 둔 순서) */
export function categoriesOf(list, group) {
  const have = new Set(list.filter((d) => d.group === group).map((d) => d.v2.category));
  return CATEGORY.filter(([k, , g]) => g === group && have.has(k)).map(([key, label]) => ({ key, label }));
}

/** 형태마다 타일 하나: [{variant, category, label, thumb, sizes: {s, m, l}}] (카탈로그 순서). group·category로 거른다 */
export function variantsOf(list, { group = null, category = null } = {}) {
  const out = new Map();
  for (const d of list) {
    if ((group && d.group !== group) || (category && d.v2.category !== category)) continue;
    const key = `${d.v2.category}/${d.v2.variant}`;
    if (!out.has(key)) out.set(key, { variant: d.v2.variant, category: d.v2.category, label: d.label, thumb: d.v2.thumb, sizes: {} });
    out.get(key).sizes[d.v2.size] = d;
  }
  // 크기는 늘 S·M·L 순서로
  return [...out.values()].map((v) => ({ ...v, sizes: Object.fromEntries(SIZES.filter((s) => v.sizes[s]).map((s) => [s, v.sizes[s]])) }));
}

/** "폭×깊이×높이 mm" (정수 mm) */
export const dimsText = (d) => `${Math.round(d.size_mm.w)}×${Math.round(d.size_mm.d)}×${Math.round(d.size_mm.h)} mm`;

/** 카탈로그를 받아 항목 목록으로. 못 받으면 빈 목록 (편집기는 기본 가구만으로 계속) */
export async function loadFurniture2(base = F2_BASE, fetchImpl = globalThis.fetch) {
  try {
    const r = await fetchImpl(`${base}catalog.json`);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return decorFromCatalog(await r.json(), base);
  } catch (e) {
    console.warn("v2 가구 카탈로그를 못 불러왔어요", e);
    return [];
  }
}

// 3D 화면(viewer.js)이 sku로 모델·문 정보를 찾는다
const registry = new Map();
export function registerF2(list) { for (const d of list) registry.set(d.sku, d); }
/** v2 가구면 그 항목, 아니면 null */
export const f2Of = (sku) => registry.get(sku) ?? null;
let ready = null;
/** 카탈로그를 한 번만 받아 등록하고 목록을 돌려준다 (편집기 목록과 3D 화면이 같이 써도 한 번) */
export function ensureF2(base = F2_BASE, fetchImpl = globalThis.fetch) {
  ready ??= loadFurniture2(base, fetchImpl).then((list) => { registerF2(list); return list; });
  return ready;
}
