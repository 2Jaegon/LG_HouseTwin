// 하우니와 설계하기 판 탭 (지예 12-17, ui-rules.md 12장). 단계 칸(.pfl 바로 아래 칸)을 그린 뒤 탭 칸으로 묶는다.
// 칸 안 단추 연결은 그대로 두고 보이는 칸만 바꾼다. 설명 문장은 칸 제목의 title로 옮긴다
import { paneTabs, wirePaneTabs } from "./panetabs.js";
import { furnitureReviewStep } from "./hauniguided.js";

export const HD_TABS = [["space", "공간"], ["apps", "가전"], ["wish", "설계 조건"], ["preview", "미리보기", "미리보기는 집을 바꾸지 않아요"]];
const BY_SECTION = { location: "space", scope: "space", appliances: "apps", "model-picker": "apps", site: "wish", preferences: "wish",
  reference: "wish", wishes: "wish", "design-style": "wish", "furniture-review": "wish", "design-profiles": "wish", "area-finishes": "wish", interests: "wish", results: "preview" };

/** 칸 하나가 들어갈 탭. c: {section, preview, browse}, prev: 바로 앞 칸의 탭 */
export const hdPaneOf = (c, prev = "space") => BY_SECTION[c.section] || (c.preview ? "preview" : c.browse ? "apps" : prev);

/** 보일 탭: 고른 탭이 있으면 그것, 공간을 아직 안 골랐으면 공간, 아니면 공간 다음 탭 */
export const hdPick = (present, saved, zoneSet) => present.includes(saved) ? saved : !zoneSet ? present[0] : present.find((k) => k !== "space") || present[0];

/** 화면에서 빼고 title로 옮길 설명 문장. 상태·숫자 줄과 '~하면 ~돼요' 같은 못 누르는 이유는 남긴다 */
export const isTip = (t) => t.length >= 18 && !t.includes("…") && !/\S면 /.test(t) && /(요|다)\.?$/.test(t);

const tipTo = (host, t) => { if (host) host.title = host.title ? `${host.title} ${t}` : t; };

/** st.hdTab: 고른 탭, st.hdZone: 탭을 고를 때 공간. 공간이 바뀌면 다음 단계 탭으로 간다 */
export function hauniPanes(mount, st, onChange) {
  const pfl = mount.querySelector(".pfl");
  if (!pfl) return;
  const zone = st.flow?.zone?.zone_id || null;
  if (zone !== st.hdZone) { st.hdZone = zone; st.hdTab = null; }
  const footer = pfl.querySelector(':scope > [data-panel-section="furniture-review"]');
  if (footer) pfl.after(footer);
  let prev = "space";
  const kids = [...pfl.children].map((el) => {
    const k = hdPaneOf({ section: el.dataset?.panelSection, preview: !!el.querySelector?.("[data-hd-area-apply]") || el.getAttribute?.("role") === "status", browse: !!el.querySelector?.("[data-hd-browse]") }, prev);
    prev = k; return [el, k];
  });
  if (footer) kids.push([footer, "wish"]);
  const present = HD_TABS.map(([k]) => k).filter((k) => kids.some(([, x]) => x === k));
  if (present.length < 2) return;
  const step = st.flow && furnitureReviewStep(st.flow);
  const cur = hdPick(present, st.hdTab || (step ? "wish" : null), !!zone);
  kids.forEach(([el, k]) => { el.dataset.pane = k; el.hidden = k !== cur; });
  pfl.classList.add("hd-panes");
  const wishLabel = { furniture: "가구 선택", construction: "배치 조건", finish: "스타일·마감" }[step];
  const tabs = HD_TABS.filter(([k]) => present.includes(k)).map(tab =>
    tab[0] === "wish" && wishLabel ? ["wish", wishLabel] : tab);
  pfl.insertAdjacentHTML("beforebegin", paneTabs("하우니와 설계하기", tabs, cur));
  // 설명 문장 → 그 칸 제목(h4·summary)의 title
  pfl.querySelectorAll("p.hint-sm, .pfl-sub > small, .hd-existing > p > small, .pfl-step > p:not([class]), .pfl-step > header small").forEach((p) => {
    const t = p.textContent.trim();
    if (!isTip(t) || p.closest("[role=status],[role=alert],.pfl-err")) return;
    const head = p.tagName === "SMALL" ? p.previousElementSibling : p.parentElement.closest("section, details")?.querySelector(":scope > h4, :scope > summary");
    tipTo(head || p.parentElement, t);
    p.remove();
  });
  st.hdTab = cur;
  wirePaneTabs(mount, (k) => { st.hdTab = k; onChange?.(k); });
}
