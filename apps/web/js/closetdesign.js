// 도면 붙박이장 디자인 판: 추천 조합 · 문 · 색 · 손잡이 · 자리. 무엇이 되는지(손잡이·문짝 수)는 서버가 준 값만 쓴다.
import { paneAttr, paneTabs, wirePaneTabs } from "./panetabs.js";

const esc = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
export const DOOR_LABEL = { flat: "민자", slim: "얇은 테두리", shaker: "쉐이커", rib: "세로 살", mirror: "거울", glass: "유리" };
const HANDLE_LABEL = { bar_long: "긴 바", bar_short: "짧은 바", edge: "세로 라인", groove: "홈", knob: "둥근 손잡이", push: "손잡이 없음" };
const HANDLE_TIP = { groove: "문 옆 홈에 손가락을 넣어 열어요", push: "문을 눌러서 열어요", edge: "문 높이만큼 긴 얇은 손잡이예요" };
const TABS = [["set", "추천"], ["door", "문"], ["front", "색"], ["handle", "손잡이"], ["spot", "자리"]];
const METALS = ["black", "steel", "brass"];
const TONES = [["무광 · 유광", ["matte", "gloss"]], ["나무", ["wood"]], ["돌 · 미장", ["stone", "stone_veined", "travertine", "plaster"]]];

export const PRESETS = [
  { name: "웜화이트 라인", design: { door: "flat", open: "hinged", handle: "edge", front: "warmwhite_matte", metal: "steel" } },
  { name: "그레이지 홈", design: { door: "flat", open: "hinged", handle: "groove", front: "greige_matte", metal: "black" } },
  { name: "라이트오크 살", design: { door: "rib", open: "hinged", handle: "push", front: "lightoak", metal: "black" } },
  { name: "세이지 쉐이커", design: { door: "shaker", open: "hinged", handle: "knob", front: "sage_matte", metal: "brass" } },
  { name: "거울 미닫이", design: { door: "mirror", open: "sliding", front: "warmwhite_matte", metal: "steel" } },
  { name: "월넛 유리", design: { door: "glass", open: "hinged", handle: "edge", front: "walnut", metal: "black" } },
];

/** 저장할 다음 디자인. 여는 방식이 바뀌면 문짝 수는 비워 장 폭에 맞게 다시 정하게 한다 */
export function nextDesign(saved, patch) {
  const next = { ...saved, ...patch };
  if (patch.open && patch.open !== saved?.open) delete next.doors;
  return next;
}
/** 다른 장에 나눠 줄 값. 문짝 수는 장마다 폭이 달라서 뺀다 */
export function shareable(d) {
  return { door: d.door, open: d.open, ...(d.handle ? { handle: d.handle } : {}), front: d.front.id, metal: d.metal.id };
}
/** 장 a가 이미 look과 같은지. 미닫이를 못 다는 좁은 장은 여는 방식과 손잡이를 빼고 본다 */
export const sameLook = (a, look) => a.door === look.door && a.front.id === look.front.id && a.metal.id === look.metal.id
  && (!a.opens.includes(look.open) || (a.open === look.open && a.handle === look.handle));
/** 판을 다시 그린 뒤 누르던 단추로 초점을 돌려놓을 선택자 */
export const focusKey = (b) => b.id ? `#${b.id}` : b.dataset.doors ? `[aria-label="${b.getAttribute("aria-label")}"]`
  : [...b.attributes].filter((a) => a.name.startsWith("data-")).map((a) => `[${a.name}="${a.value}"]`).join("");

const INK = "rgba(38,34,30,.45)";
/** 문 두 짝 정면 그림 (고른 색·손잡이 그대로) */
export function elevation(d) {
  const W = 64, H = 76, mid = W / 2, slide = d.open === "sliding", hex = d.front.hex, rim = d.metal.hex;
  const doors = [[3, mid - 0.5], [mid + 0.5, W - 3]].map(([x0, x1], i) => {
    const w = x1 - x0, box = (inset, fill, extra = "") => `<rect x="${x0 + inset}" y="${5 + inset}" width="${w - inset * 2}" height="${65 - inset * 2}" fill="${fill}" ${extra}/>`;
    const line = `stroke="${INK}" stroke-width=".8"`;
    let s = box(0, hex, line);
    if (d.door === "slim") s += box(2.5, "none", line);
    if (d.door === "shaker") s += box(5.5, "rgba(0,0,0,.05)", line);
    if (d.door === "rib") s += Array.from({ length: 8 }, (_, k) => `<path d="M${x0 + (w * (k + 1)) / 9} 5v65" stroke="${INK}" stroke-width=".7"/>`).join("");
    if (d.door === "mirror") s += box(0, rim) + box(1.6, "#dfe8ea") + `<path d="M${x0 + 5} 40 ${x1 - 5} 20M${x0 + 5} 47 ${x1 - 11} 31" stroke="#fff" stroke-width="1.6"/>`;
    if (d.door === "glass") s += box(0, rim) + box(2, "#a58c74") + `<path d="M${x0 + 2} 26h${w - 4}M${x0 + 2} 46h${w - 4}" stroke="rgba(255,255,255,.45)" stroke-width="1.2"/>`;
    if (slide) s += `<path d="M${x0 + 0.9} 5v65M${x1 - 0.9} 5v65" stroke="${rim}" stroke-width="1.8"/>`;
    return s + (slide ? "" : pull(d.handle, i, mid, rim));
  }).join("");
  return `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true"><rect x="1" y="2" width="${W - 2}" height="72" rx="1" fill="${hex}" stroke="${INK}" stroke-width=".8"/>${doors}<path d="M3 72h${W - 6}" stroke="${INK}" stroke-width="1.6"/></svg>`;
}
function pull(kind, i, mid, hex) {
  const way = i ? 1 : -1, x = mid + way * 4;
  if (kind === "bar_long") return `<path d="M${x} 25v25" stroke="${hex}" stroke-width="1.8" stroke-linecap="round"/>`;
  if (kind === "bar_short") return `<path d="M${x} 36v9" stroke="${hex}" stroke-width="2" stroke-linecap="round"/>`;
  if (kind === "knob") return `<circle cx="${x}" cy="40" r="1.9" fill="${hex}"/>`;
  if (kind === "groove") return `<path d="M${mid + way * 1.6} 5v65" stroke="${hex}" stroke-width="2.2"/>`;
  if (kind === "edge" && i) return `<path d="M${mid + 1.6} 5v65" stroke="${hex}" stroke-width="1.8"/>`;
  return "";
}

const tile = (attr, on, art, label, tip = "") => `<button type="button" class="cd-tile${on ? " on" : ""}" ${attr} aria-pressed="${on}"${tip ? ` title="${esc(tip)}"` : ""}>${art}<span>${esc(label)}</span></button>`;
const swatch = (f, on, part) => `<button type="button" class="cab-sw k-${esc(f.kind)}${on ? " on" : ""}" data-fpart="${part}" data-fin="${esc(f.id)}" aria-pressed="${on}" title="${esc(f.label)}" aria-label="${esc(f.label)}" style="--sw:${esc(f.hex)}"><i></i></button>`;
const tiles = (label, body) => `<div class="cd-tiles" role="group" aria-label="${label}">${body}</div>`;

/** d: 서버가 정한 지금 디자인. count: 집 안 붙박이장 수, same: 모두 같은 디자인인지, spot: 자리 탭 내용 */
export function closetPanelHtml({ name, size, d, tab, finishes, count = 1, same = false, spot = "" }) {
  const on = TABS.some(([k]) => k === tab) ? tab : "set";
  const page = (k, body) => `<div class="cab-page" role="tabpanel" ${paneAttr(k, on)}>${body}</div>`;
  const metals = METALS.map((id) => finishes.handle?.find((f) => f.id === id)).filter(Boolean);
  const finOf = (group, id) => finishes[group]?.find((f) => f.id === id) || d[group === "panel" ? "front" : "metal"];
  const slide = d.open === "sliding", leafCm = Math.round((size.w / d.doors) * 100);
  const step = (n, text, label, off) => `<button type="button" class="ghost small" data-doors="${n}" aria-label="${label}"${off ? " disabled" : ""}>${text}</button>`;
  const openBtn = (k, label) => { const off = !d.opens.includes(k); return `<button type="button" data-open="${k}" class="${d.open === k ? "on" : ""}" aria-pressed="${d.open === k}"${off ? ` disabled title="폭 120, 높이 160, 깊이 30 cm가 넘는 장에만 달 수 있어요"` : ""}>${label}</button>`; };
  const set = PRESETS.filter((p) => d.opens.includes(p.design.open)).map((p) => {
    const look = { ...p.design, front: finOf("panel", p.design.front), metal: finOf("handle", p.design.metal) };
    return tile(`data-preset="${PRESETS.indexOf(p)}"`, d.door === look.door && d.open === look.open && (d.handle || undefined) === look.handle && d.front.id === look.front.id && d.metal.id === look.metal.id, elevation(look), p.name);
  }).join("");
  const door = `<div class="seg2" role="group" aria-label="여는 방식">${openBtn("hinged", "여닫이")}${openBtn("sliding", "미닫이")}</div>
    <div class="cd-count"><span>문짝</span>${step(d.doors - 1, "−", "문짝 줄이기", d.doors <= d.doors_min)}<b aria-live="polite">${d.doors}짝</b>${step(d.doors + 1, "+", "문짝 늘리기", d.doors >= d.doors_max)}<em title="문 한 짝의 폭">한 짝 ${leafCm} cm</em></div>
    ${tiles("문 스타일", Object.entries(DOOR_LABEL).map(([k, l]) => tile(`data-door="${k}"`, d.door === k, elevation({ ...d, door: k, handle: d.fits[k].includes(d.handle) ? d.handle : d.fits[k][0] }), l)).join(""))}`;
  const front = `<p class="cd-now"><b>${esc(d.front.label)}</b></p>${TONES.map(([label, kinds]) => {
    const list = (finishes.panel || []).filter((f) => kinds.includes(f.kind));
    return list.length ? `<div class="cab-finrow"><span>${label}</span><div class="cab-sws" role="group" aria-label="${label}">${list.map((f) => swatch(f, f.id === d.front.id, "front")).join("")}</div></div>` : "";
  }).join("")}`;
  const handle = `${slide ? "" : tiles("손잡이", d.handles.map((k) => tile(`data-handle="${k}"`, d.handle === k, elevation({ ...d, handle: k }), HANDLE_LABEL[k], HANDLE_TIP[k])).join(""))}
    <div class="cab-finrow"><span>${slide ? "문틀 색" : "손잡이 색"}</span><div class="cab-sws" role="group" aria-label="${slide ? "문틀 색" : "손잡이 색"}">${metals.map((f) => swatch(f, f.id === d.metal.id, "metal")).join("")}</div></div>`;
  const foot = `${count > 1 ? `<button type="button" class="ghost small" id="closetAll" title="문짝 수는 장마다 폭에 맞춰요"${same ? " disabled" : ""}>${same ? `붙박이장 ${count}개 모두 같아요` : `붙박이장 ${count}개 모두 같게`}</button>` : ""}
    ${d.custom ? `<button type="button" class="ghost small" id="closetReset">처음 모습</button>` : ""}`;
  return `<div class="cab-panel cd-panel">
    <div class="cab-head"><div><h2 class="insp-name">${esc(name)}</h2><p class="insp-meta">${size.w.toFixed(2)} × ${size.d.toFixed(2)} m · 높이 ${size.h.toFixed(2)} m</p></div>
      <button type="button" class="ghost small insp-close" id="inspClose" aria-label="선택 풀기">닫기</button></div>
    ${paneTabs("붙박이장", TABS, on)}
    ${page("set", tiles("추천 조합", set))}${page("door", door)}${page("front", front)}${page("handle", handle)}${page("spot", spot)}
    <div class="cd-foot">${foot}</div></div>`;
}

/** on: {tab(k), pick(patch), preset(design), all(), reset(), close()} */
export function wireClosetPanel(box, on) {
  wirePaneTabs(box, on.tab);
  const each = (sel, fn) => box.querySelectorAll(sel).forEach((b) => (b.onclick = () => (b.classList.contains("on") && !on.busy?.()) || fn(b.dataset))); // 저장 중에는 표시가 옛것이라 다시 받는다
  each("[data-preset]", (s) => on.preset(PRESETS[s.preset].design));
  each("[data-open]", (s) => on.pick({ open: s.open }));
  each("[data-door]", (s) => on.pick({ door: s.door }));
  each("[data-doors]", (s) => on.pick({ doors: Number(s.doors) }));
  each("[data-handle]", (s) => on.pick({ handle: s.handle }));
  each("[data-fpart]", (s) => on.pick({ [s.fpart]: s.fin }));
  box.querySelector("#closetAll")?.addEventListener("click", on.all);
  box.querySelector("#closetReset")?.addEventListener("click", on.reset);
  box.querySelector("#inspClose").onclick = on.close;
}
