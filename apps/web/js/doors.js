// 벽 개구부 문 편집 (docs/specs/doors.md): 개구부를 골라 '문 달기' → 문 모델·작동 방식·설치 면·열리는 쪽(힌지) → 닫힘·중간·최대 → 저장.
// - 미리 보기는 doorfit.js, 실제 적용은 서버가 최신 장면으로 다시 판정한다. 미리 보기·취소는 저장하지 않는다.
// - 저장된 문은 불러올 때마다 다시 판정한다. 가구를 옮겨 한계가 바뀌면 한계(와 그 안으로 줄인 상태)를 다시 저장한다.
// - 화면은 셋으로 나눠 보여 준다: 모델링된 작동 / 지금 공간에서 가능한 범위 / 현장 확인 사항. 끝까지 못 열면 '완전 개방'이라 쓰지 않는다.
// - 포켓형은 포켓 공간을 확인하기 전에는 '설치 보류'로만 저장하고 3D에 달지 않는다.
import { api, esc, toast } from "./core.js";
import { evaluate, spaceText, pose, doorShapes, partKo, toWorld, swingPoly, OP_KO } from "./doorfit.js";
import { pocketBody, confirmedPocket, sameConfig, editDraft, modelDraft, previewEntries, doorCeiling, commitDoorDraft } from "./doors-state.js";

const MM = 0.001;
const SRC_KO = { user: "사용자 확인", photo: "사진으로 확인", user_selected: "확정 아님 — 사용자가 고른 값" };
const BY_KO = { technician: "설치 기사", customer: "고객", floorplan: "도면", builder: "시공사" };
const STATUS_KO = { full: "끝까지 열림", partial: "중간에서 멈춤", blocked: "열 수 없음", hold: "설치 보류", invalid: "달 수 없음" };
const CSS = `.dr-panel{display:grid;gap:10px}.dr-panel h2{margin:0;font-size:17px}.dr-sub{margin:0;font-size:12.5px;color:#6b6f76}
.dr-models{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}.dr-models button{display:grid;gap:3px;padding:4px;border:1px solid #e0dcd5;border-radius:8px;background:#fff;font-size:11px;line-height:1.25;text-align:left;cursor:pointer}
.dr-models button.on{border-color:#a50034;box-shadow:0 0 0 1px #a50034 inset}.dr-models button:disabled{opacity:.45;cursor:not-allowed}.dr-models img{width:100%;aspect-ratio:1;object-fit:cover;border-radius:5px;background:#f3f1ee}
.dr-row{display:flex;gap:6px;align-items:center;flex-wrap:wrap;font-size:13px}.dr-row .lab{min-width:64px;color:#555}.dr-seg{display:inline-flex;border:1px solid #d9d4cc;border-radius:8px;overflow:hidden}
.dr-seg button{border:0;background:#fff;padding:5px 9px;font-size:12.5px;cursor:pointer}.dr-seg button.on{background:#1c2024;color:#fff}
.dr-slider{display:grid;gap:4px}.dr-slider input[type=range]{width:100%}.dr-val{font-variant-numeric:tabular-nums;font-size:13px}
.dr-sec{border-top:1px solid #e6e2dc;padding-top:8px;display:grid;gap:4px}.dr-sec h3{margin:0;font-size:13.5px}.dr-sec p,.dr-sec li{margin:0;font-size:12.5px;line-height:1.45}.dr-sec ul{margin:0;padding-left:16px}
.dr-issue{margin:0;padding:6px 8px;border-radius:6px;font-size:12.5px;line-height:1.45}.dr-issue.no{background:#fbe9e7;color:#8c1d18}.dr-issue.warn{background:#fff4d6;color:#6b4e00}.dr-issue.ok{background:#e7f4ea;color:#1d5b2c}
.dr-pocket{display:grid;gap:4px;font-size:12.5px}.dr-pocket input[type=number]{width:84px}.dr-actions{display:flex;gap:6px;flex-wrap:wrap}.dr-note{margin:0;font-size:12px;color:#6b6f76;line-height:1.45}
.dr-more summary{cursor:pointer;font-size:12.5px;color:#555;min-height:32px;display:flex;align-items:center}.dr-more[open] summary{margin-bottom:4px}`;

export function mountDoors(ctx) {
  // ctx: pid, viewer, project(), room(), refresh(force), renderInspector(), draw(), labelOf(x), closed()
  const { pid, viewer } = ctx;
  let meta = { models: [] }, openId = null, draft = null, busy = false, last = null;
  let catalogError = '', renderedVersion = null;
  if (!document.getElementById("dr-css")) document.head.insertAdjacentHTML("beforeend", `<style id="dr-css">${CSS}</style>`);
  const ready = api("/api/doors/models").then((d) => {
    meta = d; if (ctx.project() && ctx.room()) { ctx.draw(); ctx.renderInspector(); } // 창·문 카드의 문 디자인 이름도
  }).catch((e) => { catalogError = e.message || '문 목록을 받지 못했어요'; });
  const installs = () => ctx.project()?.scene_state.doors || [];
  const savedAt = (oid) => installs().find((d) => d.opening_id === oid) || null;
  const modelOf = (id) => meta.models.find((m) => m.id === id);
  const opening = (oid) => (ctx.room()?.openings || []).find((o) => o.opening_id === oid);
  const sceneFor = (skipId) => {
    const ss = ctx.project().scene_state, room = ctx.room();
    return { placements: ss.placements, hidden: [...(ss.hidden_objects || []), ...(ss.hidden_walls || [])], hiddenOpenings: ss.hidden_openings || [],
      ceiling: doorCeiling(ss,room), doorShapes: doorShapes(previewEntries(installs(), room, ss), meta.models, room, skipId), labelOf: ctx.labelOf };
  };
  const installOf = (d) => ({ install_id: d.install_id, door_id: d.door_id, opening_id: d.opening_id, face: d.face, operation: d.operation,
    open_to: d.open_to, hinge: d.hinge, operation_evidence: d.operation_evidence || '', pocket: d.pocket ? { ...pocketBody(d.pocket), confirmed: confirmedPocket(pocketBody(d.pocket)) } : null });
  const judge = (d) => { const m = modelOf(d.door_id); return m ? evaluate(m, installOf(d), ctx.room(), sceneFor(d.install_id)) : null; };
  const stateIn = (res, v) => Math.max(0, Math.min(Number(v) || 0, res.limit));
  const limitBody = (res) => ({ value: res.limit, unit: res.unit, status: res.status, blocked_by: res.hit ? `${partKo(res.hit.part)} · ${res.hit.label}` : null, basis: res.basis });
  const req = (method, body) => ({ method, body: body === undefined ? undefined : JSON.stringify(body) });
  const run = async (fn) => {
    if (busy) return;
    busy = true;
    ctx.renderInspector();
    try { await fn(); } catch (e) { toast(e.message || String(e), true); } finally { busy = false; ctx.renderInspector(); }
  };

  /** 처음 열 때: 저장된 문이 있으면 그대로, 없으면 이 개구부에 맞는 첫 모델을 가장 넓게 열리는 면·방향으로 (사용자가 바꿀 값) */
  const firstDraft = (oid) => {
    const s = savedAt(oid);
    if (s) return editDraft(s);
    // 스캔한 방 쪽 면을 먼저 본다 (벽 반대편은 스캔하지 않은 곳일 수 있다). 같은 점수면 먼저 본 쪽
    const op0 = opening(oid), room = ctx.room(), w = room.walls.find((x) => x.wall_id === op0?.wall_id);
    let faces = ["left", "right"];
    if (w) {
      const pts = room.walls.flatMap((x) => [x.start, x.end]), c = [pts.reduce((a, p) => a + p[0], 0) / pts.length, pts.reduce((a, p) => a + p[1], 0) / pts.length];
      const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]), d = [(w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L];
      const u = op0.offset_m + op0.width_m / 2, o = [w.start[0] + d[0] * u, w.start[1] + d[1] * u];
      if ((c[0] - o[0]) * d[1] - (c[1] - o[1]) * d[0] < 0) faces = ["right", "left"]; // 왼쪽 법선 (d.z, -d.x) 쪽에 방 가운데가 없으면 오른쪽 면이 방 쪽
    }
    for (const m of meta.models) for (const face of faces) { // 방 쪽 면에서 가장 넓게 열리는 방향. 방 쪽에 못 달면 반대 면
      let best = null;
      for (const op of m.operations.filter(op => m.operation_confirmed?.[op])) for (const end of ["end", "start"]) {
        const d = { door_id: m.id, opening_id: oid, operation: op, face, open_to: op === "swing" ? null : end, hinge: op === "swing" ? end : null, pocket: null, state: 0 };
        const r = judge(d);
        if (!r || r.status === "invalid") continue;
        const score = r.status === "hold" ? -1 : r.limit / (r.design || 1);
        if (!best || score > best.score + 1e-9) best = { d, score };
      }
      if (best) return { ...best.d, auto: true };
    }
    const m0 = meta.models[0];
    return { door_id: m0?.id, opening_id: oid, operation: m0?.operations[0], face: "right", open_to: "end", hinge: null, pocket: null, state: 0, auto: true };
  };

  // ---------- 3D·평면 ----------
  /** 저장된 문을 다시 판정해 3D에 단다. 고치는 중인 개구부는 미리 보기(draft)로 */
  const sync = () => {
    if (!ctx.project() || !ctx.room() || !meta.models.length) return;
    const entries = [];
    const ss = ctx.project().scene_state;
    if (renderedVersion !== ctx.project().version) {
      renderedVersion = ctx.project().version;
      // 서버가 개구부·장애물 변경 뒤 조정한 상태를 편집 사본에도 반영한다.
      const saved = savedAt(openId);
      if (saved && draft && sameConfig(saved,draft)) {
        const res = judge(draft);
        if (res && res.limit < draft.state) draft = {...draft,state:stateIn(res,draft.state)};
      }
    }
    last = new Map();
    for (const s of previewEntries(installs(),ctx.room(),ss)) {
      const editing = s.opening_id === openId && draft; // 패널에서 고치는 중이면 3D는 미리 보기로. 저장된 한계는 그래도 다시 판정한다
      const m = modelOf(s.door_id), res = judge({ ...s, pocket: s.pocket ? pocketBody(s.pocket) : null });
      if (!editing) last.set(s.opening_id, res);
      if (!m || !res || res.status === "invalid" || res.status === "hold") continue;
      const v = stateIn(res, s.state?.value);
      if (!editing) entries.push({ key: s.install_id, url: m.glb, opening_id: s.opening_id, res, pose: pose(res, v), pocket: s.pocket });
    }
    if (draft && openId) {
      const m = modelOf(draft.door_id), res = judge(draft);
      last.set(openId, res);
      // 창을 열기만 했으면(자동으로 고른 첫 모델) 3D는 원래 문 그대로. 모델·방향을 직접 고르면 그때 바꿔 보여 준다 (지예 12-15)
      if (!draft.auto && m && res && res.status !== "invalid" && res.status !== "hold") {
        entries.push({ key: `draft:${openId}`, url: m.glb, opening_id: openId, res, pose: pose(res, stateIn(res, draft.state)), pocket: draft.pocket });
      }
    }
    viewer.setDoors?.(entries);
  };

  /** 평면도에 문짝 자리(지금 상태)와 고치는 중인 문의 최대 자리(점선) */
  const plan = (svg, sw) => {
    if (!last) return;
    let html = "";
    const poly = (pts, cls) => `<polygon class="${cls}" points="${pts.map((p) => p.join(",")).join(" ")}" style="stroke-width:${sw(1.5)}px"/>`;
    const shapes = (res, v) => res.fit.moving.filter((p) => p.name === "Leaf_Body").map((p) => (res.operation === "swing" ? swingPoly(res.fit, p, v * Math.PI / 180)
      : [[p.x[0] + v * MM, p.z[0]], [p.x[1] + v * MM, p.z[0]], [p.x[1] + v * MM, p.z[1]], [p.x[0] + v * MM, p.z[1]]]).map((q) => toWorld(res.F, q)));
    for (const s of installs()) {
      if (s.status !== "installed" || (s.opening_id === openId && draft && !draft.auto)) continue;
      const res = last.get(s.opening_id);
      if (!res?.fit || res.status === "invalid" || res.status === "hold") continue;
      shapes(res, stateIn(res, s.state?.value)).forEach((p) => { html += poly(p, "dr-leaf"); });
    }
    const res = openId && draft && !draft.auto ? last.get(openId) : null;
    if (res?.fit && res.status !== "invalid" && res.status !== "hold") {
      shapes(res, stateIn(res, draft.state)).forEach((p) => { html += poly(p, "dr-leaf sel"); });
      if (res.limit > 0) shapes(res, res.limit).forEach((p) => { html += poly(p, "dr-leaf max"); });
    }
    if (html) svg.insertAdjacentHTML("beforeend", `<g class="dr-plan"><style>.dr-leaf{fill:#8a5a2b;fill-opacity:.55;stroke:#4a301f}.dr-leaf.sel{fill:#a50034;fill-opacity:.45;stroke:#a50034}.dr-leaf.max{fill:none;stroke:#a50034;stroke-dasharray:.04 .03}</style>${html}</g>`);
  };

  // ---------- 저장 ----------
  const apply = () => run(async () => {
    const oid = openId;
    const r = await commitDoorDraft({openingId:oid,draft,current:()=>({openingId:openId,draft}),
      prepare:async snapshot=>{
        const res=judge(snapshot);
        if (!res || res.status === 'invalid') throw new Error(res?.reason || '이 문은 이 개구부에 달 수 없어요');
        if(res.status!=='hold') {
          if(viewer.planOnly) throw new Error('3D 미리 보기를 확인한 뒤 적용해 주세요. 저장된 문은 그대로 유지됩니다');
          await viewer.prepareDoor(modelOf(snapshot.door_id).glb,`draft:${oid}`);
        }
      },
      save:async(id,snapshot)=>{
        const res=judge(snapshot),body={door_id:snapshot.door_id,face:snapshot.face,operation:snapshot.operation,open_to:snapshot.open_to,hinge:snapshot.hinge,
          operation_evidence:snapshot.operation_evidence || '',pocket:snapshot.operation==='pocket'?pocketBody(snapshot.pocket || {}):null};
        if(res.status!=='hold'){body.limit=limitBody(res);body.state={value:stateIn(res,snapshot.state)};}
        return api(`/api/projects/${pid}/doors/${id}`,req('PUT',body));
      }});
    if(openId===oid) draft = editDraft(r.door);
    toast(r.door.status === "hold" ? "포켓 공간 확인 필요 — 설치 보류로 저장했어요 (3D에는 달지 않아요)" : "문을 달았어요");
    await ctx.refresh(true);
  });
  const remove = () => run(async () => {
    const oid = openId, s = savedAt(oid);
    if (!s) return;
    await api(`/api/projects/${pid}/doors/${s.install_id}`, req("DELETE"));
    if (openId === oid) { draft = null; openId = null; ctx.closed(); }
    toast("문을 뺐어요 · 벽과 개구부는 그대로예요");
    await ctx.refresh(true);
  });

  // ---------- 패널 ----------
  const seg = (name, cur, opts) => `<span class="dr-seg" data-seg="${name}">${opts.map(([v, t]) => `<button type="button" data-v="${esc(v)}" class="${v === cur ? "on" : ""}">${esc(t)}</button>`).join("")}</span>`;
  const valText = (res, v) => {
    if (!res?.clearAt) return "";
    const u = res.unit === "deg" ? "°" : " mm";
    return `지금 ${v}${u} 열림 · 통과 폭 ${res.clearAt(v)} mm${res.status === "partial" && v >= res.limit ? " — 걸려서 더 못 열어요 (완전 개방 아님)" : ""}`;
  };
  const panel = (box, { embed = false } = {}) => { // embed: 창·문 카드의 디자인 탭 안 (제목·닫기 없이)
    const scroller = box.closest('.side-body'), keep = scroller?.scrollTop || 0;
    if (!meta.models.length) { box.innerHTML = `<p class="dr-note">${esc(catalogError || '문 목록을 받는 중…')}</p>`; return; }
    const op = opening(openId);
    if (!op) { box.innerHTML = `<p class="dr-issue no">개구부를 찾을 수 없어요</p>`; return; }
    const saved = savedAt(openId), m = modelOf(draft.door_id), res = judge(draft);
    const unit = draft.operation === "swing" ? "°" : "mm", lim = res && res.status !== "invalid" && res.status !== "hold" ? res.limit : 0;
    const v = res && lim ? stateIn(res, draft.state) : 0;
    const dirty = !saved || !sameConfig(saved, draft);
    const tiles = meta.models.map((x) => {
      const ok = x.operations.some((o) => {
        const r = judge({ ...draft, door_id: x.id, operation: o, hinge: o === "swing" ? draft.hinge || "start" : null, open_to: o === "swing" ? null : draft.open_to || "end" });
        return r && r.status !== "invalid";
      });
      return `<button type="button" data-model="${esc(x.id)}" class="${x.id === draft.door_id ? "on" : ""}" ${ok ? "" : "disabled"} title="${esc(x.name)}${ok ? "" : " — 이 개구부 크기에 맞출 수 없어요"}">
        <img src="${esc(x.thumb)}" alt="" loading="lazy" onerror="this.remove()"><span>${esc(x.name.replace(/\s*\(.*\)$/, ""))}</span></button>`;
    }).join("");
    const opSeg = seg("op", draft.operation, m.operations.map((o) => [o, OP_KO[o]]));
    const needsEvidence = !m.operation_confirmed?.[draft.operation];
    const dirSeg = draft.operation === "swing"
      ? seg("hinge", draft.hinge, [["start", "벽 시작 쪽"], ["end", "벽 끝 쪽"]])
      : seg("open_to", draft.open_to, [["start", "벽 시작 쪽"], ["end", "벽 끝 쪽"]]);
    const faceSeg = seg("face", draft.face, [["left", "왼쪽 면"], ["right", "오른쪽 면"]]);
    const pk = draft.pocket || {};
    const pocketHtml = draft.operation === "pocket" ? `<div class="dr-pocket" data-orig="door:${esc(openId)}"><b>포켓 공간 (현장에서 확인한 값만)</b>
      <label>포켓 길이 <input type="number" data-pk="length_mm" min="100" max="6000" step="10" value="${esc(pk.length_mm ?? "")}"> mm</label>
      <label>포켓 안쪽 폭 <input type="number" data-pk="depth_mm" min="10" max="400" step="1" value="${esc(pk.depth_mm ?? "")}"> mm <span class="dr-note">(문짝 길 ${Math.round(m.pocket?.slot_w || 0)} mm 이상)</span></label>
      <label><input type="checkbox" data-pk="structure_ok" ${pk.structure_ok ? "checked" : ""}> 벽 속 빈 공간·구조를 확인했어요</label>
      <label><input type="checkbox" data-pk="services_ok" ${pk.services_ok ? "checked" : ""}> 벽 속 배관·전선이 없음을 확인했어요</label>
      <label>확인한 사람 <select data-pk="by"><option value="">고르기</option>${Object.entries(BY_KO).map(([k, t]) => `<option value="${k}" ${pk.by === k ? "selected" : ""}>${t}</option>`).join("")}</select></label>
      <label>확인 근거 <input type="text" data-pk="evidence" maxlength="500" placeholder="실측 기록·확인한 날짜 등" value="${esc(pk.evidence || '')}"></label>
      <p class="dr-note">스캔한 벽 두께로 벽 속 공간을 짐작하지 않아요. 다 채우기 전에는 길이·폭은 안 보고 열어 보기만 해요.</p></div>` : "";
    const sliderHtml = lim > 0 ? `<div class="dr-slider"><div class="dr-row"><span class="lab">열림</span>${seg("stop", "", [["0", "닫힘"], ["mid", "중간"], ["max", `최대 ${lim} ${unit}`]])}</div>
      <input type="range" id="drState" min="0" max="${lim}" step="${unit === "°" ? 0.1 : 1}" value="${v}" aria-label="열림 상태">
      <span class="dr-val" id="drVal">${valText(res, v)}</span></div>` : "";
    // 세 칸: 모델링된 작동 / 지금 공간 / 현장 확인
    const src = m.operation_confirmed?.[draft.operation] || "user_selected";
    const body = res?.fit?.moving.find((p) => p.name === "Leaf_Body");
    const leaf = body ? `문짝 ${Math.round((body.x[1] - body.x[0]) / MM)} × ${Math.round(m.leaf.h * res.fit.leafScale[1])} × ${m.leaf.t} mm (개구부에 맞춘 크기)` : "";
    const modeled = [`${OP_KO[draft.operation] || '작동 방식 선택 필요'} · 형식 ${SRC_KO[src] || src}`, leaf,
      draft.operation === "swing" ? "힌지 축 회전 · 공간 판정은 180°까지 · 제품 최대 각도 미확인" : `모델링 이동거리 ${res?.design ?? "—"} mm (개구부를 다 비우는 거리) · 제품 최대 이동거리 미확인`,
      `치수 근거: 실측 없음 · 사진 비례(${m.dims_basis.photo_ratio.join(", ")}) · 기획 추정(${m.dims_basis.planning_estimate.join(", ")})`].filter(Boolean);
    const lvl = !res ? "no" : res.status === "full" ? "ok" : res.status === "partial" ? "warn" : "no";
    const space = res ? [`<p class="dr-issue ${lvl}"><b>${STATUS_KO[res.status]}</b> · ${esc(spaceText(res))}</p>`,
      ...(res.warns || []).map((w) => `<p class="dr-issue warn">${esc(w)}</p>`), ...(res.notes || []).map((w) => `<p class="dr-note">${esc(w)}</p>`)].join("") : "";
    const site = [...m.unconfirmed, ...(draft.operation === "wall_slide" ? ["레일 고정 바탕(벽·천장 속)·하중"] : []),
      ...(draft.operation === "pocket" ? ["포켓 공간 실측(길이·안쪽 폭)·벽 속 설비"] : []), ...(draft.operation === "swing" ? ["힌지 좌우·열리는 방향은 사용자가 고른 값"] : []),
      "벽 속 배관·전선 위치"].filter((x, i, a) => a.indexOf(x) === i);
    box.innerHTML = `<fieldset class="dr-panel" style="border:0;padding:0;min-width:0" ${busy ? 'disabled' : ''} data-door-panel="${esc(openId)}">
      ${embed ? "" : `<div class="dr-row" style="justify-content:space-between;padding-right:44px"><h2>문 ${saved ? "바꾸기" : "달기"}</h2><button class="ghost small" id="drClose" aria-label="문 패널 닫기">닫기</button></div>`}
      <p class="dr-sub">${op.type === "opening" ? "트인 곳" : "문"} ${Math.round(op.width_m * 1000)} × ${Math.round(op.height_m * 1000)} mm</p>
      <div class="dr-models">${tiles}</div>
      <div class="dr-row"><span class="lab">작동</span>${opSeg}</div>
      ${needsEvidence ? `<label class="dr-note">방식 확인 근거 <input type="text" id="drEvidence" maxlength="500" value="${esc(draft.operation_evidence || '')}" placeholder="시공사 확인·설치 자료 등"></label>` : ''}
      <div class="dr-row"><span class="lab">설치 면</span>${faceSeg}</div>
      <div class="dr-row"><span class="lab">${draft.operation === "swing" ? "힌지" : "열리는 쪽"}</span>${dirSeg}</div>
      ${viewer.planOnly ? '<p class="dr-issue warn">현재 2D 화면에서는 문 개폐 미리 보기를 지원하지 않아요. 저장된 위치·상태는 유지됩니다.</p>' : ''}
      ${pocketHtml}${viewer.planOnly ? '' : sliderHtml}
      <section class="dr-sec">${space}</section>
      <details class="dr-sec dr-more"><summary>자세히 · 현장 확인할 것</summary><ul>${modeled.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
        <h3>현장 확인</h3><ul>${site.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></details>
      ${saved?.adjustment_reason ? `<p class="dr-issue warn">${esc(saved.adjustment_reason)}</p>` : ''}
      <div class="dr-actions"><button class="primary small" id="drApply" ${!res || res.status === 'invalid' || (res.status === 'hold' && (draft.operation !== 'pocket' || confirmedPocket(draft.pocket))) ? 'disabled' : ''}>${busy ? '처리 중…' : res?.status === 'hold' ? '설치 보류로 저장' : dirty ? '이대로 달기' : '열림 상태 적용'}</button>
        <button class="ghost small" id="drCancel">취소</button>${saved ? `<button class="ghost small" id="drDel">문 빼기</button>` : ""}</div>
      <p class="dr-note">미리 보기예요. 적용해야 저장돼요.</p></fieldset>`;
    wire(box, res);
    if (scroller) scroller.scrollTop = keep;
  };
  const wire = (box, res) => {
    const set = (patch) => { draft = { ...draft, ...patch, auto: false }; ctx.draw(); ctx.renderInspector(); };
    box.querySelector("#drClose")?.addEventListener("click", close);
    box.querySelectorAll("[data-model]").forEach((b) => (b.onclick = () => {
      set(modelDraft(modelOf(b.dataset.model),draft));
    }));
    box.querySelectorAll("[data-seg]").forEach((g) => g.querySelectorAll("button").forEach((b) => (b.onclick = () => {
      const k = g.dataset.seg, v = b.dataset.v;
      if (k === "op") set({ operation: v, hinge: v === "swing" ? draft.hinge || "start" : null, open_to: v === "swing" ? null : draft.open_to || "end", state: 0 });
      else if (k === "stop") {
        const L = res.limit, to = v === "0" ? 0 : v === "max" ? L : res.unit === "deg" ? Math.floor(L * 5) / 10 : Math.floor(L / 2);
        draft = { ...draft, state: to, auto: false };
        ctx.draw(); ctx.renderInspector();
      } else set({ [k]: v, state: 0 });
    })));
    box.querySelectorAll("[data-pk]").forEach((inp) => {
      inp.onchange = () => set({ pocket: { ...(draft.pocket || {}), [inp.dataset.pk]: inp.type === "checkbox" ? inp.checked : inp.value } });
      inp.onkeydown = (e) => e.stopPropagation();
    });
    const evidence=box.querySelector('#drEvidence');
    if (evidence) { evidence.onchange=()=>set({operation_evidence:evidence.value.trim()}); evidence.onkeydown=e=>e.stopPropagation(); }
    const sl = box.querySelector("#drState");
    if (sl) {
      sl.oninput = () => { draft = { ...draft, state: Number(sl.value), auto: false }; box.querySelector("#drVal").textContent = valText(res, Number(sl.value)); sync(); };
      sl.onchange = () => { ctx.draw(); };
      sl.onkeydown = (e) => e.stopPropagation();
    }
    box.querySelector("#drApply")?.addEventListener("click", apply);
    box.querySelector("#drCancel")?.addEventListener("click", close);
    box.querySelector("#drDel")?.addEventListener("click", remove);
  };
  const close = () => { openId = null; draft = null; ctx.closed(); ctx.draw(); ctx.renderInspector(); };

  return {
    ready,
    /** 개구부의 문 패널을 연다 (문을 바꿔 단 자리면 저장된 값으로) */
    open(oid) {
      if (!meta.models.length) { ready.then(() => { if (catalogError) toast(catalogError,true); else this.open(oid); }); return; }
      if (openId === oid && draft) return;
      openId = oid; draft = firstDraft(oid); ctx.draw(); ctx.renderInspector();
    },
    close,
    active: () => openId,
    has: (oid) => !!savedAt(oid),
    modelName: (id) => modelOf(id)?.name || null,
    panel,
    sync,
    plan,
    /** 검수용: 개구부마다 지금 판정 */
    report: (oid) => { const r = last?.get(oid); return r ? { status: r.status, limit: r.limit, design: r.design, unit: r.unit, clear: r.clear, hit: r.hit, text: spaceText(r), basis: r.basis, reason: r.reason } : null; },
    draft: () => draft,
  };
}
