// 채광(실제 해)일 때 조명 세기. three.js 없이 숫자만 계산한다 (viewer.js applySun이 쓴다)
// sun = {up, intensity(0~1), sky(0~1)} (채광 API의 sun). 반환: 직사광·하늘빛(반구광)·주변 반사 세기

export function sunLevels(sun) {
  // 직사광은 실내 간접광보다 몇 배 밝다: 창으로 든 볕이 바닥에 또렷하게
  const direct = sun.up ? 6.0 * sun.intensity : 0;
  // 하늘빛: 해가 진 뒤에도 박명(sky)만큼 남았다가 서서히 어두워진다
  const sky = sun.sky ?? (sun.up ? 1 : 0);
  // 낮 그늘도 평소 화면과 비슷하게: 집 안은 볕 든 자리 말고는 다 그늘이라, 그늘이 어두우면 집 전체가 까맣게 보인다.
  // 브라우저에서 잰 밝은 마루 (평소 207,192,173): 하늘빛 0.56·반사 0.38 → (128,111,92), 0.99·0.6 → (125,108,90)
  return { sun: direct, hemi: 0.1 + 0.85 * sky + 0.5 * Math.min(1, sun.intensity * 1.4), env: 0.08 + 0.92 * sky };
}
