const standalone = new Set([
  'dp_white_walnut', 'dp_white_lightoak', 'dp_sage_oak', 'dp_beige_oak',
  'ref_1', 'ref_2', 'ref_3', 'ref_4', 'ref_5', 'ref_softwhite_display',
  'ref_warmivory_u', 'ref_white_integrated', 'ref_white_vertical',
]);

export function styleThumbnail(id) {
  if (typeof id !== 'string') return null;
  if (/^dp_apt_[a-z0-9_]+$/.test(id)) return `/img/hauni-styles/${id}.webp`;
  const palette = id.match(/^(?:dp_k(0[1-9]|10)$|(?:pal|ref)_k(0[1-9]|10)_)/);
  const key = palette ? 'dp_k' + (palette[1] || palette[2]) : standalone.has(id) ? id : null;
  return key ? `/img/hauni-styles/${key}.webp` : null;
}

export function styleThumbnailHtml(url, attrs = '', badge = 'AI 스타일 예시') {
  return url ? `<span class="rg-media ai-style-media"><img ${attrs} src="${url}" alt="" width="768" height="512" loading="lazy" decoding="async"><span class="rg-fallback" hidden>이미지 준비 중</span><span class="rg-badge">${badge}</span></span>` : '';
}
