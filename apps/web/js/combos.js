// 조합 카드: 하우니(/assist)가 돌려준 조합 2~3개 → 누르면 3D에 한 번에. (따로 열던 '추천 배치' 창은 하우니로 모았다)
// 제품·자리·가격은 서버 코드가 계산한다. 여기서는 보여 주고 고르게만 한다.
import { esc, post, guard, toast } from "./core.js";
import { josa } from "./josa.js";
import { awayHtml } from "./comboaway.js";

const man = (v) => `${Math.round(v / 1e4).toLocaleString("ko-KR")}만 원`;

const diffText = (cb) => {
  if (cb.budget_diff == null) return "";
  const d = cb.budget_diff;
  if (Math.abs(d) < 50000) return "목표 가격과 거의 같아요";
  return d < 0 ? `목표보다 ${man(-d)} 낮아요` : `목표보다 ${man(d)} 높아요`;
};

export function comboCardsHtml(d) {
  if (!d.combos?.length) return `<p class="hint-sm">이 집 구조로는 조합을 못 만들었어요. 가구를 치우거나 다른 분위기로 해 보세요.</p>`;
  return `<ol class="combo-list">${d.combos.map((cb, n) => {
    const lg = cb.items.filter((i) => i.kind === "lg"), decor = cb.items.filter((i) => i.kind === "decor");
    const names = [...new Set(decor.map((i) => i.name))];
    return `<li class="combo" data-combo="${esc(cb.combo_id)}">
      <figure class="combo-shot" data-shot="${esc(cb.combo_id)}" aria-label="${n + 1}번 배치 미리보기"><span class="combo-no">${n + 1}</span></figure>
      <header><b>${esc(cb.name)}</b><span class="palette">${cb.palette.map((h) => `<i style="background:${esc(h)}"></i>`).join("")}</span>
        <span class="tag">${esc(cb.plan_label)}</span></header>
      <p class="why">${esc(cb.why)}</p>
      ${lg.length ? `<ul class="combo-lg">${lg.map((i) => `<li><b>${esc(i.name)}</b><span class="price">${i.price ? man(i.price) : ""}</span>
        ${i.why?.length ? `<small>${esc(i.why.join(" · "))}</small>` : ""}</li>`).join("")}</ul>` : ""}
      ${cb.missing?.length ? `<p class="hint-sm">${esc(cb.missing.join(", "))}${josa(cb.missing.join(", "), "은")} 이 조합에는 자리가 없어 넣지 못했어요.</p>` : ""}
      ${awayHtml(cb.away)}
      <p class="combo-decor">${esc(names.join(" · "))}${cb.finishes?.wall ? ` · 벽 ${esc(cb.finishes.wall.name)}` : ""}${cb.finishes?.floor ? ` · 바닥 ${esc(cb.finishes.floor.name)}` : ""}</p>
      <details class="combo-tips"><summary>이렇게 살리면 좋아요</summary><ul>${cb.tips.map((t) => `<li>${esc(t)}</li>`).join("")}</ul></details>
      <footer>${lg.length ? `<span class="total">${man(cb.lg_total)}</span><span class="muted">${esc(diffText(cb))}</span>` : ""}
        <button class="primary small" data-apply="${esc(cb.combo_id)}" data-no="${n + 1}">${n + 1}번으로 꾸미기</button></footer>
    </li>`;
  }).join("")}</ol>`;
}

// root 안의 [data-apply] 버튼을 묶는다. 적용하면 onApplied(응답).
// shots = { combos, shoot(cb) → 그림 주소 }: 조합마다 놓았을 때의 모습을 한 장씩 찍어 카드 위에 붙인다
export function bindComboCards(root, pid, onApplied, shots = null) {
  root.querySelectorAll("[data-apply]").forEach((b) => (b.onclick = guard(async () => {
    const label = b.textContent;
    b.disabled = true; b.textContent = "놓는 중…";
    try {
      const r = await post(`/api/projects/${pid}/combos/${b.dataset.apply}/apply`, {});
      root.querySelectorAll(".combo").forEach((li) => li.classList.toggle("on", li.dataset.combo === b.dataset.apply));
      toast(r.combo.skipped?.length ? `‘${r.combo.name}’ 조합을 넣었어요. ${r.combo.skipped.join(", ")}${josa(r.combo.skipped.join(", "), "은")} 지금 자리에 안 들어가 넣지 못했어요` : `‘${r.combo.name}’ 조합을 넣었어요`);
      await onApplied(r);
    } finally { b.disabled = false; b.textContent = label; }
  })));
  if (shots?.shoot) (async () => {
    for (const cb of shots.combos || []) {
      const fig = root.querySelector(`[data-shot="${CSS.escape(cb.combo_id)}"]`);
      if (!fig) continue;
      let url = null;
      try { url = await shots.shoot(cb); } catch { /* 그림 없이도 고를 수 있다 */ }
      if (url) fig.insertAdjacentHTML("afterbegin", `<img src="${url}" alt="${esc(cb.name)} 배치를 놓아 본 모습">`);
      else fig.classList.add("none");
      await new Promise((ok) => requestAnimationFrame(ok)); // 한 장 찍을 때마다 화면이 숨 쉴 틈을 준다
    }
  })();
}
