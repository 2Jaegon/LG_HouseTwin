// 문·서랍을 하나씩 여닫기. 전달받은 rigs/<모델>.json(경첩·서랍 정보)에서 조작할 부위 목록을 만들고,
// 전달본 컨트롤러(handoff.js)에 순서를 지켜 넘긴다: 서랍은 붙은 문이 충분히 열린 뒤에, 트레이는 바깥 서랍을 뺀 뒤에.
// 각도·이동량은 전달본 값 그대로. 공식 최대 각도(official_max_deg)가 있는 문만 °를 보여 주고, 나머지는 '미리보기'다.
// 여기 값은 화면 재현용이다. 설치 판정에는 쓰지 않는다

// 문이 달린 제품군. 데이터(rig)가 없으면 '준비 중'으로, 이 밖의 제품군은 문 조작을 아예 보이지 않는다
const DOOR_CATEGORIES = new Set(["refrigerator", "kimchi_refrigerator", "freezer", "wine_cellar", "dishwasher", "oven", "microwave",
  "washer", "dryer", "wash_tower", "washer_dryer", "styler", "shoe_care"]);
export function doorSupport(category, hasRig) {
  if (hasRig) return "rig";
  return DOOR_CATEGORIES.has(category) ? "pending" : "none";
}

/** 누른 메시가 속한 문·서랍: 위로 올라가며 처음 만나는 부위 id. 몸통이거나 문 자료가 없으면 null */
export function partOf(object, parts) {
  for (let n = object; n; n = n.parent) if (parts?.some((p) => p.id === n.name)) return n.name;
  return null;
}

const FIXED = {
  door_main: "문", door_left: "왼쪽 문", door_right: "오른쪽 문",
  door_upper_left: "왼쪽 위 문", door_upper_right: "오른쪽 위 문", door_lower_left: "왼쪽 아래 문", door_lower_right: "오른쪽 아래 문",
  door_magic_left: "왼쪽 매직스페이스", door_magic_right: "오른쪽 매직스페이스",
  DoorHinge: "문 (아래로 열림)", OvenDoorHinge: "문 (아래로 열림)", Rack_lower: "아래 래크", Rack_upper: "위 래크", Rack_cutlery: "수저 래크", tray_lower: "아래 트레이",
  OvenTray: "트레이",
};
const WORD = { freezer: "냉동", veg: "채소", produce: "채소", fresh: "신선", storage: "보관", convertible: "변온", ice: "얼음", middle: "가운데" };
const SIDE = { left: "왼쪽", right: "오른쪽" };
const LEVEL = { upper: "위", lower: "아래" };

/** 부위 id → 사람이 읽는 이름. 모르는 이름은 id 그대로 */
export function partLabel(id) {
  if (FIXED[id]) return FIXED[id];
  const lid = /^lid_(\d+)$/.exec(id);
  if (lid) return `뚜껑 ${lid[1]}`;
  const m = /^(drawer|tray)_(.+)$/.exec(id);
  if (!m) return id;
  const toks = m[2].split("_"), noun = m[1] === "tray" ? "트레이" : "서랍";
  const known = toks.every((t) => SIDE[t] || LEVEL[t] || WORD[t] || /^\d+$/.test(t));
  if (!known) return id;
  const side = toks.find((t) => SIDE[t]), num = toks.find((t) => /^\d+$/.test(t));
  const levels = toks.filter((t) => LEVEL[t]), words = toks.filter((t) => WORD[t]).map((t) => WORD[t]);
  // 위칸의 아래 서랍처럼 위·아래가 둘이면 앞은 칸, 뒤는 자리
  const lv = levels.length === 2 ? [`${LEVEL[levels[0]]}칸`, LEVEL[levels[1]]] : levels.map((t) => LEVEL[t]);
  return [side && SIDE[side], ...lv, ...words, noun, num].filter(Boolean).join(" ");
}

// 서랍 모양은 전달본마다 다르다: 냉장고·식기세척기는 drawers, 김치냉장고는 nodes의 translation(앞으로 빼는 서랍),
// 광파오븐은 tray(문이 min_door_deg 넘게 열려야 나오는 트레이). 바깥 서랍에 붙은 P606 tray는 모양이 달라 여기서 잡지 않는다
function drawerSpecs(spec) {
  const out = { ...(spec?.drawers || {}) };
  for (const [id, n] of Object.entries(spec?.nodes || {})) if (n.kind === "translation" && !out[id]) out[id] = n;
  const t = spec?.tray, door = Object.keys(spec?.hinges || {});
  if (t?.node && t.min_door_deg != null && door.length === 1 && !out[t.node]) {
    out[t.node] = { parent_door: door[0], minimum_door_open_deg: t.min_door_deg, official_travel_mm: null };
  }
  return out;
}

/** rig 사양 → 조작할 부위 목록. 문 먼저, 그다음 서랍 (사양에 적힌 순서) */
export function rigParts(spec) {
  const hinges = spec?.hinges || {};
  const doorIds = Object.keys(hinges);
  const doors = doorIds.map((id) => {
    const h = hinges[id], main = id === spec.door?.node ? spec.door : null;
    const max = Number(h.max_deg ?? main?.max_deg ?? 90);
    const officialDeg = h.official_max_deg ?? main?.official_max_deg ?? null;
    const stops = [{ key: "closed", value: 0 }];
    if (spec.auto_dry_deg != null) stops.push({ key: "auto", value: Number(spec.auto_dry_deg) });
    stops.push({ key: "mid", value: max / 2 }, { key: "full", value: max });
    // DoorHinge는 식기세척기(래크·자동문열림이 있는 아래로 여는 문)와 세탁기·건조기(옆으로 여는 문)가 같이 쓴다
    const label = id === "DoorHinge" && spec.rack_unlock_deg == null && spec.auto_dry_deg == null ? "문" : partLabel(id);
    return { id, kind: "door", label, max, parentDoor: h.parent ?? null, official: officialDeg != null, officialDeg,
      referenceDeg: h.official_reference_deg ?? main?.official_reference_deg ?? null, stops };
  });
  // 서랍이 붙은 문: 사양의 parent_door, 없으면 이름(위·아래, 왼쪽·오른쪽)으로, 문이 하나면 그 문. 앞으로 빼는 서랍은 문 없음
  const doorOf = (id, d) => {
    if (d.parent_door && hinges[d.parent_door]) return d.parent_door;
    if (spec.rack_unlock_deg != null && doorIds.length === 1) return doorIds[0];
    if (d.minimum_door_open_deg == null) return null;
    if (doorIds.length === 1) return doorIds[0];
    const lv = /_upper_/.test(`${id}_`) ? "upper" : "lower", sd = /_left(_|$)/.test(id) ? "left" : "right";
    return [`door_${lv}_${sd}`, `door_${sd}`].find((k) => hinges[k]) || null;
  };
  const drawers = Object.entries(drawerSpecs(spec)).map(([id, d]) => {
    const door = doorOf(id, d);
    const needDeg = door ? Number(d.minimum_door_open_deg ?? spec.rack_unlock_deg ?? 0) : 0;
    const off = d.official_travel_mm ?? null;
    return { id, kind: "drawer", label: partLabel(id), max: 1, official: off != null, officialMm: off, door, needDeg,
      parent: d.parent && spec.drawers[d.parent] ? d.parent : null, needFrac: Number(d.minimum_parent_fraction ?? 0),
      stops: [{ key: "closed", value: 0 }, { key: "mid", value: 0.5 }, { key: "full", value: 1 }] };
  });
  return [...doors, ...drawers];
}

const STOP_KO = { closed: "닫힘", auto: "자동문열림", mid: "중간", full: "완전 열림" };
export const stopName = (key) => STOP_KO[key] || key;

/** 단계 옆에 붙는 값. 공식 각도·이동량이 있을 때만 숫자, 아니면 '미리보기' */
export function stopText(part, key) {
  const s = part.stops.find((x) => x.key === key);
  if (!s || key === "closed") return "닫힘";
  if (!part.official) return "미리보기";
  if (part.kind === "door") {
    const deg = `${Math.round(s.value)}°`;
    return key === "full" ? `${deg} · 공식 최대` : deg;
  }
  return `${Math.round(part.officialMm * s.value)} mm`;
}

/** 부위별로 여닫는 운전자. c = 전달본 컨트롤러(handoff.js 모양). 부위 상태는 여기서 기억해 다시 그릴 때 되살린다 */
export function driveRig(c, parts) {
  const byId = new Map(parts.map((p) => [p.id, p]));
  const goal = Object.fromEntries(parts.map((p) => [p.id, 0]));
  const pending = new Map(); // 서랍 id → {v, t}: 붙은 문이 다 열리면 뺀다
  const GIVE_UP_S = 6;
  const call = (fn) => { try { return fn(); } catch (e) { return e; } };
  const tryDrawer = (id) => {
    const want = pending.get(id);
    const r = call(() => c.setDrawer?.(id, want.v, { animate: true }));
    if (r instanceof Error || (want.v > 0 && !(r > 0))) return false;
    pending.delete(id);
    return true;
  };
  function closeDrawer(id) {
    for (const d of parts) if (d.kind === "drawer" && d.parent === id && goal[d.id] > 0) closeDrawer(d.id);
    goal[id] = 0;
    pending.delete(id);
    call(() => c.setDrawer?.(id, 0, { animate: true }));
  }
  function set(id, value, { animate = true } = {}) {
    const p = byId.get(id);
    if (!p) return null;
    const v = Math.max(0, Math.min(p.max, Number(value) || 0));
    if (p.kind === "door") {
      // 서랍이 나올 만큼 안 열리는 문이면 붙은 서랍부터 넣는다 (컨트롤러도 같은 규칙)
      for (const d of parts) if (d.kind === "drawer" && d.door === id && v < d.needDeg && goal[d.id] > 0) closeDrawer(d.id);
      if (v === 0) for (const d of parts) if (d.parentDoor === id) goal[d.id] = 0; // 바깥 문을 닫으면 안쪽 매직스페이스도 컨트롤러가 닫는다
      goal[id] = v;
      call(() => c.setDoor(id, v, { animate }));
      return v;
    }
    if (v === 0) { closeDrawer(id); return 0; }
    if (p.door && goal[p.door] < p.needDeg) set(p.door, byId.get(p.door).max, { animate });
    if (p.parent && goal[p.parent] < p.needFrac) set(p.parent, 1, { animate });
    goal[id] = v;
    pending.set(id, { v, t: 0 });
    tryDrawer(id);
    return v;
  }
  function update(dt) {
    call(() => c.update(dt));
    for (const [id, w] of [...pending]) {
      if (tryDrawer(id)) continue;
      w.t += dt;
      if (w.t > GIVE_UP_S) { pending.delete(id); goal[id] = 0; console.warn(`서랍을 못 뺐어요: ${id}`); }
    }
  }
  function setAll(open, opts) {
    if (!open) for (const p of parts) if (p.kind === "drawer" && goal[p.id] > 0) closeDrawer(p.id);
    for (const p of parts) if (p.kind === "door") set(p.id, open ? p.max : 0, opts);
    if (open) for (const p of parts) if (p.kind === "drawer") set(p.id, p.max, opts);
  }
  // 다시 그린 모델에 문 상태를 그대로 (움직임 없이). 서랍은 문이 열린 다음 프레임에 나온다
  function restore(saved = {}) {
    for (const p of parts) if (p.kind === "door" && saved[p.id] > 0) set(p.id, saved[p.id], { animate: false });
    for (const p of parts) if (p.kind === "drawer" && saved[p.id] > 0) set(p.id, saved[p.id], { animate: false });
  }
  return { set, update, setAll, restore, state: () => ({ ...goal }), anyOpen: () => Object.values(goal).some((v) => v > 0), parts };
}
