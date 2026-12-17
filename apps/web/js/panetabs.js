// 판 안 기능 탭 (지예 12-17: 사이드바 하나에 다 몰지 말고 창·문 카드처럼 위에 페이지를 나눈다. ui-rules.md 12장)
// 칸은 모두 그려 두고 고른 탭 칸만 보인다. 그래서 칸 안 단추·입력 연결은 탭과 상관없이 그대로 돈다
const q = (s) => String(s).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");

/** tabs: [[key, 이름, 설명(title)?], ...] */
export const paneTabs = (label, tabs, cur) => `<div class="seg2 op-tabs pane-tabs" role="tablist" aria-label="${q(label)}" style="--n:${tabs.length}">${tabs
  .map(([k, t, tip]) => `<button type="button" role="tab" data-pane-tab="${k}" class="${k === cur ? "on" : ""}" aria-selected="${k === cur}"${tip ? ` title="${q(tip)}"` : ""}>${t}</button>`)
  .join("")}</div>`;

/** 탭 칸 표시: 고른 탭이 아니면 숨긴다 */
export const paneAttr = (k, cur) => `data-pane="${k}"${k === cur ? "" : " hidden"}`;

/** box 안 탭 단추를 잇는다. onPick(key): 고른 탭을 기억해 두는 곳 (다시 그려도 그 탭으로) */
export function wirePaneTabs(box, onPick) {
  const tabs = box.querySelectorAll("[data-pane-tab]");
  tabs.forEach((b) => (b.onclick = () => {
    const k = b.dataset.paneTab;
    tabs.forEach((x) => { const on = x === b; x.classList.toggle("on", on); x.setAttribute("aria-selected", String(on)); });
    box.querySelectorAll("[data-pane]").forEach((s) => (s.hidden = s.dataset.pane !== k));
    onPick?.(k);
  }));
}

/** 숨은 탭 칸 안의 el로 보낼 때(스크롤·포커스) 그 탭을 먼저 연다 */
export function revealPane(el) {
  const pane = el?.closest?.("[data-pane]");
  if (!pane?.hidden) return;
  for (let box = pane.parentElement; box; box = box.parentElement) {
    const tab = box.querySelector?.(`[data-pane-tab="${pane.dataset.pane}"]`);
    if (tab) { tab.click(); return; }
  }
}
