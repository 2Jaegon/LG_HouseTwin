import {esc} from './core.js';
const money=n=>Number.isInteger(n)?n.toLocaleString('ko-KR')+'원':'가격 확인 필요';
const source=r=>r?`${esc(r.full_sales_code||r.sku)} · ${esc(r.label)} <small>(${esc(r.checked_at||'확인 일자 없음')})</small>`:'확인 필요';
export function commerceHtml(c){
 if(!c)return '';
 const summary=c.purchase_summary,k=c.kit_procurement,schedule=c.delivery_snapshot?.schedule;
 return `<section class="laundry-commerce" data-commerce data-offer-sku="${esc(c.offer_sku||'')}"><h4>공식몰 구매</h4><p data-purchase-guidance><b>${esc(c.guidance)}</b></p>
 ${c.set_sale?`<p data-set-sale>세트 판매: ${source(c.set_sale)}</p>`:''}
 <div data-unit-sales>${c.unit_sales.map(r=>`<p data-unit-sale="${esc(r.sku)}">단품 판매: ${source(r)}${r.effective_state==='information_only'?`<br><span data-component-only>세트 구성품 시각화 · 단품 신규 구매 제외</span>`:''}</p>`).join('')}</div>
 ${k.sku?`<p data-kit-procurement>키트 단품 조달: ${source(k.standalone_sale)}${k.supply_context==='included_in_set'?'<br>선택한 공식 세트 구성에 포함 · 키트 단품 재고를 가정하지 않음':'<br>키트 확보·전문 설치 조건을 별도로 확인하세요.'}</p>`:''}
 <p data-installation-status>${esc(c.installation_label)}</p>
 ${c.set_purchase_link?`<a class="small" data-set-buy href="${esc(c.set_purchase_link)}" target="_blank" rel="noopener noreferrer">LG 공식몰에서 세트 구매</a>`:''}
 ${c.set_purchase_link&&schedule?`<p data-delivery-snapshot>공식몰 표시 배송: ${esc(schedule.date||'확인 필요')}${schedule.endDate?' ~ '+esc(schedule.endDate):''}<br><small>배송지·주문 시점에 따라 달라지며 실제 배송일을 보장하지 않습니다.</small></p>`:''}
 ${c.unit_purchase_links.map(r=>`<p><a data-unit-buy="${esc(r.sku)}" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(r.sku)} 단품 구매</a></p>`).join('')}
 <div data-purchase-summary>${summary.items.length?`<p>구매 상품 ${summary.purchase_item_count}건 · 표시 판매가 ${money(summary.total_krw)}</p>${summary.items.map(i=>`<p data-purchase-item="${esc(i.sku)}">${esc(i.full_sales_code)} × ${i.quantity}${i.kind==='set'?'<br>세탁기·건조기·키트 포함 · 구성품 가격 별도 합산 없음':''}</p>`).join('')}<p>카드·쿠폰 조건에 따른 최종 결제 금액은 공식몰에서 확인하세요.</p>`:'<p>선택된 구매 상품 없음</p>'}</div>
 <p><small>판매 확인 기준일 ${esc(c.as_of_korea_date)} · 설치 판정과 별도입니다. 이후 시연 전 공식 페이지를 다시 확인하세요.</small></p></section>`;
}
