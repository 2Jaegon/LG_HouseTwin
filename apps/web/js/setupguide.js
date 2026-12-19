// 막 만든 집의 첫 맞추기 안내 (지예 12-15): '3D로 만들기' 뒤 본 화면에서 벽 수정 → 영역·설비를 차례로.
// 우리 집 질문(식구 수·가진 가전)은 뺐다 (지예 12-17).
// 예전에는 본 화면 전에 창 세 개를 차례로 띄웠다. 이제 3D를 먼저 보여 주고, 이 카드에서 하나씩 연다.
// 도면 없이 스캔만으로 만든 집은 '벽 치수 입력'부터: 줄자로 잰 벽 길이로 집 전체 크기를 먼저 맞춘다 (지예 12-15).
// 기록은 이 브라우저의 집별 화면 상태(uiState(pid).setup = {open, wall, zone, closed}). 막 만든 집인지는 집 정보(pending)로 본다.
import { esc } from "./core.js";

const SCAN_WALL = { key: "wall", label: "벽 치수 입력", text: "줄자로 잰 벽 길이로 스캔 오차를 구해 다른 벽도 맞춰요" };
const STEPS = [
  { key: "wall", label: "벽 수정", text: "잘못 읽힌 벽·문·창을 고쳐요" },
  { key: "zone", label: "영역·설비", text: "평면도에 주방·거실과 콘센트·급수·배수를 찍어요" },
];

/** 안내를 띄울지와 단계별 끝남. ui = uiState(pid), home = 집 정보(GET /home), scanOnly = 도면 없이 스캔만 */
export function guideState(ui, home, { scanOnly = false } = {}) {
  const s = ui?.setup || {};
  const done = { wall: !!s.wall, zone: !!s.zone };
  const steps = STEPS.map((x) => ({ ...(scanOnly && x.key === "wall" ? SCAN_WALL : x), done: done[x.key] }));
  const next = steps.find((x) => !x.done)?.key || null;
  // 막 만든 집이거나 한 번 연 안내만. 닫았으면 다시 안 띄운다 (위 '안내'·각 버튼으로 언제든 한다)
  const show = !!home && !s.closed && (!!home.pending || !!s.open);
  return { show, steps, next };
}

/** 영역이 하나도 없으면 도면 방 이름으로 채운다. 한 번 채운 집(ui.zoneFill)은 다 지워도 다시 채우지 않는다.
 *  read = 서버 영역 읽기, fill = 채우기({zones}), onFill = 채웠다고 적기. 못 읽으면 던진다 ('영역 없음'과 다르다) */
export async function zonesOrFill({ zones, ui, read, fill, onFill }) {
  if (zones?.length) return zones;
  const now = await read();
  if (now.length || ui?.zoneFill) return now;
  const made = (await fill().catch(() => null))?.zones || [];
  if (made.length) onFill?.();
  return made;
}

/** 카드 HTML. 다 끝나면 '다 했어요'로 닫는다 */
export function guideHtml(g) {
  const all = !g.next;
  return `<header><b>${all ? "우리 집을 다 맞췄어요" : "우리 집 맞추기"}</b><button type="button" class="ghost small" data-guide-close>${all ? "닫기" : "나중에"}</button></header>
    <ol>${g.steps.map((x, i) => `<li class="${x.done ? "done" : x.key === g.next ? "now" : ""}">
      <button type="button" data-guide-step="${esc(x.key)}"${x.key === g.next ? ' aria-current="step"' : ""} aria-label="${i + 1}단계 ${esc(x.label)}${x.done ? ", 끝남" : ""}. ${esc(x.text)}">
        <span class="sg-mark" aria-hidden="true">${x.done ? "✓" : i + 1}</span>
        <span><b>${esc(x.label)}</b></span></button></li>`).join("")}</ol>`;
}
