// 속성 패널의 '문 열어 보기' 칸: 문·서랍마다 닫힘 · 중간 · 완전 열림 (식기세척기는 자동문열림도).
// 고른 배치(placement) 하나만 움직인다. 문을 열고 닫아도 위치·색·가격·설치 판정은 그대로다.
// 문 간섭은 기존 판정 코드(kitchen.js doorReport, 맞춤장 3D 근사)의 결과만 옮겨 보여 준다. 전달 모델의 경첩은 판정에 쓰지 않는다
import { doorSupport, stopName, stopText } from "./rigs/parts.js";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const near = (a, b) => Math.abs(a - b) < 1e-6;

/** 문 간섭 한 줄. report = doorReport 결과(맞춤장 안 가전만), 없으면 null */
export function interferenceText(report) {
  if (!report) return "확인 필요 · 이 자리에서 문이 지나는 길을 검사할 공식 개방 치수가 없어요. 맞춤장에 넣으면 장 기준으로 검사해요";
  const how = `맞춤장 3D 근사 · ${report.stepDeg}° 간격으로 ${report.openDeg}°까지`;
  if (report.clear) return `걸리는 곳 없음 (${how})`;
  const h = report.hits[0];
  return `${h.label}에 ${h.fromDeg}°부터 걸려요 (${how})`;
}

const row = (p, value) => {
  const cur = p.stops.find((s) => near(s.value, value));
  const btns = p.stops.map((s) => `<button type="button" class="dp-stop" data-part="${esc(p.id)}" data-v="${+s.value.toFixed(3)}" aria-pressed="${!!cur && cur.key === s.key}">${stopName(s.key)}</button>`).join("");
  const note = cur ? stopText(p, cur.key) : p.kind === "door" && p.official ? `${Math.round(value)}°` : "미리보기";
  return `<div class="dp-row"><span class="dp-name">${esc(p.label)}</span><span class="dp-val">${esc(note)}</span>
    <div class="dp-seg" role="group" aria-label="${esc(p.label)}">${btns}</div></div>`;
};

/** category = 카탈로그 제품군, doors = viewer.doorsOf(id) (없으면 null), report = 맞춤장 문 간섭 결과,
 *  generic = v2 가구(사진 참고 일반 가구, furniture2.js): 가전 맞춤장 간섭 대신 가구 안내를 단다 */
export function doorPanelHtml({ category, doors, report = null, generic = false }) {
  const support = doorSupport(category, !!doors);
  if (support === "none") return "";
  if (support === "pending") {
    return `<section class="door-panel pending" id="doorPanel" aria-label="문 열어 보기"><h3>문 열어 보기</h3>
      <p>이 모델은 문 열림 미리보기 준비 중이에요. 받은 3D 모델에 문 경첩 위치와 여는 각도 자료가 없어요.</p></section>`;
  }
  const ds = doors.parts.filter((p) => p.kind === "door"), dr = doors.parts.filter((p) => p.kind === "drawer");
  const rack = dr.some((p) => /^Rack_/.test(p.id));
  const official = ds.some((p) => p.official);
  return `<section class="door-panel" id="doorPanel" aria-label="문 열어 보기">
    <header><h3>문 열어 보기</h3><span class="dp-tag" title="전달받은 모델의 화면 재현 동작이에요">미리보기</span>
      <span class="dp-sp"></span><button type="button" class="ghost small" id="doorOpen" aria-pressed="${doors.open}">${doors.open ? "모두 닫기" : "모두 열기"}</button>${doors.knock ? `
      <button type="button" class="ghost small" id="doorKnock" title="안쪽 불이 켜지고 10초 뒤 꺼져요">노크온</button>` : ""}</header>
    ${ds.map((p) => row(p, doors.state[p.id] || 0)).join("")}
    ${dr.length ? `<details class="dp-more"${dr.some((p) => doors.state[p.id] > 0) ? " open" : ""}><summary>${rack ? "래크" : "서랍"} ${dr.length}개</summary>${dr.map((p) => row(p, doors.state[p.id] || 0)).join("")}</details>` : ""}
    ${generic ? `<p class="dp-note">사진 참고 가구의 문 동작 미리보기예요. 문을 열고 닫아도 배치 판정은 바뀌지 않고, 문 앞 공간은 따로 검사하지 않아요.</p>`
    : `<p class="dp-note">${official ? "°는 LGE.COM 공식 최대 각도가 있는 문만 적었어요. " : ""}'미리보기'는 전달받은 모델의 화면 재현 동작이에요. 문을 열고 닫아도 설치 판정은 바뀌지 않아요.</p>
    <p class="dp-check ${report ? (report.clear ? "ok" : "bad") : "unk"}"><b>문 간섭</b> ${esc(interferenceText(report))}</p>`}
  </section>`;
}

/** 버튼 연결. viewer = makeViewer 결과, after() = 다 바꾼 뒤 부를 것 (메뉴 갱신 등) */
export function wireDoorPanel(box, id, viewer, { category, report = null, generic = false, after } = {}) {
  const sec = box.querySelector("#doorPanel");
  if (!sec || sec.classList.contains("pending")) return;
  const redraw = () => {
    const keep = sec.querySelector(".dp-more")?.open;
    sec.outerHTML = doorPanelHtml({ category, doors: viewer.doorsOf(id), report, generic });
    const more = box.querySelector("#doorPanel .dp-more");
    if (more && keep) more.open = true;
    wireDoorPanel(box, id, viewer, { category, report, generic, after });
    after?.();
  };
  sec.querySelector("#doorOpen")?.addEventListener("click", () => { viewer.setDoorsOpen(id, !viewer.doorsOf(id)?.open); redraw(); });
  sec.querySelector("#doorKnock")?.addEventListener("click", () => viewer.knockOn(id));
  for (const b of sec.querySelectorAll(".dp-stop")) b.addEventListener("click", () => { viewer.setDoorPart(id, b.dataset.part, +b.dataset.v); redraw(); });
}
