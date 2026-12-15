// 담은 것: '설계에 담기'로 담은 가전마다 몇 대 담았고 이 집에 몇 대 놓았는지 (담은 차례대로)
export function cartRows(skus = [], placements = []) {
  const want = new Map();
  for (const sku of skus) want.set(sku, (want.get(sku) || 0) + 1);
  return [...want].map(([sku, n]) => ({ sku, want: n, placed: placements.filter((p) => p.sku === sku).length }));
}
