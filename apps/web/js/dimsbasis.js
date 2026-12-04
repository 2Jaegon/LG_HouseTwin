// 검사 치수 보여 주기 (PROGRESS.md 2026-12-04 ⑥): 고른 가전·장을 무엇으로 검사하는지, 화면에 그린 모델과 어디가 다른지.
// 검사 상자 = 배치 크기(size_m)와 놓는 면(base_m)에서 drop_m만큼 내린 높이 (collide.js span과 같다).
// 화면 모델 = 뷰어가 장면에서 잰 외곽 (viewer.drawnBox). 늘이거나 줄이지 않은 원래 모델이다.
import { body, span } from "./collide.js";
import { layout } from "./cabinet.js";

export const MODEL_TOL_MM = 3; // 모델 표현 오차 (tests/integration/test_product_models.py TOL_MM). 설치 공차가 아니다
const AXIS_KO = { w: "폭", h: "높이", d: "깊이" };
const SIDE_KO = { front: "앞으로", top: "위로" };

const r = (v) => Math.round(v * 1000);
// core.js와 같은 꼴 (core.js는 문서를 바로 만져서 node 테스트에서 못 부른다)
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const mm = (v) => `${Math.round(v).toLocaleString("en-US")}`;

/** x: 배치, prod: 카탈로그 제품(없으면 맞춤장·꾸미기), drawn: 화면에서 잰 상자 {w,h,d,y0,y1} (m) 또는 null */
export function dimsBasis(x, prod, drawn) {
  const [y0, y1] = span(x), [, oy1] = span(x, true), b = body(x);
  // check: 설치 규격을 보는 본체 (공식·설계 치수). outer: 겹침·통로를 보는 외곽 (collide.body와 같다: 본체 + env_m)
  const check = { w: r(x.size_m[0]), h: r(x.size_m[1]), d: r(x.size_m[2]), y0: r(y0), y1: r(y1) };
  const outer = { w: r(b.w), h: r(oy1 - y0), d: r(b.d), y0: r(y0), y1: r(oy1) };
  const source = x.cab ? "맞춤장 설계값" : prod?.source_url ? "LGE.COM 공식 치수" : "가구 기본 크기";
  if (!drawn) return { check, outer, source, drawn: null, diffs: [], same: null };
  const d = { w: r(drawn.w), h: r(drawn.h), d: r(drawn.d), y0: r(drawn.y0), y1: r(drawn.y1) };
  const diffs = ["w", "h", "d"].map((axis) => ({ axis, mm: d[axis] - check[axis] })).filter((q) => Math.abs(q.mm) > MODEL_TOL_MM);
  const off = ["w", "h", "d", "y0"].some((k) => Math.abs(d[k] - outer[k]) > MODEL_TOL_MM); // 화면과 겹침 외곽이 다르면 고칠 것
  return { check, outer, source, drawn: d, diffs, same: !off };
}

/** 맞춤장에서 본체(outer_mm) 밖으로 나온 부재: 손잡이(앞), 천장 마감판·수전(위). cabinet.js layout 그대로 잰다 */
export function cabExtras(cab) {
  const { h, d } = cab.outer_mm, out = [];
  const add = (label, side, v) => {
    if (v <= 0.5) return;
    const old = out.find((e) => e.label === label && e.side === side);
    if (old) old.mm = Math.max(old.mm, Math.round(v));
    else out.push({ label, side, mm: Math.round(v) });
  };
  for (const p of layout(cab).parts) {
    const [, , z0, , y1, z1] = p.box;
    if (p.role === "handle") add("손잡이", "front", Math.max(z1 - d / 2, -d / 2 - z0));
    else if (p.name === "top_fill") add("천장 마감판", "top", y1 - h);
    else if (p.role === "faucet") add("수전", "top", y1 - h);
  }
  return out;
}

export function dimsHtml(b, extras = []) {
  const c = b.check;
  const height = c.y0 !== 0 ? ` · 높이 ${mm(c.y0)} ~ ${mm(c.y1)} mm` : "";
  const rows = [`<p class="dims-check"><b>검사 치수</b> ${mm(c.w)} × ${mm(c.h)} × ${mm(c.d)} mm <span class="muted">(폭 × 높이 × 깊이 · ${esc(b.source)}${height})</span></p>`];
  const bigger = b.diffs.map((q) => `${AXIS_KO[q.axis]} ${mm(Math.abs(q.mm))} mm 더 ${q.mm > 0 ? "커요" : "작아요"}`);
  if (b.same === true && !bigger.length) rows.push(`<p class="hint-sm">화면 모델도 같은 크기·높이로 그려요 (모델 표현 오차 ${MODEL_TOL_MM} mm 이내)</p>`);
  else if (b.same === true) rows.push(`<p class="hint-sm">화면 모델은 공식 치수보다 ${bigger.join(", ")} (${mm(b.drawn.w)} × ${mm(b.drawn.h)} × ${mm(b.drawn.d)} mm). 겹침·통로 검사는 이 크기로, 설치 규격은 공식 치수로 봐요</p>`);
  else if (b.same === false) rows.push(`<p class="hint-sm warn">화면 모델(${mm(b.drawn.w)} × ${mm(b.drawn.h)} × ${mm(b.drawn.d)} mm, 밑면 ${mm(b.drawn.y0)} mm)이 겹침 검사 외곽(${mm(b.outer.w)} × ${mm(b.outer.h)} × ${mm(b.outer.d)} mm)과 달라요</p>`);
  if (extras.length) rows.push(`<p class="hint-sm">본체 밖 부재(겹침·통로 검사에 넣어요): ${extras.map((e) => `${esc(e.label)} ${SIDE_KO[e.side]} ${mm(e.mm)} mm`).join(", ")}</p>`);
  return `<div class="dims-basis">${rows.join("")}</div>`;
}
