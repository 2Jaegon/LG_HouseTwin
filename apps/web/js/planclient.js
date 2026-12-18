// 배포 버전 차이·연결 실패를 복구한다. 위치·점수·설치 적합을 브라우저에서 만들어 내지 않는다.
const list = (v) => Array.isArray(v) ? v : [];
export const skusOf = (a = {}) => [...list(a.fridges), a.dishwasher, a.cooktop, ...list(a.extra)].filter(x => x?.sku).map(x => x.sku);

function selectedApps(req, product) {
  const apps = { fridges: [], dishwasher: null, cooktop: null }, not_placed = [];
  let hasExtra = false;
  for (const sku of req.skus) {
    const cat = product(sku)?.category;
    const key = ["refrigerator", "kimchi_refrigerator", "freezer"].includes(cat) ? "fridges" : cat;
    if (key && !["fridges", "dishwasher", "cooktop"].includes(key)) hasExtra = true;
    if (key === "fridges" && apps.fridges.length < 3) apps.fridges.push({ sku, recommended: false });
    else if (["dishwasher", "cooktop"].includes(key) && !apps[key]) apps[key] = { sku, recommended: false };
    else not_placed.push({ sku, why: "이 조합에서 배치할 수 있는 종류·대수를 확인해 주세요" });
  }
  return { apps, not_placed, hasExtra };
}

export function adjustmentDraft(req, blocking = [], reason = "space") {
  return {
    id: "adjustment-review", kind: "adjustment", layout_ko: "선택한 가전 유지 · 조건 조정안",
    requested_skus: [...req.skus], wall_id: req.wall_id, spec: null,
    can_preview: false, can_apply: false,
    blocking: blocking.length ? blocking : [reason === "connection" ? "공간 검사 결과를 아직 받지 못했어요" : "현재 조건에서 배치를 확정하지 못했어요"],
    actions: reason === "connection"
      ? ["선택한 제품과 벽은 그대로 두고 다시 계산해 주세요", "연결이 복구되기 전에는 실제 배치·설치 가능 여부를 확인할 수 없어요"]
      : ["벽의 유효 길이와 앞쪽 장애물을 확인해 주세요", "다른 벽·주방 전체 범위 또는 제품 조합을 비교해 주세요", "가구 수정이 필요한지 확인한 뒤 다시 계산해 주세요"],
  };
}

function complete(data, req) {
  const r = { ...data, scope: req.scope, wall_id: req.wall_id,
    walls_allowed: list(data.walls_allowed).length ? data.walls_allowed : [req.wall_id].filter(Boolean),
    candidates: list(data.candidates), partial: list(data.partial), not_placed: list(data.not_placed),
    work_plans: list(data.work_plans), excluded: list(data.excluded), adjustments: list(data.adjustments),
    clear_plans: list(data.clear_plans), items: list(data.items),
    walls_auto: list(data.walls_auto).length ? data.walls_auto : list(data.walls_allowed).length ? data.walls_allowed : [req.wall_id].filter(Boolean) };
  if (!r.candidates.length && !r.clear_plans.length && !r.partial.length && !r.work_plans.length && !r.adjustments.length && !r.dining_alternatives?.length) {
    r.adjustments.push(adjustmentDraft(req, r.excluded.map(x => x.why).filter(Boolean)));
  }
  return r;
}

async function timedPost(api, pid, tail, body, timeoutMs) {
  const control = new AbortController();
  let timer;
  try {
    return await Promise.race([
      api(`/api/projects/${encodeURIComponent(pid)}/assembly${tail}`, { method: "POST", body: JSON.stringify(body), signal: control.signal }),
      new Promise((_, reject) => {
        timer = setTimeout(() => {
          control.abort();
          reject(Object.assign(new Error("배치 계산 응답 시간이 지났어요"), { name: "TimeoutError" }));
        }, timeoutMs);
      }),
    ]);
  } finally { clearTimeout(timer); }
}

const protectedError = (e) => [401, 403, 422].includes(e?.status);

/** 최신 POST → 기존 규칙 엔진 POST → 실행 불가능한 조정안. 인증·입력 검사는 우회하지 않는다. */
export async function requestPlans(api, pid, req, { product = () => null, timeoutMs, allowedWalls = [req.wall_id] } = {}) {
  const baseTimeoutMs=timeoutMs ?? 15000;
  // 주방 전체의 여러 형태나 기존 가구 이동 대안을 계산하는 요청에 더 긴 응답 시간을 준다.
  const primaryTimeoutMs=timeoutMs ?? (req.scope==='kitchen'&&(req.furniture_review||req.island_shapes?.length>1)?120000:15000);
  let primaryError;
  try {
    const r = await timedPost(api, pid, "/plans", req, primaryTimeoutMs);
    if (req.kitchen_check) {
      if (!Array.isArray(r?.kitchen_check?.missing)) throw new Error("가전 확인 결과를 읽지 못했어요. 다시 시도해 주세요");
      if (r.kitchen_check.missing.length) return r;
    }
    if (req.furniture_review && typeof r?.furniture_search_limited !== "boolean") {
      throw new Error("가구 검토 결과를 읽지 못했어요. 다시 시도해 주세요");
    }
    if (!r || !Array.isArray(r.candidates) || !Array.isArray(r.partial)) throw new TypeError("Invalid plan response");
    return complete({ ...r, source: "plans" }, req);
  } catch (e) {
    if (req.kitchen_check || req.furniture_review || protectedError(e)) throw e;
    primaryError = e;
  }
  const selected = selectedApps(req, product);
  // 구형 서버는 영역·선택 구간·동일 모델 수량 계약을 검증하지 못한다. 조건을 버린 초안을 만들지 않는다.
  if (selected.hasExtra || req.zone_id || req.wall_range_mm || req.reference_id || ['island_shapes','dining_mode','dining_seats','display_tall','hood_style'].some(key=>req[key]!==undefined) || new Set(req.skus).size !== req.skus.length) {
    return complete({ candidates: [], partial: [], source: "review", tried: 0,
      adjustments: [adjustmentDraft(req, [selected.hasExtra ? "선택한 가전 전체의 설치 조건을 확인할 계산 서버에 연결하지 못했어요" : "선택한 영역·벽 구간·가전 수량·가구와 식사 조건을 검증할 계산 서버에 연결하지 못했어요"], "connection")] }, req);
  }
  try {
    const raw = await timedPost(api, pid, "/candidates", { apps: req.skus.length ? selected.apps : null }, baseTimeoutMs);
    if (!raw || !Array.isArray(raw.candidates)) throw new TypeError("Invalid candidate response");
    const candidates = [], partial = [];
    const wanted = new Set(req.skus), allowed = new Set(allowedWalls);
    for (const c of raw.candidates) {
      const walls = list(c.spec?.walls).map(w => w.wall_id);
      if (!walls.includes(req.wall_id) || walls.some(w => !allowed.has(w)) || (req.scope === "wall" && walls.some(w => w !== req.wall_id))) continue;
      const got = skusOf(c.apps);
      if (wanted.size && !got.length) continue;
      if (wanted.size && got.some(s => !wanted.has(s))) continue; // 다른 모델로 몰래 대체하지 않는다.
      const unplaced = req.skus.filter(s => !got.includes(s)).map(sku => ({ sku, why: "이 배치 초안에는 포함되지 않았어요" }));
      const draft = { ...c, unplaced, replaces: [], notes: [...list(c.notes), "배치 초안이에요. 적용 전 최신 검사 결과를 다시 확인해 주세요"],
        checks: [...list(c.checks), "기존 장 유지 범위와 전체 설치 조건 확인 필요"],
        can_preview: true, can_apply: false }; // 이전 서버의 적용은 다른 벽의 기존 장을 지울 수 있다.
      (unplaced.length ? partial : candidates).push(draft);
    }
    const excluded = [...list(raw.excluded)];
    // 기존 추천은 상위 몇 개만 돌려줘 고른 벽이 빠질 수 있다. 같은 서버의 읽기 전용
    // 미리보기로 그 벽의 일자형을 실제 검사한다. 장 크기·좌표는 브라우저에서 추정하지 않는다.
    if (!candidates.length && !partial.length && skusOf(selected.apps).length) {
      const roles = [
        ...(selected.apps.fridges.length ? ["tall"] : []), ...(req.scope === "kitchen" ? ["sink"] : []),
        ...(selected.apps.dishwasher ? ["dishwasher"] : []), ...(selected.apps.cooktop ? ["cooktop"] : []),
      ];
      for (const side of ["l", "r"]) {
        const spec = { layout: "straight", walls: [{ wall_id: req.wall_id, roles, tall_side: side }] };
        try {
          const pv = await timedPost(api, pid, "/candidates/preview", { spec, apps: selected.apps }, baseTimeoutMs);
          if (!pv?.ok || !pv.scene_state) {
            excluded.push(...list(pv?.issues).map(x => ({ layout: "straight", layout_ko: "일자형", why: x.label })));
            continue;
          }
          const unplaced = req.skus.filter(s => !skusOf(selected.apps).includes(s)).map(sku => ({ sku, why: "이 배치 초안에는 포함되지 않았어요" }));
          const draft = { id: `legacy-wall-${side}`, layout: "straight", layout_ko: "일자형 · 배치 초안", spec,
            walls: spec.walls, apps: selected.apps, unplaced, replaces: [], island: null,
            notes: ["선택한 벽과 제품으로 다시 계산한 초안이에요"],
            checks: ["기존 장 유지 범위와 전체 설치 조건 확인 필요"], can_preview: true, can_apply: false };
          (unplaced.length ? partial : candidates).push(draft);
        } catch (e) {
          if (protectedError(e)) throw e;
          break; // 끊긴 서버를 반복 호출하지 않는다.
        }
      }
    }
    return complete({ ...raw, excluded, candidates, partial, not_placed: selected.not_placed, source: "legacy",
      note: "대체 계산으로 배치 초안을 준비했어요. 선택한 제품·벽을 유지하며 적용 전 확인할 항목을 표시했어요" }, req);
  } catch (e) {
    if (protectedError(e)) throw e;
    return complete({ candidates: [], partial: [], not_placed: selected.not_placed, source: "review", tried: 0,
      recovery: { primary_status: primaryError?.status ?? null, fallback_status: e?.status ?? null },
      note: "선택한 가전은 유지했어요. 계산 연결을 확인하는 동안 검토할 조정안을 보여 드려요",
      adjustments: [adjustmentDraft(req, [], "connection")] }, req);
  }
}
