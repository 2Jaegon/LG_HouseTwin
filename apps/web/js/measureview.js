// 치수 재기 창: 평면도 위에서 (1) 두 점 사이 거리 (2) 벽 하나의 길이 (3) 도면에 적힌 치수와 비교.
// 줄자로 잰 값을 넣으면 기존 벽 재기와 같은 길(PUT walls/{id}/measured → recommender.reference)로 바로잡는다.
import { api, esc, guard, put, toast } from "./core.js";
import { distanceMm, fmtMm, readLength, snapGeometry, snapPoint } from "./measure.js";
import { planView, svgText } from "./plan.js";
import { viewTurnDeg } from "./planmath.js";
import { wallLength, wallNames, wallTitle, withZoneNames } from "./wallnames.js";

const SIDE_KO = { top: "위", bottom: "아래", left: "왼쪽", right: "오른쪽" };
const START_KO = { x: "도면 왼쪽 끝", y: "도면 맨 위" }; // 시작 벽을 모를 때
const mm = (v) => Math.round(v).toLocaleString("ko-KR");
const signed = (v) => (v > 0 ? `+${mm(v)}` : v < 0 ? `−${mm(-v)}` : "0");
const nameOf = (names, id) => names[id]?.name ?? "벽 없음";
/** 서로 다른 숫자가 가리키는 줄: 토막 하나가 아니라 줄이 지나가는 방으로 부른다. 두 방까지만: 문이 난 벽의 방(현관),
 *  문이 없으면 긴 벽의 방부터 */
const lineName = (names, c, house) => {
  const doors = new Set((house?.openings ?? []).filter((o) => o.type === "door").map((o) => o.wall_id));
  const length = Object.fromEntries((house?.walls ?? []).map((w) => [w.wall_id, Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1])]));
  const withDoor = c.line_walls.filter((id) => doors.has(id));
  const order = withDoor.length ? withDoor : [...c.line_walls].sort((a, b) => (length[b] ?? 0) - (length[a] ?? 0));
  const rooms = [...new Set(order.flatMap((id) => names[id]?.rooms ?? []))].slice(0, 2);
  return rooms.length ? `${rooms.join("·")} 옆 ${c.axis === "x" ? "세로줄" : "가로줄"}` : nameOf(names, c.wall_id);
};

export const endText = (s, names) => (s.kind === "free" || !names[s.wall_id] ? "벽이 없는 자리" : `${names[s.wall_id].name} ${s.kind === "corner" ? "모서리" : "면"}`);

/** '도면과 비교' 칸의 내용. 구간 줄(data-row)과 서로 다른 숫자(data-conflict)를 누르면 평면도에 그 구간을 긋는다 */
export function compareHtml(out, names, house = null) {
  if (!out.available) return `<p class="mv-empty">${esc(out.reason)}</p>`;
  const from = (id, axis) => names[id]?.name ?? START_KO[axis];
  const conflicts = out.conflicts.map((c, i) => { const f = esc(from(c.from_wall, c.axis));
    return `<button type="button" class="mv-note warn" data-conflict="${i}">${esc(lineName(names, c, house))} 자리: ${f}에서 ${SIDE_KO[c.a.side]} 치수줄로는 ${mm(c.a.mm)}, ${SIDE_KO[c.b.side]} 치수줄로는 ${mm(c.b.mm)}이에요. 벽 길이가 아니라 ${f}에서 그 줄까지 거리예요. 두 숫자가 달라서 집은 ${mm(c.built_mm)}에 맞췄어요</button>`; }).join("");
  const firstWall = {}; // 치수줄마다 처음 벽: 누적 거리를 어디부터 더했는지 적는다
  for (const r of out.rows) if (r.index === 0) firstWall[`${r.side}:${r.row}`] = r.from_wall;
  const gone = out.rows.some((r) => r.status === "no_wall") ? ["'벽 없음'은 만든 집에 그 자리 벽이 없는 곳이에요. 계단·엘리베이터처럼 집에 넣지 않은 자리일 수 있어요"] : [];
  const notes = [...out.notes, ...gone].map((n) => `<p class="mv-note">${esc(n)}</p>`).join("");
  const groups = ["top", "bottom", "left", "right"].map((side) => {
    const rows = out.rows.map((r, i) => [r, i]).filter(([r]) => r.side === side);
    if (!rows.length) return "";
    return `<tbody><tr class="mv-side"><th colspan="4" scope="rowgroup">${SIDE_KO[side]} 치수줄</th></tr>${rows.map(([r, i]) => {
      const bad = r.status !== "ok", state = r.status === "ok" ? "OK" : r.status === "no_wall" ? "벽 없음 · 확인 필요" : "확인 필요";
      return `<tr data-row="${i}"${bad ? ' class="bad"' : ""}>
        <td><button type="button" class="mv-span">${r.total ? "<b>전체</b> " : ""}${esc(nameOf(names, r.from_wall))} → ${esc(nameOf(names, r.to_wall))}</button>
          ${r.total || !r.index ? "" : `<small>${esc(from(firstWall[`${side}:${r.row}`], side === "top" || side === "bottom" ? "x" : "y"))}부터 더하면 ${mm(r.sum_mm)}</small>`}</td>
        <td class="n">${mm(r.drawing_mm)}</td><td class="n">${r.built_mm == null ? "—" : mm(r.built_mm)}</td>
        <td class="n">${r.diff_mm == null ? "—" : signed(r.diff_mm)}<small class="mv-state">${state}</small></td></tr>`;
    }).join("")}</tbody>`;
  }).join("");
  return `<p class="mv-sum"><b>${out.rows.length}곳 중 ${out.ok}곳 OK</b> · 확인 필요 ${out.check}곳</p>
    <p class="mv-hint">차이 ${out.tolerance_mm} mm 안이면 OK. 도면 치수처럼 벽 가운데선 사이를 쟀어요. 줄을 누르면 평면도에 그 구간이 보여요.</p>
    ${conflicts}${notes}
    <table class="mv-table"><thead><tr><th scope="col">구간</th><th scope="col" class="n">도면</th><th scope="col" class="n">집</th><th scope="col" class="n">차이</th></tr></thead>${groups}</table>`;
}

/** 두 벽 사이 구간의 치수선: 그 치수줄 쪽(집 바깥 margin m)에 화면 가로·세로로 긋고, 벽 끝에서 보조선을 잇는다. 집 좌표로 준다 */
export function spanMarks(room, side, fromId, toId, viewDeg, margin) {
  const a = room.walls.find((w) => w.wall_id === fromId), b = room.walls.find((w) => w.wall_id === toId);
  if (!a || !b) return null;
  const r = (viewDeg * Math.PI) / 180, c = viewDeg ? Math.cos(r) : 1, s = viewDeg ? Math.sin(r) : 0;
  const V = ([x, y]) => [c * x - s * y, s * x + c * y], W = ([x, y]) => [c * x + s * y, -s * x + c * y];
  const along = side === "top" || side === "bottom" ? 1 : 0, across = 1 - along; // 벽이 뻗는 축, 재는 축
  const low = side === "top" || side === "left";
  const all = room.walls.flatMap((w) => [V(w.start)[along], V(w.end)[along]]);
  const level = low ? Math.min(...all) - margin : Math.max(...all) + margin;
  const point = (v) => (across === 0 ? [v, level] : [level, v]);
  const foot = (w) => { // 벽 끝 가운데 치수선에 가까운 쪽
    const ends = [V(w.start), V(w.end)].sort((p, q) => (low ? p[along] - q[along] : q[along] - p[along]));
    return { end: ends[0], at: point((V(w.start)[across] + V(w.end)[across]) / 2) };
  };
  const p = foot(a), q = foot(b);
  const sign = low ? -1 : 1;
  return { a: W(p.at), b: W(q.at), ext: [[W(p.end), W(p.at)], [W(q.end), W(q.at)]], out: W(along === 1 ? [0, sign] : [sign, 0]) };
}

const line = (a, b, cls, width) => `<line class="${cls}" x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" style="stroke-width:${width}px"/>`;

export const DIM_BASE_PX = 46, DIM_STEP_PX = 24; // 첫 치수줄은 바깥벽 이름표 밖에, 다음 줄은 한 칸씩 더 바깥에
export const DIM_EDGE_PX = DIM_BASE_PX + DIM_STEP_PX + 26; // 치수줄 두 줄과 글자가 들어갈 평면도 여백

/** 평면도 치수줄: 원래 도면처럼 네 변 밖에 치수 줄을 긋고 구간마다 만든 집의 길이를 적는다.
 *  도면 숫자와 30 mm 넘게 다르면 "집 (도면 숫자)"를 붉게. 줄(row)마다 바깥으로 한 칸씩 물러난다. out = GET floorplan/compare */
export function dimChainSvg(pv, room, out, deg) {
  if (!out?.available) return "";
  const f = pv.sw(11), parts = [];
  for (const r of out.rows) {
    const m = spanMarks(room, r.side, r.from_wall, r.to_wall, deg, pv.sw(DIM_BASE_PX + r.row * DIM_STEP_PX));
    if (!m || r.built_mm == null) continue;
    const bad = r.status !== "ok";
    const dx = m.b[0] - m.a[0], dy = m.b[1] - m.a[1], L = Math.hypot(dx, dy) || 1, n = [(-dy / L) * pv.sw(4), (dx / L) * pv.sw(4)];
    const tick = (p) => line([p[0] - n[0], p[1] - n[1]], [p[0] + n[0], p[1] + n[1]], "dim-line", pv.sw(1.2));
    const label = bad ? `${mm(r.built_mm)} (도면 ${mm(r.drawing_mm)})` : mm(r.built_mm);
    const at = [(m.a[0] + m.b[0]) / 2 + m.out[0] * pv.sw(8), (m.a[1] + m.b[1]) / 2 + m.out[1] * pv.sw(8)];
    parts.push(line(m.a, m.b, "dim-line dim-main", pv.sw(1)) + tick(m.a) + tick(m.b)
      + (r.row === 0 ? m.ext.map(([p, q]) => line(p, q, "dim-ext", pv.sw(0.6))).join("") : "")
      + svgText(at[0], at[1], f, esc(label), `class="dim-len${bad ? " warn" : ""}" text-anchor="middle" dominant-baseline="middle"`, `stroke-width:${f * 250}px`, -deg));
  }
  return parts.length ? `<g class="dim-chain">${parts.join("")}</g>` : "";
}

/** 재는 선: 양 끝 눈금과 거리 글자 (평면도를 그린 pv에 덧그린다). toward = 글자를 쓸 쪽 */
function ruler(pv, deg, a, b, label, toward = null) {
  const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1, n = [(-dy / L) * pv.sw(7), (dx / L) * pv.sw(7)];
  const tick = (p) => line([p[0] - n[0], p[1] - n[1]], [p[0] + n[0], p[1] + n[1]], "mv-line", pv.sw(2));
  const f = pv.sw(13), s = toward && n[0] * toward[0] + n[1] * toward[1] < 0 ? -1.7 : 1.7;
  const text = svgText((a[0] + b[0]) / 2 + n[0] * s, (a[1] + b[1]) / 2 + n[1] * s, f, esc(label),
    `class="mv-len" text-anchor="middle" dominant-baseline="middle"`, `stroke-width:${f * 250}px`, -deg);
  return line(a, b, "mv-line", pv.sw(1.8)) + tick(a) + tick(b) + text;
}

/** 줄자 값을 넣으면 일어나는 일 (core.service: 도면 벽으로 바꾼 스캔 집은 값만 적고, 나머지는 잰 오차율로 다른 벽도 고친다) */
export const tapeHint = (project) => (project.floorplan?.applied?.by === "plan" ? "도면 치수로 만든 집이라 잰 값은 이 벽에만 적어요."
  : "벽 하나를 재면 스캔과의 오차율로 다른 벽도 모두 바로잡아요. 더 재면 평균 오차율을 쓰고, 잰 벽은 잰 값에 맞춰요.");

/** 저장한 뒤 한 줄: 측정 오차율 = |잰 길이 ÷ 스캔 길이 − 1| (잰 벽이 여럿이면 길이로 무게를 둔 평균, core reference.estimate) */
export function savedText(project) {
  const k = project.scene_state.house_scale || 1;
  return Math.abs(k - 1) < 0.0005 ? "잰 길이를 저장했어요" : `측정 오차 ${(Math.abs(k - 1) * 100).toFixed(1)}%를 다른 벽에도 반영했어요`;
}

const TABS = [["points", "두 점 재기"], ["wall", "벽 길이"], ["compare", "도면과 비교"]];

/** 치수 재기 창을 연다. onChange(): 줄자 값을 저장하거나 지운 뒤. start = 처음 볼 탭. done은 창이 닫히면 풀린다 */
export async function openMeasureView(pid, onChange, { start = "points" } = {}) {
  if (document.querySelector(".mv")) return null;
  // 영역 이름을 방 이름표에 입혀 영역 창과 같은 방 번호로 부른다 (영역을 못 읽어도 창은 연다)
  const load = () => Promise.all([api(`/api/projects/${pid}`), api(`/api/projects/${pid}/room`), api(`/api/projects/${pid}/floorplan/compare`),
    api(`/api/projects/${pid}/zones`).catch(() => [])]).then(([p, r, o, z]) => [p, withZoneNames(r, z), o]);
  let [project, room, out] = await load();
  const root = document.createElement("div");
  root.className = "mv";
  root.setAttribute("role", "dialog");
  root.setAttribute("aria-modal", "true");
  root.setAttribute("aria-label", "치수 재기");
  root.innerHTML = `
    <header class="mv-head"><b>치수 재기</b>
      <div class="mv-tabs" role="tablist">${TABS.map(([k, t]) => `<button type="button" role="tab" data-tab="${k}">${t}</button>`).join("")}</div>
      <button type="button" class="ghost small" id="mvClose">닫기</button></header>
    <div class="mv-body"><div class="mv-stage"><svg class="plan" id="mvPlan" aria-label="치수 재는 평면도"></svg></div>
      <aside class="mv-side-panel" id="mvSide" role="tabpanel"></aside></div>`;
  document.body.appendChild(root);
  const svg = root.querySelector("#mvPlan"), side = root.querySelector("#mvSide");
  let tab = start, points = [], hover = null, wall = null, picked = null, asked = null;
  let deg, names, geo, pv;
  const read = () => { deg = viewTurnDeg(project, room); names = wallNames(room, deg); geo = snapGeometry(room.walls); };

  const marks = () => {
    if (tab === "points") {
      const [a, b] = [points[0], points[1] || hover];
      const dot = (s) => (s ? `<circle class="mv-dot" cx="${s.point[0]}" cy="${s.point[1]}" r="${pv.sw(s.kind === "free" ? 3 : 5)}" style="stroke-width:${pv.sw(1.5)}px"/>` : "");
      return (a && b ? ruler(pv, deg, a.point, b.point, `${mm(distanceMm(a.point, b.point))}`) : "") + dot(a) + dot(b);
    }
    if (tab === "compare" && picked) {
      const m = spanMarks(room, picked.side, picked.from, picked.to, deg, pv.sw(34));
      if (!m) return dimChainSvg(pv, room, out, deg);
      const lit = room.walls.filter((w) => picked.line?.includes(w.wall_id)).map((w) => line(w.start, w.end, "mv-line", pv.sw(4))).join("");
      return dimChainSvg(pv, room, out, deg) + lit + m.ext.map(([p, q]) => line(p, q, "mv-ext", pv.sw(1))).join("") + ruler(pv, deg, m.a, m.b, picked.label, m.out);
    }
    return tab === "compare" ? dimChainSvg(pv, room, out, deg) : "";
  };
  const drawMarks = () => { const g = svg.querySelector("#mvMarks"); if (g) g.innerHTML = marks(); };
  const draw = () => {
    const box = svg.getBoundingClientRect();
    pv = planView(svg, room, { viewDeg: deg, hidden: project.scene_state.hidden_objects, hiddenOpenings: project.scene_state.hidden_openings,
      selectedWall: tab === "wall" ? wall : undefined, tips: tab !== "points", edgePx: out?.available ? DIM_EDGE_PX : undefined, size: box.width && box.height ? [box.width, box.height] : undefined });
    pv.layer.insertAdjacentHTML("beforeend", `<g id="mvMarks"></g>`);
    drawMarks();
  };

  const pointsPanel = () => {
    const [a, b] = [points[0], points[1] || hover];
    side.innerHTML = `<p class="mv-hint">평면도에서 두 곳을 차례로 누르세요. 벽 면과 모서리에 붙어요.</p>
      <p class="mv-big" aria-live="polite">${a && b ? `${mm(distanceMm(a.point, b.point))} <small>mm</small>` : "— <small>mm</small>"}</p>
      <dl class="mv-ends"><dt>시작</dt><dd>${a ? esc(endText(a, names)) : "—"}</dd><dt>끝</dt><dd>${b ? esc(endText(b, names)) : "—"}</dd></dl>
      ${points.length ? `<button type="button" class="ghost small" id="mvAgain">다시 재기</button>` : ""}
      <p class="mv-hint">벽 면에서 벽 면까지, 줄자로 재는 것과 같아요. 도면에 적힌 치수는 벽 가운데선 기준이라 벽 두께만큼 달라요.</p>`;
    side.querySelector("#mvAgain")?.addEventListener("click", () => { points = []; hover = null; pointsPanel(); drawMarks(); });
  };

  const wallPanel = () => {
    const w = room.walls.find((q) => q.wall_id === wall);
    const taped = w && w.measured?.length_m != null && (w.measured.by === "customer" || w.measured.by === "technician");
    const source = room.source === "floorplan_image" ? "도면" : "스캔·도면";
    const list = (title, exterior) => {
      const items = room.walls.filter((q) => names[q.wall_id].exterior === exterior).sort((a, b) => wallLength(b) - wallLength(a));
      return items.length ? `<h3>${title} <span class="muted">${items.length}</span></h3><ul class="mv-walls">${items.map((q) => `<li><button type="button" data-pick-wall="${esc(q.wall_id)}" aria-pressed="${q.wall_id === wall}">${esc(wallTitle(names[q.wall_id].name, wallLength(q)))}</button></li>`).join("")}</ul>` : "";
    };
    side.innerHTML = `${w ? `<div class="mv-card">
        <b>${esc(names[w.wall_id].name)}</b>
        <p class="mv-big">${fmtMm(wallLength(w))} <small>mm</small></p>
        <dl class="mv-ends"><dt>어디부터</dt><dd>${esc(names[w.wall_id].ends[0] ?? "열린 끝")}</dd><dt>어디까지</dt><dd>${esc(names[w.wall_id].ends[1] ?? "열린 끝")}</dd></dl>
        ${taped ? `<p class="mv-hint">줄자로 잰 값이에요. ${source} 길이 ${fmtMm(w.scanned.length_m)}, 차이 ${signed(Math.round((w.measured.length_m - w.scanned.length_m) * 1000))} mm</p>` : ""}
        <form id="mvTape"><p class="mv-hint">${tapeHint(project)}</p><label for="mvMm">줄자로 잰 길이 (mm)</label>
          <div class="mv-row"><input id="mvMm" inputmode="decimal" autocomplete="off" placeholder="${fmtMm(w.scanned.length_m)}" value="${taped ? fmtMm(w.measured.length_m) : ""}">
            <button class="primary small" type="submit">${asked ? "이 벽이 맞아요" : "저장"}</button>
            ${taped ? `<button class="ghost small" type="button" id="mvClear">지우기</button>` : ""}</div>
          <p class="mv-hint" id="mvAsk" role="alert"></p></form></div>`
      : `<p class="mv-hint">평면도에서 벽을 누르거나 아래 목록에서 고르세요.</p>`}
      ${list("바깥벽", true)}${list("안쪽 벽", false)}`;
    side.querySelectorAll("[data-pick-wall]").forEach((b) => (b.onclick = () => pickWall(b.dataset.pickWall)));
    const form = side.querySelector("#mvTape");
    if (!form) return;
    const done = async (message) => {
      [project, room, out] = await load();
      read(); asked = null; wallPanel(); draw(); toast(message ?? savedText(project));
      await onChange?.();
    };
    form.onsubmit = guard(async (e) => {
      e.preventDefault();
      const input = form.querySelector("#mvMm"), length_m = readLength(input.value, w.scanned.length_m);
      if (length_m == null) { toast("잰 길이를 숫자로 넣어 주세요", true); input.focus(); return; }
      const key = `${w.wall_id}:${length_m}`, go = form.querySelector("button[type=submit]"), was = go.textContent;
      go.disabled = true; go.textContent = "저장 중…"; // 집을 다시 만드느라 몇 초 걸린다
      try {
        await put(`/api/projects/${pid}/walls/${w.wall_id}/measured`, { length_m, by: "customer", confirm: asked === key });
        await done();
      } catch (err) {
        go.disabled = false; go.textContent = was;
        if (err.status !== 409) throw err;
        asked = key; // 많이 다르면 벽을 제대로 골랐는지 한 번만 묻는다
        form.querySelector("#mvAsk").textContent = err.message;
        go.textContent = "이 벽이 맞아요";
      }
    });
    side.querySelector("#mvClear")?.addEventListener("click", guard(async (e) => {
      const clear = e.currentTarget;
      clear.disabled = true;
      try {
        await api(`/api/projects/${pid}/walls/${w.wall_id}/measured`, { method: "DELETE" });
        await done("잰 값을 지웠어요");
      } finally { clear.disabled = false; }
    }));
  };
  const pickWall = (id) => { wall = id; asked = null; wallPanel(); draw(); side.scrollTop = 0; };

  const comparePanel = () => {
    side.innerHTML = compareHtml(out, names, room);
    const mark = (el, span) => {
      picked = span;
      side.querySelectorAll(".on").forEach((x) => x.classList.remove("on"));
      el.classList.add("on");
      drawMarks();
    };
    side.querySelectorAll("[data-row]").forEach((tr) => (tr.onclick = () => {
      const r = out.rows[+tr.dataset.row];
      mark(tr, { side: r.side, from: r.from_wall, to: r.to_wall, label: mm(r.built_mm ?? r.drawing_mm) });
    }));
    side.querySelectorAll("[data-conflict]").forEach((b) => (b.onclick = () => {
      const c = out.conflicts[+b.dataset.conflict];
      mark(b, { side: c.a.side, from: c.from_wall, to: c.wall_id, label: mm(c.built_mm), line: c.line_walls });
    }));
  };

  const show = (next) => {
    tab = next; hover = null; picked = null; asked = null;
    root.querySelectorAll("[data-tab]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === tab)));
    ({ points: pointsPanel, wall: wallPanel, compare: comparePanel })[tab]();
    draw();
  };

  // 누른 자리 (집 좌표 m). planView.toWorld는 5 cm 격자에 맞춰서 재는 데 쓰지 않는다
  const world = (e) => {
    const pt = svg.createSVGPoint();
    pt.x = e.clientX; pt.y = e.clientY;
    const p = pt.matrixTransform(pv.layer.getScreenCTM().inverse());
    return [p.x, p.y];
  };
  const snapped = (e) => snapPoint(world(e), geo, pv.sw(12), points.length === 1 ? points[0].point : null);
  svg.addEventListener("pointermove", (e) => {
    if (tab !== "points" || points.length === 2 || e.pointerType === "touch") return;
    hover = snapped(e);
    pointsPanel(); drawMarks();
  });
  svg.addEventListener("click", (e) => {
    if (tab === "wall") { const id = e.target?.dataset?.wall; if (id) pickWall(id); return; }
    if (tab !== "points") return;
    const s = snapped(e);
    if (points.length === 2) points = [];
    points.push(s);
    hover = null;
    pointsPanel(); drawMarks();
  });

  const ro = new ResizeObserver(() => draw());
  let closed;
  const done = new Promise((r) => (closed = r));
  const close = () => { ro.disconnect(); window.removeEventListener("hashchange", close); root.remove(); closed(); };
  root.addEventListener("keydown", (e) => {
    e.stopPropagation(); // 뒤 3D 화면의 단축키(지우기·되돌리기)가 먹지 않게
    if (e.key !== "Escape") return;
    if (tab === "points" && points.length) { points = []; hover = null; pointsPanel(); drawMarks(); return; }
    close();
  });
  window.addEventListener("hashchange", close);
  root.querySelector("#mvClose").onclick = close;
  root.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => show(b.dataset.tab)));
  read();
  show(tab);
  ro.observe(root.querySelector(".mv-stage"));
  root.querySelector("[data-tab]").focus();
  return { close, done };
}
