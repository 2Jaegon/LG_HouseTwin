// 하우니 배치 추천 카드의 영역 안내. 브라우저 없이 시험하려고 combos.js(core.js를 부름)에서 뗐다.
import { josa } from "./josa.js";

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

// 맞는 영역(주방 등)에 자리가 없어 다른 곳에 놓은 가전: "주방 영역에 자리가 없어 식기세척기는 다른 곳에 놓았어요."
export function awayHtml(away) {
  if (!away?.length) return "";
  const by = new Map();
  for (const a of away) by.set(a.area, [...(by.get(a.area) || []), a.name]);
  return [...by].map(([area, names]) => {
    const list = [...new Set(names)].join(", ");
    return `<p class="hint-sm">${esc(area)} 영역에 자리가 없어 ${esc(list)}${josa(list, "은")} 다른 곳에 놓았어요.</p>`;
  }).join("");
}
