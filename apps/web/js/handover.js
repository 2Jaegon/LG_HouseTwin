// 함께 보는 기준본 화면 도우미 (DOM 없음, node 테스트: tests/web/handover.test.mjs)
// 상태 → [색 이름, 글자]. 색만으로 가르지 않고 글자도 늘 같이 쓴다. 다시 확인은 판정 색(현장 점검도 초록)과 섞이지 않게 레드
export const STATE = {
  open: ["unk", "남음"], ok: ["fit", "확인함"], issue: ["nofit", "문제 있어요"], recheck: ["re", "다시 확인"], gone: ["unk", "빠진 항목"],
};

/** 항목을 제품별로 묶는다 (처음 나온 차례). 제품 아닌 집 항목은 맨 뒤 '집' 묶음 */
export function groupItems(items, products = []) {
  const names = Object.fromEntries(products.map((p) => [p.placement_id, p.name]));
  const groups = new Map();
  for (const x of items) {
    const key = x.placement_id || "house";
    if (!groups.has(key)) groups.set(key, { key, title: key === "house" ? "집" : names[key] || "빠진 제품", items: [] });
    groups.get(key).items.push(x);
  }
  const out = [...groups.values()];
  return [...out.filter((g) => g.key !== "house"), ...out.filter((g) => g.key === "house")];
}

/** 아직 안 본 것과 다시 확인할 것 */
export const remaining = (items) => items.filter((x) => x.state === "open" || x.state === "recheck").length;

export function counts(items) {
  const c = { open: 0, ok: 0, issue: 0, recheck: 0 };
  for (const x of items) if (x.state in c) c[x.state] += 1;
  return c;
}

/** 역할 화면 탭: 확인할 것·평면도는 늘, 제품은 제품을 보는 역할만, 집 정보는 보여 줄 칸이 있을 때만 */
export function roleTabs(view) {
  const tabs = [["todo", "확인할 것"], ["plan", "평면도"]];
  if (view.role !== "office" && view.products?.length) tabs.push(["products", "제품"]);
  const keys = Object.entries(view.profile || {}).filter(([k, x]) => k !== "journey" && x != null);
  if (keys.length || view.contact) tabs.push(["home", "집 정보"]);
  return tabs;
}

/** 설치 전 확인 줄 옆에 붙는 글 */
export function confirmLine(h) {
  if (h.state === "recheck") return `${h.role_name} 다시 확인 (v${h.n}에서 확인)`;
  return `${h.role_name} ${STATE[h.state]?.[1] ?? h.state} v${h.n}`;
}

export const verDate = (iso) => { const d = new Date(iso); return `${d.getMonth() + 1}월 ${d.getDate()}일`; };

export const JOURNEY = { remodel: "리모델링", move_new: "신축 입주", move_existing: "기존 집 이사" };
export const ELEVATOR = { passenger: "승객용 승강기", freight: "화물용 승강기", ladder: "사다리차", stairs: "계단" };
