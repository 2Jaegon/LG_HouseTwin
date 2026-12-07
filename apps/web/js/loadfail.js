// 집(프로젝트)을 불러오지 못했을 때 보일 안내: 까닭(상태 코드 + 짧은 말)과 다시 시도할 만한지. 404(집 없음)는 remodel.js가 따로 다룬다.
export const NO_SERVER = "서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요";
const NO_ACCESS = "이 집을 볼 권한이 없어요. 받은 링크 전체(…?t=…)로 다시 열어 주세요";

export function loadFailInfo(err) {
  const status = err?.status;
  const title = "집을 불러오지 못했어요";
  if (!status) return { title, reason: NO_SERVER, retry: true }; // 연결 자체가 안 됨 (fetch 실패)
  if (status === 401 || status === 403) return { title, reason: `${NO_ACCESS} (오류 ${status})`, retry: false };
  if (status >= 500) return { title, reason: `${NO_SERVER} (오류 ${status})`, retry: true };
  return { title, reason: `${err.message || "알 수 없는 오류예요"} (오류 ${status})`, retry: true };
}
