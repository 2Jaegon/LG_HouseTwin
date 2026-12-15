// 본 화면 평면도를 크게·작게, 옮겨 보기: 휠·두 손가락·버튼으로 키우고, 오른쪽 단추(휠 단추)나 두 손가락으로 끌어 옮긴다.
// 왼쪽 단추는 고르기·끌기에 쓰므로 건드리지 않는다. planView가 다시 그릴 때마다 viewBox를 새로 쓰므로 drawn()으로 보던 자리를 되돌린다.
import { zoomBox } from "./walledit.js";

/** 보는 칸의 한가운데가 집 밖으로 나가지 않게 (집을 잃어버리지 않게) */
export function keepInside([x, y, w, h], home) {
  const mid = (a, len, from, size) => Math.min(Math.max(a + len / 2, from), from + size) - len / 2;
  return [mid(x, w, home[0], home[2]), mid(y, h, home[1], home[3]), w, h];
}

/** on(): 평면도가 크게 보일 때만 true (작은 창에서는 늘 집 전체). cancel(): 두 손가락이 닿으면 첫 손가락이 시작한 끌기를 그만둔다 */
export function planZoom(svg, { on, cancel = () => {} }) {
  let home = null, view = null, pan = null, pinch = null;
  const touches = new Map();
  const show = () => { if (home) svg.setAttribute("viewBox", (on() && view ? view : home).map((n) => +n.toFixed(4)).join(" ")); };
  const set = (v) => { view = v && keepInside(v, home); show(); };
  const scale = () => svg.getScreenCTM().a; // 화면 px / m
  const toBox = (x, y) => { const p = new DOMPoint(x, y).matrixTransform(svg.getScreenCTM().inverse()); return { x: p.x, y: p.y }; };
  const zoom = (k, at = null) => { if (home && on()) set(zoomBox(view || home, home, k, at)); };
  const move = (dx, dy) => { const s = scale(), [x, y, w, h] = view || home; set([x - dx / s, y - dy / s, w, h]); };
  const eat = (e) => { e.stopImmediatePropagation(); e.preventDefault(); };
  const fingers = () => { const [a, b] = [...touches.values()]; return { x: (a[0] + b[0]) / 2, y: (a[1] + b[1]) / 2, d: Math.hypot(a[0] - b[0], a[1] - b[1]) || 1 }; };

  svg.addEventListener("wheel", (e) => { if (!on()) return; e.preventDefault(); zoom(e.deltaY > 0 ? 1.15 : 1 / 1.15, toBox(e.clientX, e.clientY)); }, { passive: false });
  svg.addEventListener("contextmenu", (e) => { if (on()) e.preventDefault(); });
  svg.addEventListener("pointerdown", (e) => {
    if (!on()) return;
    if (e.pointerType === "touch") {
      touches.set(e.pointerId, [e.clientX, e.clientY]);
      if (touches.size === 2) { cancel(); pinch = fingers(); }
      if (touches.size >= 2) eat(e);
    } else if (e.button === 1 || e.button === 2) {
      pan = { id: e.pointerId, x: e.clientX, y: e.clientY };
      svg.setPointerCapture(e.pointerId);
      eat(e);
    }
  }, true);
  svg.addEventListener("pointermove", (e) => {
    if (touches.has(e.pointerId)) touches.set(e.pointerId, [e.clientX, e.clientY]);
    if (pinch) {
      if (touches.size === 2) {
        const now = fingers();
        move(now.x - pinch.x, now.y - pinch.y);
        zoom(pinch.d / now.d, toBox(now.x, now.y));
        pinch = now;
      }
      eat(e);
    } else if (pan?.id === e.pointerId) {
      move(e.clientX - pan.x, e.clientY - pan.y);
      pan.x = e.clientX; pan.y = e.clientY;
      eat(e);
    }
  }, true);
  const lift = (e) => {
    touches.delete(e.pointerId);
    if (pinch) { if (!touches.size) pinch = null; eat(e); } // 두 손가락을 다 뗄 때까지는 누른 것으로 치지 않는다
    else if (pan?.id === e.pointerId) { pan = null; eat(e); }
  };
  svg.addEventListener("pointerup", lift, true);
  svg.addEventListener("pointercancel", lift, true);

  return {
    /** 평면도를 새로 그린 뒤: 방금 쓴 viewBox가 집 전체, 보던 자리가 있으면 그리로 */
    drawn() { home = svg.getAttribute("viewBox").split(/\s+/).map(Number); if (view) set(view); },
    show, zoom, fit: () => set(null), moved: () => !!view,
  };
}
