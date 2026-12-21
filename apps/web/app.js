// LG 빌트인 가상 리모델링 웹앱 (빌드 없음). 화면: 내 집 스캔(#/), 새 스캔(#/new), 방문 신청(#/r), 기사(#/t), 리모델링(#/c/:pid), 내 집(#/me), 관리자(#/admin 방문 신청, #/admin/techs 기사 관리), 업체 기준본(#/s/:token)
// #/ 는 꾸미던 집이 있으면 그 집으로 바로 간다. 방문 신청 같은 화면에 다녀와도 다시 올릴 필요가 없다.
import { cleanup, currentUser, lastHome, homeHref } from "./js/core.js";
import { selfScan, home } from "./js/pages.js";
import { technicianHome, technician } from "./js/techpages.js";
import { customer } from "./js/remodel.js";
import { setupInstall } from "./js/install.js";
import { rolePage } from "./js/handoverview.js";
import { isPro } from "./js/handover.js";
import { mountAccount, myHomes, adminPage, techGate } from "./js/account.js";
import { watchOrig } from "./js/origval.js";

function route() {
  // 한 화면의 정리 함수가 실패해도 나머지(저장 막대 타이머 등)는 꼭 정리한다
  cleanup.splice(0).forEach((f) => { try { f(); } catch { /* 이미 사라진 화면 */ } });
  const [path] = location.hash.slice(1).split("?");
  const parts = path.split("/").filter(Boolean);
  document.body.dataset.route = parts[0] || "home";
  if (parts[0] === "s" && parts[1]) return rolePage(parts[1]); // 업체가 받은 기준본 링크 (로그인 없음)
  if (parts[0] === "t") return techGate(() => (parts[1] ? technician(parts[1]) : technicianHome()));
  if (parts[0] === "me") return myHomes();
  if (parts[0] === "admin") return adminPage(parts[1]);
  if (parts[0] === "c" && parts[1]) return customer(parts[1]);
  if (parts[0] === "r") return home();
  if (!parts[0] && isPro(currentUser())) { location.replace("#/me"); return; } // 설계·기사는 받은 집이 첫 화면
  if (parts[0] !== "new" && lastHome()) { location.replace(homeHref()); return; }
  document.body.dataset.route = "home";
  return selfScan();
}
window.addEventListener("hashchange", route);
route();
setupInstall();
watchOrig(); // 고치기 칸마다 처음 값 (data-orig 범위 안의 숫자 칸)
mountAccount(document.getElementById("acct"));
