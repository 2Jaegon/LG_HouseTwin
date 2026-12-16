// 제거하기에서 문·창이 달린 벽을 누르면 벽과 그 벽의 문·창 중 무엇을 지울지 고르는 작은 메뉴 (지예 12-16).
// 벽 확인 화면(wallcheck.js)·3D·평면도 벽 제거(remodel.js)가 같이 쓴다. 문·창이 없는 벽은 부르지 않고 바로 벽을 지운다.

const NAME = { door: "문", window: "창", opening: "트인 곳" };
const GAP = 8, EDGE = 10;

/** 고를 것: 벽, 그 벽의 문·창을 벽을 따라 순서대로. ops: {id, type, offset_m}. 같은 종류가 여럿이면 번호를 붙인다 */
export function removeItems(ops) {
  const list = [...ops].sort((a, b) => a.offset_m - b.offset_m), kind = (o) => NAME[o.type] ? o.type : "door";
  const total = {}, seen = {};
  for (const o of list) total[kind(o)] = (total[kind(o)] || 0) + 1;
  return [{ key: "wall", label: "벽 지우기" }, ...list.map((o) => {
    const k = kind(o), n = (seen[k] = (seen[k] || 0) + 1), name = NAME[k] + (total[k] > 1 ? ` ${n}` : "");
    return { key: o.id, label: k === "opening" ? `${name} 막기` : `${name} 지우기` };
  })];
}

/** 메뉴 왼쪽 위: 누른 자리 오른쪽 아래, 화면 끝에 닿으면 반대쪽으로 */
export function menuSpot(x, y, mw, mh, vw, vh) {
  const left = x + GAP + mw > vw - EDGE ? x - GAP - mw : x + GAP;
  const top = y + GAP + mh > vh - EDGE ? y - GAP - mh : y + GAP;
  return [Math.max(EDGE, left), Math.max(EDGE, top)];
}

/** 누른 화면 자리(x, y)에 removeItems 메뉴를 띄우고 고른 key("wall" 또는 문·창 id)를, 바깥을 누르거나 Esc면 null을 돌려준다.
 * onHover(key | null): 메뉴에서 가리킨 것을 그림에 표시하게 (어느 창이 '창 1'인지) */
export function askRemove({ x, y, items, onHover = () => {} }) {
  document.querySelector(".rm-choice")?.dispatchEvent(new Event("rm-close"));
  return new Promise((resolve) => {
    const box = document.createElement("div");
    box.className = "rm-choice";
    box.setAttribute("role", "menu");
    box.setAttribute("aria-label", "지울 것 고르기");
    box.innerHTML = items.map((c) => `<button type="button" role="menuitem" data-rm="${c.key.replace(/[&<>"']/g, "")}">${c.label}</button>`).join("");
    document.body.append(box);
    const [l, t] = menuSpot(x, y, box.offsetWidth, box.offsetHeight, innerWidth, innerHeight);
    box.style.left = `${l}px`; box.style.top = `${t}px`;
    let open = true;
    const done = (v) => {
      if (!open) return;
      open = false;
      onHover(null);
      box.remove();
      removeEventListener("pointerdown", outside, true); removeEventListener("keydown", key, true);
      resolve(v);
    };
    // 바깥을 누르면 닫기만 한다: 그 누르기가 밑의 벽을 또 지우지 않게 뒤따르는 pointerup·click까지 삼킨다
    const swallow = (e) => { e.stopPropagation(); e.preventDefault(); };
    const outside = (e) => {
      if (box.contains(e.target)) return;
      swallow(e); done(null);
      for (const t of ["pointerup", "click"]) addEventListener(t, swallow, { capture: true, once: true });
      setTimeout(() => { for (const t of ["pointerup", "click"]) removeEventListener(t, swallow, true); }, 600);
    };
    const key = (e) => { if (e.key === "Escape") { e.stopPropagation(); done(null); } };
    box.addEventListener("rm-close", () => done(null));
    const hover = (e) => onHover(e.target.closest?.("[data-rm]")?.dataset.rm ?? null);
    box.addEventListener("pointerover", hover); box.addEventListener("focusin", hover);
    box.onclick = (e) => { const k = e.target.closest("[data-rm]")?.dataset.rm; if (k) done(k); };
    // 바로 듣는다: 메뉴를 띄운 누르기는 창(window) 잡기 단계를 이미 지나서 이 메뉴를 닫지 않는다 (3D가 무거워 틀이 늦어도 Esc가 먹게)
    addEventListener("pointerdown", outside, true); addEventListener("keydown", key, true);
    box.querySelector("button").focus({ preventScroll: true });
  });
}
