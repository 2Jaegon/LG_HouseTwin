// 로그인·회원가입 창의 화면 내용. DOM 없이 글자만 만든다 (account.js가 넣고 단추를 잇는다). 테스트: tests/web/authview.test.mjs
// - 로그인에는 고객·기사 고르기가 없다: 서버가 계정으로 안다. 기사 화면에서 열면 제목만 '기사 로그인'.
// - 가입은 고객이 기본이고, 설계·기사 가입은 아래 작은 링크.
import { josa } from "./josa.js";

const EMAIL = /^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,24}$/; // 서버 core/accounts.py EMAIL_RE와 같다
const FIELDS = [["email", "이메일"], ["password", "비밀번호"], ["name", "이름"], ["center", "서비스센터"], ["employee_no", "사번"], ["phone", "연락처"]];

/** 보내기 전 검사. values = 창에 있는 칸. 처음 걸리는 {field, msg}, 없으면 null */
export function checkAuth(values, signup) {
  for (const [field, label] of FIELDS) {
    if (!(field in values)) continue;
    const v = String(values[field]).trim();
    if (!v) return { field, msg: `${label}${josa(label, "을")} 넣어 주세요` };
    if (!signup) continue;
    if (field === "email" && !EMAIL.test(v)) return { field, msg: "이메일 주소를 확인해 주세요" };
    if (field === "password" && values.password.length < 8) return { field, msg: "비밀번호는 8자 이상이어야 해요" };
  }
  return null;
}

/** 왼쪽 사진(좁은 화면에서는 숨김) + 오른쪽 내용 */
export function authShell(inner) {
  return `<div class="auth-grid">
    <div class="auth-pic" aria-hidden="true"><img src="img/hero-kitchen.webp" alt="" draggable="false"></div>
    <form method="dialog" class="auth-form" novalidate>
      <button type="button" class="auth-x" aria-label="닫기">×</button>
      ${inner}
    </form>
  </div>`;
}

const field = (id, name, label, attrs) => `<label for="${id}">${label}</label><input id="${id}" name="${name}" required ${attrs}>`;

const WORK = { designer: "설계", technician: "기사" }; // 일하는 사람 계정

function switches(signup, role) {
  const work = WORK[role];
  const others = work ? `고객이신가요? <a href="#" data-go="signup:customer">고객으로 가입</a>`
    : `업체에서 오셨나요? ${Object.entries(WORK).map(([k, t]) => `<a href="#" data-go="signup:${k}">${t}로 가입</a>`).join(" ")}`;
  const first = signup
    ? `이미 계정이 있나요? <a href="#" data-go="login:${role}">로그인</a>`
    : `처음이세요? <a href="#" data-go="signup:${role}">${work ? `${work} 회원가입` : "회원가입"}</a>`;
  return `<p class="auth-switch">${first}</p><p class="auth-switch sub">${others}</p>`;
}

export function authHtml({ mode, role, reason = "" }, esc) {
  const signup = mode === "signup", tech = role === "technician";
  const title = `${WORK[role] ? `${WORK[role]} ` : ""}${signup ? "회원가입" : "로그인"}`;
  return authShell(`
    <h2 id="authH">${title}</h2>
    ${reason ? `<p class="auth-reason">${esc(reason)}</p>` : ""}
    <div class="g-wrap" hidden>
      <div class="g-btn"></div>
      <p class="auth-or"><span>또는 이메일로</span></p>
    </div>
    ${field("aEmail", "email", "이메일", 'type="email" autocomplete="email" maxlength="254"')}
    <label for="aPw">${signup ? "비밀번호 <em>8자 이상</em>" : "비밀번호"}</label>
    <div class="pw-row">
      <input id="aPw" name="password" required type="password" autocomplete="${signup ? "new-password" : "current-password"}" minlength="${signup ? 8 : 1}" maxlength="128">
      <button type="button" class="pw-see" aria-controls="aPw">보기</button>
    </div>
    ${signup ? field("aName", "name", "이름", 'maxlength="40" autocomplete="name"') : ""}
    ${signup && tech ? `
      <div class="auth-2">
        <div>${field("aCenter", "center", "서비스센터", 'maxlength="60" placeholder="예: 강남 서비스센터"')}</div>
        <div>${field("aNo", "employee_no", "사번", 'maxlength="30"')}</div>
      </div>
      ${field("aPhone", "phone", "연락처", 'type="tel" maxlength="30" autocomplete="tel"')}
      <p class="auth-note">관리자가 확인하고 승인하면 상담 요청과 스캔 등록을 쓸 수 있어요.</p>` : ""}
    <p class="auth-err" id="authErr" role="alert" hidden></p>
    <button class="primary auth-go">${signup ? "가입하기" : "로그인"}</button>
    ${switches(signup, role)}`);
}
