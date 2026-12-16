// 제거하기에서 누른 자리에 문·창이 있으면 무엇을 지울지 고르는 작은 메뉴 (지예 12-16).
// 벽 확인 화면(wallcheck.js)·3D·평면도 벽 제거(remodel.js)가 같이 쓴다. 문·창이 없으면 부르지 않고 바로 벽을 지운다.

const NAME = { door: "문 지우기", window: "창 지우기", opening: "트인 곳 막기" };
const GAP = 8, EDGE = 10;

/** 고를 것: [벽, 누른 문·창] */
export const removeChoices = (type) => [{ key: "wall", label: "벽 지우기" }, { key: "op", label: NAME[type] || NAME.door }];

/** 메뉴 왼쪽 위: 누른 자리 오른쪽 아래, 화면 끝에 닿으면 반대쪽으로 */
export function menuSpot(x, y, mw, mh, vw, vh) {
  const left = x + GAP + mw > vw - EDGE ? x - GAP - mw : x + GAP;
  const top = y + GAP + mh > vh - EDGE ? y - GAP - mh : y + GAP;
  return [Math.max(EDGE, left), Math.max(EDGE, top)];
}

/** 3D에서 문·창 상자를 못 맞혔을 때: 벽 위 문·창 면을 화면에 비춰 누른 자리(x, y)가 들어가는 것. toScreen([x, z], y) → [px, py] */
export function opAtScreen(x, y, ops, wall, toScreen) {
  const len = Math.hypot(wall.end[0] - wall.start[0], wall.end[1] - wall.start[1]) || 1;
  const at = (s, h) => toScreen([wall.start[0] + (wall.end[0] - wall.start[0]) * s / len, wall.start[1] + (wall.end[1] - wall.start[1]) * s / len], h);
  const inside = (q) => { // 볼록 사각형: 네 변 모두 같은 쪽
    let sign = 0;
    for (let i = 0; i < 4; i++) {
      const [a, b] = [q[i], q[(i + 1) % 4]], c = (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]);
      if (c && sign && Math.sign(c) !== sign) return false;
      sign ||= Math.sign(c);
    }
    return true;
  };
  return ops.find((o) => o.wall_id === wall.wall_id && inside([at(o.offset_m, o.sill_m), at(o.offset_m + o.width_m, o.sill_m), at(o.offset_m + o.width_m, o.sill_m + o.height_m), at(o.offset_m, o.sill_m + o.height_m)])) || null;
}

/** 누른 화면 자리(x, y)에 메뉴를 띄우고 고른 것("wall" | "op")을, 바깥을 누르거나 Esc면 null을 돌려준다 */
export function askRemove({ x, y, type }) {
  document.querySelector(".rm-choice")?.dispatchEvent(new Event("rm-close"));
  return new Promise((resolve) => {
    const box = document.createElement("div");
    box.className = "rm-choice";
    box.setAttribute("role", "menu");
    box.setAttribute("aria-label", "지울 것 고르기");
    box.innerHTML = removeChoices(type).map((c) => `<button type="button" role="menuitem" data-rm="${c.key}">${c.label}</button>`).join("");
    document.body.append(box);
    const [l, t] = menuSpot(x, y, box.offsetWidth, box.offsetHeight, innerWidth, innerHeight);
    box.style.left = `${l}px`; box.style.top = `${t}px`;
    let open = true;
    const done = (v) => {
      if (!open) return;
      open = false;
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
    box.onclick = (e) => { const k = e.target.closest("[data-rm]")?.dataset.rm; if (k) done(k); };
    // 바로 듣는다: 메뉴를 띄운 누르기는 창(window) 잡기 단계를 이미 지나서 이 메뉴를 닫지 않는다 (3D가 무거워 틀이 늦어도 Esc가 먹게)
    addEventListener("pointerdown", outside, true); addEventListener("keydown", key, true);
    box.querySelector("button").focus({ preventScroll: true });
  });
}
