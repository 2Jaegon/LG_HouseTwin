// 속성 패널의 '문 열어 보기' 칸: 선택한 가전의 모든 문·서랍을 함께 열고 닫는다.
// 고른 배치(placement) 하나만 움직인다. 문을 열고 닫아도 위치·색·가격·설치 판정은 그대로다.
// 문 간섭은 기존 판정 코드(kitchen.js doorReport, 맞춤장 3D 근사)의 결과만 옮겨 보여 준다. 전달 모델의 경첩은 판정에 쓰지 않는다
import { doorSupport, partLabel } from "./rigs/parts.js";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

/** 실물 경첩과 구분한 실제 GLB 경로의 메시 외피 검사 결과. */
export function rigSweepHtml(report) {
  if (!report) return "";
  const fmt = value => Number.isFinite(value) ? `${Math.round(value*10)/10}` : "확인 필요";
  const unit = (part,value) => part.kind === "door" ? `${fmt(value)}°` : `${fmt(value*100)}%`;
  const parts=report.parts||[], complete=parts.length>0&&parts.every(p=>p.complete);
  const state=!complete ? "검사 미완료" : report.candidate_count ? "간섭 후보 있음" : "검사 범위 내 간섭 후보 없음";
  const rows=parts.map(part=>{
    if(!part.complete)return `<li><b>${esc(partLabel(part.id))}</b> · 검사 미완료</li>`;
    const hit=part.first_collision;
    const limit=Number.isFinite(part.preview_limit_mm) ? `${fmt(part.preview_limit_mm)} mm (모델 재현 인출)` : unit(part,part.preview_limit?.value);
    const at=hit ? `${unit(part,hit.interval[0])}~${unit(part,hit.interval[1])}` : "";
    return `<li><b>${esc(partLabel(part.id))}</b> · ${hit ? `${esc(hit.obstacle_label||hit.obstacle)} · ${esc(hit.mesh)} · ${at} 간섭 후보` : "간섭 후보 없음"}<br>근사 개폐 범위 ${limit}</li>`;
  }).join("");
  return `<details class="dp-sweep"><summary>실제 모델 개폐 확인 · ${state}</summary><ul>${rows}</ul><p class="dp-note">메시 상자 근사 · 설치 확인 필요. 실물 힌지·동시 개폐·서랍 인출은 별도로 확인해 주세요.</p></details>`;
}

/** 문 간섭 한 줄 (짧게). report = doorReport 결과(맞춤장 안 가전만), 없으면 null */
export function interferenceText(report) {
  if (!report) return "확인 필요";
  if (report.clear) return "걸리는 곳 없음";
  const h = report.hits[0];
  return `${h.label}에 ${h.fromDeg}°부터 걸려요`;
}

/** 문 간섭 풀이 (마우스를 올리면 보이는 title) */
export function interferenceWhy(report) {
  if (!report) return "이 자리에서 문이 지나는 길을 검사할 공식 개방 치수가 없어요. 맞춤장에 넣으면 장 기준으로 검사해요";
  return `맞춤장 3D 근사 · ${report.stepDeg}° 간격으로 ${report.openDeg}°까지`;
}

/** category = 카탈로그 제품군, doors = viewer.doorsOf(id) (없으면 null), report = 맞춤장 문 간섭 결과,
 *  generic = v2 가구(사진 참고 일반 가구, furniture2.js): 가전 공식 각도·맞춤장 간섭 대신 가구 안내를 단다 */
export function doorPanelHtml({ category, doors, report = null, rigReport = null, generic = false }) {
  const support = doorSupport(category, !!doors);
  if (support === "none") return "";
  if (support === "pending") {
    return `<section class="door-panel pending" id="doorPanel" aria-label="문 열어 보기"><h3>문 열어 보기</h3>
      <p title="받은 3D 모델에 문 경첩 위치와 여는 각도 자료가 없어요">문 열림 미리보기 준비 중</p></section>`;
  }
  const official = doors.parts.filter(p=>p.kind==="door"&&p.official&&Number.isFinite(p.officialDeg))
    .map(p=>`${p.label} ${Math.round(p.officialDeg)}°`).join(" · ");
  const reference = doors.parts.filter(p=>p.kind==="door"&&Number.isFinite(p.referenceDeg))
    .map(p=>`${p.label} ${p.referenceDeg}°`).join(" · ");
  return `<section class="door-panel" id="doorPanel" aria-label="문 열어 보기">
    <header><h3>문 열어 보기</h3><span class="dp-tag" title="전달받은 모델의 화면 재현 동작이에요. 문을 열고 닫아도 설치 판정은 바뀌지 않아요">미리보기</span>
      <span class="dp-sp"></span><button type="button" class="ghost small" id="doorToggle" aria-pressed="${doors.open ? "true" : "false"}">${doors.open ? "모두 닫기" : "모두 열기"}</button></header>
    ${generic ? `<p class="dp-note">사진 참고 가구의 문 동작 미리보기예요. 문을 열고 닫아도 배치 판정은 바뀌지 않고, 문 앞 공간은 따로 검사하지 않아요.</p>`
    : `${official ? `<p class="dp-note">공식 최대 ${esc(official)}</p>` : ""}
    ${reference ? `<p class="dp-note">설치 도면 기준 ${esc(reference)} · 하드웨어 최대각·힌지 경로는 확인 필요</p>` : ""}
    ${rigReport ? rigSweepHtml(rigReport) : `<p class="dp-check ${report ? (report.clear ? "ok" : "bad") : "unk"}" title="${esc(interferenceWhy(report))}"><b>문 간섭</b> ${esc(interferenceText(report))}<span class="sr"> · ${esc(interferenceWhy(report))}</span></p>`}`}
  </section>`;
}

/** 버튼 연결. viewer = makeViewer 결과, after() = 다 바꾼 뒤 부를 것 (메뉴 갱신 등) */
export function wireDoorPanel(box, id, viewer, { category, report = null, rigReport = null, generic = false, after } = {}) {
  const sec = box.querySelector("#doorPanel");
  if (!sec || sec.classList.contains("pending")) return;
  const redraw = () => {
    sec.outerHTML = doorPanelHtml({ category, doors: viewer.doorsOf(id), report, rigReport, generic });
    wireDoorPanel(box, id, viewer, { category, report, rigReport, generic, after });
    after?.();
  };
  // 버튼 하나: 하나라도 열려 있으면 모두 닫고, 다 닫혀 있으면 모두 연다
  sec.querySelector("#doorToggle")?.addEventListener("click", () => { viewer.setDoorsOpen(id, !viewer.doorsOf(id)?.open); redraw(); });
}

/** 3D 위 메뉴의 '문 열기'·'문 닫기': 따로 창을 띄우지 않고 누르자마자 모든 문·서랍을 한 번에 여닫는다 (지예 12-16).
 *  문 자료가 없는 모델은 움직이지 않고 알려 줄 문구를, 문 없는 제품은 빈 글을 돌려준다 */
export function toggleDoorsNow(viewer, id, category) {
  const doors = viewer.doorsOf(id);
  if (!doors) return doorSupport(category, false) === "pending" ? "이 모델은 문 열림 미리보기 준비 중이에요" : "";
  viewer.setDoorsOpen(id, !doors.open);
  return "";
}

/** 걸어 보기에서 가전을 눌렀을 때 (지예 12-19): 누른 문·서랍(part) 하나만 여닫고, 몸통을 눌렀으면 모두 함께.
 *  used = 누르기를 썼는지 (문 없는 제품이면 false: 화면을 누른 것으로 친다), message = 알려 줄 문구 */
export function tapDoors(viewer, id, part, category) {
  const doors = viewer.doorsOf(id), p = doors?.parts.find((x) => x.id === part);
  if (p) { viewer.setDoorPart(id, part, doors.state[part] > 0 ? 0 : p.max); return { used: true, message: "" }; }
  return { used: doorSupport(category, !!doors) !== "none", message: toggleDoorsNow(viewer, id, category) };
}
