// 하우니가 창을 고친다 (지예 12-22: 벽을 골라 '창문 지우고 하나의 통창으로 바꿔 줘'가 적용 안 됨).
// 무엇을 지우고 어디에 어떤 창을 넣을지는 서버가 계산해 둔다 (core/service_window.py, 창·문 모드와 같은 계산으로 미리 재 봄).
// 여기서는 커서가 창을 하나씩 눌러 지우고, 새 창을 한쪽 끝에서 다른 끝까지 끌어 넣는다. 일은 창·문 모드와 같은 API로 하고
// 되돌리기 한 번에 원래대로 (deps.batch).
import { esc } from "./core.js";
import { cursorRun, runSteps } from "./hauniact.js";

const mm = (m) => Math.round(m * 1000).toLocaleString("ko-KR");

/** 커서가 할 일 차례: 창마다 '지우기', 그다음 새 창 '넣기'(한쪽 끝을 누르고 다른 끝까지 끈다).
 *  deps: screenOf(xz, y) 화면 좌표 (null이면 커서는 그대로), hide(id) 지우기, add(wall_id, body) 넣기 */
export function windowSteps(d, deps, cursor) {
  const steps = (d.remove || []).map((g, i, all) => ({
    say: `${g.type === "door" ? "문" : "창"}${all.length > 1 ? ` ${i + 1}` : ""} 지우기`, why: `폭 ${mm(g.width_m)} mm`,
    at: () => deps.screenOf(g.at, g.y), act: () => deps.hide(g.opening_id), after: 200,
  }));
  const a = d.add;
  if (a) {
    const body = { type: a.type, offset_m: a.offset_m, width_m: a.width_m, height_m: a.height_m, sill_m: a.sill_m, style: a.style };
    steps.push({
      say: a.style === "fixed" ? "통창 넣기" : "창 넣기",
      why: `폭 ${mm(a.width_m)} · 높이 ${mm(a.height_m)} mm${a.sill_m < 0.01 ? " · 바닥부터" : ` · 창 아래 ${mm(a.sill_m)} mm`}`,
      at: () => deps.screenOf(a.ends[0], a.y),
      act: async () => {
        if (!cursor.skipped) { const b = await deps.screenOf(a.ends[1], a.y); if (b) await cursor.moveTo(b); } // 끌어서 폭을 잡는다
        await deps.add(d.wall_id, body);
      },
    });
  }
  return steps;
}

/** deps (remodel.js): frame(wall_id, pts) 그 벽이 보이게, screenOf, hide, add, batch(fn) 되돌리기 한 번, refresh(),
 *  undo() 되돌리기, openBot·botOpen·alive·scroll (커서) */
export function windowFlow(deps) {
  let busy = false;
  async function start(box, d) {
    if (busy) { box.innerHTML = "<p>지금 창을 고치는 중이에요. 끝난 뒤 다시 말해 주세요.</p>"; return; }
    busy = true;
    box.innerHTML = `<p>${esc(d.message)}</p><p class="sp-go" role="status">창을 고치는 중<small>화면을 누르면 건너뛰어요</small></p>`;
    deps.scroll?.();
    let fail = null;
    try {
      const pts = [...(d.remove || []).map((g) => g.at), ...(d.add?.ends || [])];
      await deps.frame(d.wall_id, pts);
      await cursorRun(deps, (cursor) => deps.batch(() => runSteps(windowSteps(d, deps, cursor), { cursor, alive: deps.alive })
        .catch((e) => { fail = e; })));
      await deps.refresh();
    } catch (e) { fail = e; } finally { busy = false; }
    if (!deps.alive()) return;
    const done = d.add ? (d.add.style === "fixed" ? "통창을 넣었어요" : "창을 넣었어요") : "창을 지웠어요";
    box.innerHTML = fail
      ? `<p>${esc(d.message)}</p><p class="ag-no">${esc(fail.message || "고치지 못했어요")}</p>`
      : `<p>${esc(done)}${d.why ? ` <small class="sp-note">${esc(d.why)}</small>` : ""}</p><div class="chips ag-chips"><button type="button" class="chip" data-win-undo>되돌리기</button></div>`;
    const u = box.querySelector("[data-win-undo]");
    if (u) u.onclick = () => { u.disabled = true; deps.undo(); };
    deps.scroll?.();
  }
  return { start };
}
