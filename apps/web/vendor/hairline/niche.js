/**
 * Niche: a built-in cabinet run with three empty bays, a tall one for a fridge,
 * an upper one for an oven and a low one for a dishwasher. The bay under the
 * pointer swings its door open on the lift curve and shows it holds nothing;
 * its neighbours open a little less, staggered outwards. The slider is how far
 * the chosen door opens, in degrees.
 */
const {
  Cam, clamp, facing, fillet, fit, open, poly, proj, rad, rings, prism, seg,
  tdone, tset, tval, tween, disposer, mk, flatDot, place, pointer, register, solid, put,
} = HL;

const D = 40, H = 150, PL = 8, T = 1.6, STEP = 45;
// bays along x: [x0, x1, z0, z1]; the run's front face is the plane y = D
const BAYS = [[3, 63, PL + 2, H - 4], [67, 121, 72, H - 4], [125, 181, PL + 2, 66]];
const W = 184;
const REST = [24, 0, 12]; // doors left ajar at rest, uneven
const NEAR = 0.32;       // a neighbour opens this share of the chosen door's angle

function mount({ stage, svg, read }, value) {
  const bag = disposer();
  let maxA = value;

  const C = Cam(45, 0.5, 1.22);
  fit(C, [[0, 0, 0], [W, D, 0], [0, D, 0], [W, 0, H], [0, 0, H], [BAYS[0][0], D + 60, H - 4], [BAYS[2][0], D + 56, 0]], 200, 160);
  const P = proj(C), front = facing(C);
  const g = mk("g", {}, svg);

  // the carcass: one rounded solid, a toe-kick line and the counter seam
  const [ring, inner] = rings(0, 0, W, D, 3, 1.2);
  put(solid(g), prism(P, front, ring, inner, 0, H));
  mk("path", { d: seg(P(2, D, PL), P(W - 2, D, PL)), class: "nf lo" }, g);
  mk("path", { d: seg(P(123, D, 70), P(W - 2, D, 70)), class: "nf lo" }, g);

  const onFace = (pts) => pts.map(([x, z]) => P(x, D, z));
  /** Where segment a→b leaves the screen-space segment c→d, or b when it does not. */
  function cut(a, b, c, d) {
    const r = [b[0] - a[0], b[1] - a[1]], s = [d[0] - c[0], d[1] - c[1]];
    const den = r[0] * s[1] - r[1] * s[0];
    if (Math.abs(den) < 1e-9) return b;
    const t = ((c[0] - a[0]) * s[1] - (c[1] - a[1]) * s[0]) / den;
    const u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / den;
    return t > 0 && t < 1 && u >= 0 && u <= 1 ? [a[0] + r[0] * t, a[1] + r[1] * t] : b;
  }

  const bays = BAYS.map(([x0, x1, z0, z1], i) => {
    // the opening and what shows inside it: the floor seam and the back corner, cut at the jambs
    const hole = fillet([[x0, z0], [x1, z0], [x1, z1], [x0, z1]], [2, 2, 2, 2]);
    mk("path", { d: poly(onFace(hole)), class: "" }, g);
    const A = P(x0, D, z0), Ab = P(x0, 2, z0), Ub = P(x0, 2, z1), Bb = P(x1, 2, z0);
    const R0 = P(x1, D, z0), R1 = P(x1, D, z1), L1 = P(x0, D, z1);
    mk("path", { d: seg(A, Ab) + seg(Ab, cut(Ab, Ub, L1, R1)) + seg(Ab, cut(Ab, Bb, R0, R1)), class: "nf lo" }, g);
    const dot = flatDot(g, C, 1.6, i === 0 ? "dot" : "dot off");
    place(dot, P((x0 + x1) / 2, D - 14, z0));
    // the door, hinged on the bay's left edge, with its thickness as a second line
    const grp = mk("g", {}, g);
    const back = mk("path", { class: "lo" }, grp), face = mk("path", { class: "sil" }, grp), pull = mk("path", { class: "nf" }, grp);
    const w = x1 - x0, shape = fillet([[0, z0], [w, z0], [w, z1], [0, z1]], [2.4, 2.4, 2.4, 2.4]);
    return { x0, w, z0, z1, shape, back, face, pull, dot, a: tween(REST[i]), cx: P((x0 + x1) / 2, D, (z0 + z1) / 2)[0] };
  });

  let drawn = bays.map(() => NaN);
  function draw(b, i, th) {
    if (th === drawn[i]) return;
    drawn[i] = th;
    const c = Math.cos(rad(th)), s = Math.sin(rad(th));
    const at = (u, v, k) => P(b.x0 + u * c - k * s, D + u * s + k * c, v);
    b.face.setAttribute("d", poly(b.shape.map(([u, v]) => at(u, v, T))));
    b.back.setAttribute("d", poly(b.shape.map(([u, v]) => at(u, v, 0))));
    const pz = b.z0 > PL + 4 ? b.z0 + 10 : b.z1 - 10;
    b.pull.setAttribute("d", open([at(b.w - 7, pz - 8, T + 0.6), at(b.w - 7, pz + 8, T + 0.6)]));
  }

  const B = register(stage, (_dt, now) => {
    let moving = false;
    bays.forEach((b, i) => { draw(b, i, tval(b.a, now)); if (!tdone(b.a, now)) moving = true; });
    return moving;
  });
  bag.add(B.unregister);

  // pick by the bays' resting centres along screen x, inside the run's height band; nothing here moves
  const yTop = P(0, 0, H)[1] - 10, yBot = P(W, D, 0)[1] + 10;
  const hit = ([x, y]) => {
    if (y < yTop || y > yBot) return -1;
    let best = -1, bd = Infinity;
    bays.forEach((b, i) => { const d = Math.abs(x - b.cx); if (d < bd) { bd = d; best = i; } });
    return bd < 70 ? best : -1;
  };

  let act = -1;
  function setActive(a, force) {
    if (a === act && !force) return;
    const now = performance.now(), from = a >= 0 ? a : act;
    act = a;
    bays.forEach((b, i) => {
      const th = a < 0 ? REST[i] : i === a ? maxA : clamp(maxA * NEAR, 0, 40);
      tset(b.a, th, now, Math.abs(i - Math.max(from, 0)) * STEP);
      b.face.classList.toggle("hi", i === a);
      b.dot.setAttribute("class", i === a ? "dot" : a < 0 && i === 0 ? "dot" : "dot off");
    });
    read.textContent = a < 0 ? "rest" : `칸 ${a + 1} · 0`;
    B.wake();
  }

  bag.add(pointer(stage, { move: (p) => setActive(hit(p)), leave: () => setActive(-1) }));
  bag.add(() => svg.replaceChildren());

  return {
    set: (v) => { maxA = v; if (act >= 0) setActive(act, true); },
    destroy: bag.dispose,
  };
}

hairline({
  name: "niche",
  means: "A built-in cabinet with three empty bays: the one under the pointer opens its door and shows it holds nothing yet.",
  rules: [1, 2, 5, 6],
  range: [35, 62, 88],
  tour: [[150, 170], [235, 150], null],
  mount,
});
