// '3D로 만들기'를 누르면 지금 화면이 편지처럼 세 번 접혀(아래 → 위) 만드는 중 화면의 작업대로 날아간다.
// 화면을 세 띠로 복제해 접고, 접힌 편지를 작업대 위 접힌 편지 자리(makescene.js letterCorners)에 정확히 겹친 뒤 넘긴다.
// 보여 주기만 하는 그림이라 올리기·진행과는 상관없다. 동작 줄이기를 켠 사람에게는 부르지 않는다(makeflow.js).

/** 2D 아핀 행렬 [a, b, c, d, e, f] (CSS matrix()와 같은 순서)로 점을 옮긴다 */
export const apply = (m, [x, y]) => [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]];
const mul = (A, B) => [
  A[0] * B[0] + A[2] * B[1], A[1] * B[0] + A[3] * B[1],
  A[0] * B[2] + A[2] * B[3], A[1] * B[2] + A[3] * B[3],
  A[0] * B[4] + A[2] * B[5] + A[4], A[1] * B[4] + A[3] * B[5] + A[5],
];
/** (0,0)·(1,0)·(0,1)을 o·u·v로 보내는 행렬 */
export const planeMatrix = (o, u, v) => [u[0] - o[0], u[1] - o[1], v[0] - o[0], v[1] - o[1], o[0], o[1]];
export const css = (m) => `matrix(${m.map((v) => +v.toFixed(5)).join(",")})`;

/** 화면(W×H) 가운데 1/3 띠(접힌 편지)를 작업대 그림(viewBox 640×420, stage는 그 svg의 화면 자리) 위 접힌 편지 자리로 보내는 행렬 */
export function landingMatrix({ W, H, stage, corners: { tl, tr, bl } }) {
  const s = Math.min(stage.width / 640, (stage.height ?? Infinity) / 420); // svg 기본 맞춤(xMidYMid meet)
  const ox = stage.left + (stage.width - 640 * s) / 2, oy = stage.top + (stage.height == null ? 0 : (stage.height - 420 * s) / 2);
  const to = ([x, y]) => [ox + x * s, oy + y * s];
  return mul(planeMatrix(to(tl), to(tr), to(bl)), [1 / W, 0, 0, 3 / H, 0, -1]);
}

// 화면을 그대로 옮긴 복제본. 원래 자리(문서 좌표)에 절대 위치로 둔다
function snapshot(sources) {
  const wrap = document.createElement("div");
  wrap.className = "lf-snap";
  for (const src of sources) {
    const r = src.getBoundingClientRect(), c = src.cloneNode(true);
    Object.assign(c.style, { position: "absolute", left: `${r.left}px`, top: `${r.top + scrollY}px`, width: `${r.width}px`, margin: "0" });
    wrap.append(c);
  }
  return wrap;
}

const play = (el, frames, ms, easing = "cubic-bezier(.45,0,.2,1)") => el.animate(frames, { duration: ms, easing, fill: "forwards" }).finished;

/** sources를 편지로 접어 target(W, H)이 돌려준 행렬 자리로 날린다. reveal()은 날아가기 직전에 부른다.
 *  cover {w, h, ratio}: 편지 겉면 로고가 접힌 편지에서 차지하는 너비·높이 비율 (makescene.js COVER).
 *  날아가는 동안 로고 세로를 같이 늘여 내려앉는 순간 작업대 그림 속 로고와 똑같이 겹친다 (폰처럼 세로로 긴 화면에서 납작해지지 않게).
 *  {done, cancel}: done은 편지가 내려앉으면 풀린다. cancel은 언제든 접는 화면을 치운다. */
export function foldPage({ sources, target, cover, reveal = () => {} }) {
  const W = innerWidth, H = innerHeight, bg = getComputedStyle(document.body).backgroundColor;
  const layer = document.createElement("div");
  layer.className = "lf";
  layer.setAttribute("aria-hidden", "true");
  layer.inert = true;
  const paper = document.createElement("div");
  paper.className = "lf-paper";
  Object.assign(paper.style, { width: `${W}px`, height: `${H}px` });
  const strips = [0, 1, 2].map((i) => {
    const strip = document.createElement("div");
    strip.className = "lf-strip";
    Object.assign(strip.style, { top: `${(i * H) / 3}px`, height: `${H / 3}px`, transformOrigin: i === 0 ? "50% 100%" : "50% 0" });
    const front = document.createElement("div");
    front.className = "lf-face";
    front.style.background = bg;
    const snap = snapshot(sources);
    snap.style.top = `${-scrollY - (i * H) / 3}px`;
    front.append(snap);
    strip.append(front);
    if (i !== 1) { // 접히면 보이는 뒷면. 위 띠 뒷면이 편지 겉면이 되고 LG 로고가 찍혀 있다
      const back = document.createElement("div");
      back.className = `lf-face lf-back${i === 0 ? " lf-cover" : ""}`;
      if (i === 0) {
        const img = document.createElement("img");
        img.src = "img/lg-logo.svg";
        img.alt = "";
        Object.assign(img.style, { width: `${cover.w * W}px`, height: `${cover.w * W * cover.ratio}px` });
        back.append(img);
      }
      strip.append(back);
    }
    paper.append(strip);
    return strip;
  });
  layer.append(paper);
  document.body.append(layer);

  let stop = false;
  const done = (async () => {
    const small = [0.9, 0, 0, 0.9, W * 0.05, H * 0.05];
    paper.classList.add("lf-lift");
    await play(paper, [{ transform: "matrix(1,0,0,1,0,0)" }, { transform: css(small) }], 260);
    if (stop) return;
    // 경첩을 조금씩 띄워 접히는 띠가 밑의 띠를 뚫고 지나가지 않게 한다 (아래 띠 위에 위 띠)
    await play(strips[2], [{ transform: "translateZ(2px) rotateX(0deg)" }, { transform: "translateZ(2px) rotateX(180deg)" }], 440);
    if (stop) return;
    await play(strips[0], [{ transform: "translateZ(5px) rotateX(0deg)" }, { transform: "translateZ(5px) rotateX(-180deg)" }], 440);
    if (stop) return;
    reveal();
    const logo = layer.querySelector(".lf-cover img"), k = (cover.h * (H / 3)) / (cover.w * W * cover.ratio);
    play(logo, [{ transform: "scaleY(1)" }, { transform: `scaleY(${k.toFixed(4)})` }], 620, "cubic-bezier(.3,.6,.15,1)");
    await play(paper, [{ transform: css(small) }, { transform: css(target(W, H)) }], 620, "cubic-bezier(.3,.6,.15,1)");
    if (stop) return;
    await play(layer, [{ opacity: 1 }, { opacity: 0 }], 160, "linear");
  })().finally(() => layer.remove());
  return { done, cancel: () => { stop = true; stopAnimations(layer.getAnimations({ subtree: true })); layer.remove(); } };
}

/** 접는 화면을 치울 때 돌던 애니메이션을 멈춘다. finish()는 복사한 화면의 끝없는 CSS 애니메이션(하우니 얼굴)에서 오류가 나 cancel()을 쓴다 */
export const stopAnimations = (list) => list.forEach((a) => a.cancel());
