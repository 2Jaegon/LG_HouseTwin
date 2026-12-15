// '3D로 만들기'를 누르면 홈 화면이 편지처럼 접혀 만드는 중 화면의 작업대 위 도면 종이로 내려앉는다.
// (apps/web/js/letterfold.js, apps/web/js/makescene.js) 실행: node --test tests/web/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { planeMatrix, landingMatrix, apply, stopAnimations } from "../../apps/web/js/letterfold.js";
import { UNFOLD_SEC, unfoldAt, letterCorners, sceneProgress } from "../../apps/web/js/makescene.js";

const near = (a, b, msg) => assert.ok(Math.abs(a - b) < 1e-6, `${msg}: ${a} != ${b}`);
const nearPt = (p, q, msg) => { near(p[0], q[0], `${msg} x`); near(p[1], q[1], `${msg} y`); };

test("planeMatrix는 (0,0)·(1,0)·(0,1)을 주어진 세 점으로 보낸다", () => {
  const o = [10, 20], u = [13, 21], v = [9, 26];
  const m = planeMatrix(o, u, v);
  nearPt(apply(m, [0, 0]), o, "원점");
  nearPt(apply(m, [1, 0]), u, "u");
  nearPt(apply(m, [0, 1]), v, "v");
});

test("접힌 편지(화면 가운데 1/3 띠)는 작업대 위 접힌 편지 자리로 정확히 간다", () => {
  const W = 1280, H = 720;
  const stage = { left: 300, top: 120, width: 640 * 1.1 }; // 그림 viewBox 640×420을 1.1배로 그린 자리
  const { tl, tr, bl } = letterCorners();
  const m = landingMatrix({ W, H, stage, corners: { tl, tr, bl } });
  const toScreen = ([x, y]) => [stage.left + x * 1.1, stage.top + y * 1.1];
  nearPt(apply(m, [0, H / 3]), toScreen(tl), "왼쪽 위");
  nearPt(apply(m, [W, H / 3]), toScreen(tr), "오른쪽 위");
  nearPt(apply(m, [0, (2 * H) / 3]), toScreen(bl), "왼쪽 아래");
});

test("접힌 편지 자리는 그림 안에 있다", () => {
  for (const [x, y] of Object.values(letterCorners())) {
    assert.ok(x > 0 && x < 640 && y > 0 && y < 420, `${x},${y}`);
  }
});

test("작업대에서 편지는 위 날개부터 펼쳐지고, 끝나면 둘 다 평평하고 도면이 보인다", () => {
  const s = unfoldAt(0);
  near(s.top, Math.PI, "처음 위 날개는 접혀 있다");
  near(s.bottom, Math.PI, "처음 아래 날개도 접혀 있다");
  near(s.plan, 0, "처음엔 도면 선이 안 보인다");
  const mid = unfoldAt(UNFOLD_SEC * 0.35);
  assert.ok(mid.top < Math.PI && mid.bottom === Math.PI, "위 날개가 먼저 움직인다");
  const end = unfoldAt(UNFOLD_SEC);
  near(end.top, 0, "위 날개 평평"); near(end.bottom, 0, "아래 날개 평평"); near(end.plan, 1, "도면 보임");
  let prev = unfoldAt(0);
  for (let t = 0; t <= UNFOLD_SEC; t += UNFOLD_SEC / 40) {
    const cur = unfoldAt(t);
    assert.ok(cur.top <= prev.top + 1e-9 && cur.bottom <= prev.bottom + 1e-9, "되접히지 않는다");
    prev = cur;
  }
});

test("편지가 다 펼쳐지기 전에는 스캐너가 출발하지 않는다 (작은 도면은 올리기가 순식간에 끝난다)", () => {
  assert.ok(sceneProgress(0.5, false) <= 0.1, "펼치기 전에는 도면이 들어오는 구간에 머문다");
  assert.equal(sceneProgress(0.5, true), 0.5, "펼친 뒤에는 실제 진행값 그대로");
  assert.equal(sceneProgress(0.05, false), 0.05);
});

test("LG 공식 로고 파일이 있고 출처가 적혀 있으며, 오프라인 시연을 위해 서비스 워커가 미리 받아 둔다", async () => {
  const { readFile } = await import("node:fs/promises");
  const web = new URL("../../apps/web/", import.meta.url);
  const logo = await readFile(new URL("img/lg-logo.svg", web), "utf8");
  assert.match(logo, /#A50034/);
  assert.match(logo, /lg\.com\/content\/dam\/lge\/global\/our-brand/);
  assert.match(await readFile(new URL("img/lg-mark.svg", web), "utf8"), /#A50034/);
  const sw = await readFile(new URL("sw.js", web), "utf8");
  for (const f of ["./js/letterfold.js", "./img/lg-logo.svg", "./img/lg-mark.svg"]) assert.ok(sw.includes(`"${f}"`), f);
});

test("편지 겉면 로고는 내려앉는 순간 작업대 그림 속 로고와 같은 자리·크기가 된다 (폰처럼 세로로 긴 화면도)", async () => {
  const { COVER, letterLogo } = await import("../../apps/web/js/makescene.js");
  for (const [W, H] of [[1280, 760], [390, 844]]) {
    const stage = { left: 20, top: 90, width: 350 };
    const s = 350 / 640, toScreen = ([x, y]) => [20 + x * s, 90 + y * s];
    const m = landingMatrix({ W, H, stage, corners: letterCorners() });
    const third = H / 3, x0 = ((1 - COVER.w) / 2) * W, y0 = third + ((1 - COVER.h) / 2) * third;
    const iso = letterLogo();
    nearPt(apply(m, [x0, y0]), toScreen(iso.tl), `${W} 왼쪽 위`);
    nearPt(apply(m, [x0 + COVER.w * W, y0]), toScreen(iso.tr), `${W} 오른쪽 위`);
    nearPt(apply(m, [x0, y0 + COVER.h * third]), toScreen(iso.bl), `${W} 왼쪽 아래`);
  }
});

test("접는 화면을 치울 때 끝없이 도는 CSS 애니메이션이 있어도 멈추지 않는다", () => {
  // 탭이 뒤에 있으면 접기가 안 끝난 채로 치우게 된다. 그때 복사해 둔 화면의 하우니 얼굴(끝없는 애니메이션)에
  // finish()를 부르면 오류가 나서 만드는 중 화면이 영영 안 닫혔다
  const done = [];
  const endless = { finish() { throw new Error("Cannot finish Animation with an infinite target effect end."); }, cancel() { done.push("endless"); } };
  const fold = { finish() { done.push("fold"); }, cancel() { done.push("fold"); } };
  assert.doesNotThrow(() => stopAnimations([fold, endless]));
  assert.deepEqual(done.sort(), ["endless", "fold"]);
});
