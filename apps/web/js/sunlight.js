// 채광(실제 해)일 때 조명 세기. three.js 없이 숫자만 계산한다 (viewer.js applySun이 쓴다)
// sun = {up, intensity(0~1), sky(0~1)} (채광 API의 sun). 반환: 직사광·하늘빛(반구광)·주변 반사 세기

export function sunLevels(sun) {
  // 직사광은 실내 간접광보다 몇 배 밝다: 창으로 든 볕이 바닥에 또렷하게
  const direct = sun.up ? 6.0 * sun.intensity : 0;
  // 하늘빛: 해가 진 뒤에도 박명(sky)만큼 남았다가 서서히 어두워진다
  const sky = sun.sky ?? (sun.up ? 1 : 0);
  // 낮 그늘도 바닥·가구 색이 보이게: 볕이 한 군데도 안 드는 집(창 밖이 막힌 집, 북향 방)은 집 전체가 그늘이다.
  // 예전 값(하늘빛 0.56, 반사 0.38)으로는 밝은 마루가 (128,111,92)까지 어두워졌다. 지금 값은 (160,143,122)쯤
  return { sun: direct, hemi: 0.1 + 0.5 * sky + 0.4 * Math.min(1, sun.intensity * 1.4), env: 0.08 + 0.52 * sky };
}
