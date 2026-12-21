// 제품 모델 목록 둘을 하나로: 전달받은 제품 모델(models/products) + 시연용 가상 제품 모델(models/demo).
// 가상 모델 파일은 다른 폴더라 제품 모델 폴더 기준 경로로 바꿔 준다. 같은 이름이면 전달받은 모델을 쓴다.
export const MODEL_INDEXES = ["models/products/index.json", "models/demo/index.json"];
export const mergeModelIndex = (main, demo) => ({
  ...main,
  models: {
    ...Object.fromEntries(Object.entries(demo?.models || {}).map(([sku, e]) => [sku, { ...e, file: "../demo/" + e.file }])),
    ...(main?.models || {}),
  },
});
