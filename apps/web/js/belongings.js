// 내 짐: 스캔에서 찾은 가구·가전, 우리 집 정보의 보유 가전, 치수로 만든 모의 가전을 집을 넘어 들고 다닌다.
// DOM 없음 (remodel.js가 쓴다). 로그인하면 계정에(/api/me/belongings), 아니면 이 브라우저에 둔다.
// 집에 놓은 짐은 꾸미기 가구(decor:<category>)로 놓이고 mine_id로 어떤 짐인지 남는다 (core/decor.py group 'mine').
// 테스트: tests/web/belongings.test.mjs

// 들고 갈 수 있는 스캔 물건 (싱크대·변기·욕조·벽난로·계단은 집에 붙은 것이라 뺀다). 이름은 스캔 물건 이름과 같게
export const KIND_KO = {
  refrigerator: "냉장고", dishwasher: "식기세척기", oven: "오븐", stove: "쿡탑", washer_dryer: "세탁기", television: "TV",
  sofa: "소파", table: "식탁", chair: "의자", bed: "침대", storage: "수납장",
};
export const APPLIANCE_KINDS = new Set(["refrigerator", "dishwasher", "oven", "stove", "washer_dryer", "television"]);

// 보유 가전 종류 (core/service_home.py CAT_KO) → 놓을 모양. 모양이 없는 종류(정수기·공기청정기·스타일러)는 짐으로 못 든다
const OWNED_SHAPE = {
  refrigerator: "refrigerator", kimchi_refrigerator: "refrigerator", freezer: "refrigerator", wine_cellar: "refrigerator",
  dishwasher: "dishwasher", oven: "oven", microwave: "oven", cooktop: "stove",
  washer: "washer_dryer", dryer: "washer_dryer", wash_tower: "washer_dryer", washer_dryer: "washer_dryer", tv: "television",
};
const OWNED_KO = { refrigerator: "냉장고", kimchi_refrigerator: "김치냉장고", freezer: "냉동고", wine_cellar: "와인셀러",
  dishwasher: "식기세척기", oven: "오븐", microwave: "전자레인지", cooktop: "인덕션", washer: "세탁기", dryer: "건조기",
  wash_tower: "워시타워", washer_dryer: "세탁건조기", tv: "TV" };

// 치수로 만드는 모의 가전 (사려는 다른 회사 제품 등). key는 고르는 칸 값, category는 놓을 모양
export const CUSTOM_KINDS = [
  ["fridge", "냉장고", "refrigerator"], ["kimchi", "김치냉장고", "refrigerator"], ["dishwasher", "식기세척기", "dishwasher"],
  ["oven", "오븐", "oven"], ["microwave", "전자레인지", "oven"], ["cooktop", "쿡탑", "stove"],
  ["washer", "세탁기", "washer_dryer"], ["dryer", "건조기", "washer_dryer"], ["tv", "TV", "television"],
].map(([key, label, category]) => ({ key, label, category }));

const MIN_MM = 50, MAX_MM = 5000, KEY = "ht.belongings.v1";
const r4 = (v) => Math.round(v * 10000) / 10000;

export const skuOf = (item) => `decor:${item.category}`;
export const isAppliance = (item) => APPLIANCE_KINDS.has(item.category);
export const newId = () => `b${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;

/** 스캔 물건 중 짐 후보. 같은 종류가 여럿이면 번호를 붙인다. taken = 이 집에서 이미 담음, hidden = 치움 */
// 집에 붙은 장: 도면 붙박이, 벽까지 늘린 장(scan_depth_m), 조리대·가전 칸이 잡힌 장, 묶인 장, 바닥에서 뜬 장 (서버 service_furniture_review와 같게)
const builtIn = (o, joined) => o.plan_builtin || o.scan_depth_m != null || o.lidar?.slot || o.lidar?.counter_height_m || joined.has(o.object_id)
  || (o.position && o.position[1] - o.bbox_m.h / 2 > 0.12);

/** 스캔 물건 중 짐 후보. 같은 종류가 여럿이면 번호를 붙인다. taken = 이 집에서 이미 담음, hidden = 치움.
 *  가구는 집에 붙은 장을 빼고, 가전은 붙박이여도 내 것일 수 있어 그대로 둔다. joined = 묶인 물건 id (room.joined_groups) */
export function scanCandidates(objects = [], { pid, items = [], hidden = [], joined = [] } = {}) {
  const tied = new Set(joined);
  const movable = objects.filter((o) => KIND_KO[o.category] && o.bbox_m && (APPLIANCE_KINDS.has(o.category) || !builtIn(o, tied)));
  const many = (cat) => movable.filter((o) => o.category === cat).length > 1;
  const seen = {}, gone = new Set(hidden);
  return movable.map((o) => {
    const n = (seen[o.category] = (seen[o.category] || 0) + 1);
    return { object_id: o.object_id, category: o.category, label: many(o.category) ? `${KIND_KO[o.category]} ${n}` : KIND_KO[o.category],
      size_m: [r4(o.bbox_m.w), r4(o.bbox_m.h), r4(o.bbox_m.d)], hidden: gone.has(o.object_id),
      taken: items.some((it) => it.from?.pid === pid && it.from?.object_id === o.object_id) };
  });
}

/** 우리 집 정보의 보유 가전 중 짐 후보 (치수가 있고 놓을 모양이 있는 것) */
export function ownedCandidates(owned = [], { pid, items = [] } = {}) {
  return owned.filter((o) => OWNED_SHAPE[o.category] && o.size_m?.length === 3).map((o) => ({
    owned_id: o.id, category: OWNED_SHAPE[o.category], label: [OWNED_KO[o.category], o.model].filter(Boolean).join(" ").slice(0, 40),
    size_m: o.size_m.map(r4), taken: items.some((it) => it.from?.pid === pid && it.from?.owned_id === o.id) }));
}

export const itemFromScan = (c, { pid, home }, id = newId()) => ({ id, kind: "scan", category: c.category, label: c.label, size_m: c.size_m,
  from: { pid, object_id: c.object_id, ...(home ? { home: String(home).slice(0, 60) } : {}) } });

export const itemFromOwned = (c, { pid, home }, id = newId()) => ({ id, kind: "owned", category: c.category, label: c.label, size_m: c.size_m,
  from: { pid, owned_id: c.owned_id, ...(home ? { home: String(home).slice(0, 60) } : {}) } });

/** 모의 가전: {kind, label, w, h, d(mm)} → {ok, item} 또는 {ok:false, error} */
export function customItem({ kind, label, w, h, d } = {}, id = newId()) {
  const k = CUSTOM_KINDS.find((x) => x.key === kind);
  if (!k) return { ok: false, error: "가전 종류를 골라 주세요" };
  const size = [];
  for (const [v, name] of [[w, "가로"], [h, "높이"], [d, "깊이"]]) {
    const s = String(v ?? "").trim();
    if (!s) return { ok: false, error: `${name}를 mm로 넣어 주세요` };
    const n = Number(s.replace(/,/g, ""));
    if (!Number.isFinite(n) || n < MIN_MM || n > MAX_MM) return { ok: false, error: `${name}는 ${MIN_MM}~${MAX_MM} mm 사이로 넣어 주세요` };
    size.push(r4(n / 1000));
  }
  const name = String(label ?? "").trim().slice(0, 40) || k.label;
  return { ok: true, item: { id, kind: "custom", category: k.category, label: name, size_m: size } };
}

/** 짐마다 이 집에서의 상태. scan: 스캔 그 자리에 있다 · away: 이 집 스캔 물건인데 치웠다 · placed: 이 집에 놓았다 · none: 이 집에 없다 */
export function mineRows(items = [], { pid, placements = [], hidden = [] } = {}) {
  const gone = new Set(hidden);
  return items.map((item) => {
    const placed = placements.filter((p) => p.mine_id === item.id).map((p) => p.placement_id);
    const fromHere = item.kind === "scan" && item.from?.pid === pid && item.from?.object_id;
    const state = placed.length ? "placed" : fromHere ? (gone.has(item.from.object_id) ? "away" : "scan") : "none";
    return { item, state, placed };
  });
}

export const sizeText = (s) => `${s.map((v) => Math.round(v * 100)).join(" × ")} cm`;

/** 같은 짐(id)은 한 번만. 앞 목록이 이긴다 */
export function mergeItems(first = [], second = []) {
  const ids = new Set(first.map((x) => x.id));
  return [...first, ...second.filter((x) => !ids.has(x.id))];
}

export function loadLocal(storage = globalThis.localStorage) {
  try {
    const v = JSON.parse(storage?.getItem(KEY) || "[]");
    return Array.isArray(v) ? v : [];
  } catch { return []; }
}

export function saveLocal(storage = globalThis.localStorage, items = []) {
  try { storage?.setItem(KEY, JSON.stringify(items)); } catch { /* 저장 공간이 꽉 차면 이번 것만 못 남긴다 */ }
}
