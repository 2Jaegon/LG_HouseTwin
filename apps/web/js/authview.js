// 로그인·회원가입 창의 화면 내용. DOM 없이 글자만 만든다 (account.js가 넣고 단추를 잇는다). 테스트: tests/web/authview.test.mjs
// - 로그인에는 고객·기사 고르기가 없다: 서버가 계정으로 안다. 기사 화면에서 열면 제목만 '기사 로그인'.
// - 가입은 고객이 기본이고, 기사 가입은 아래 작은 링크.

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

function switches(signup, tech) {
  const here = tech ? "technician" : "customer", other = tech ? "customer" : "technician";
  const otherLine = tech ? "고객이신가요?" : "서비스 기사이신가요?";
  const otherLink = `<a href="#" data-go="signup:${other}">${tech ? "고객으로 가입" : "기사로 가입"}</a>`;
  const first = signup
    ? `이미 계정이 있나요? <a href="#" data-go="login:${here}">로그인</a>`
    : `처음이세요? <a href="#" data-go="signup:${here}">${tech ? "기사 회원가입" : "회원가입"}</a>`;
  return `<p class="auth-switch">${first}</p><p class="auth-switch sub">${otherLine} ${otherLink}</p>`;
}

export function authHtml({ mode, role, reason = "" }, esc) {
  const signup = mode === "signup", tech = role === "technician";
  const title = signup ? (tech ? "기사 회원가입" : "회원가입") : (tech ? "기사 로그인" : "로그인");
  return authShell(`
    <h2 id="authH">${title}</h2>
    ${reason ? `<p class="auth-reason">${esc(reason)}</p>` : ""}
    <div class="g-wrap" hidden>
      <div class="g-btn"></div>
      <p class="auth-or"><span>또는 이메일로</span></p>
    </div>
    ${field("aEmail", "email", "이메일", 'type="email" autocomplete="email" maxlength="254"')}
    ${field("aPw", "password", signup ? "비밀번호 <em>8자 이상</em>" : "비밀번호",
      `type="password" autocomplete="${signup ? "new-password" : "current-password"}" minlength="${signup ? 8 : 1}" maxlength="128"`)}
    ${signup ? field("aName", "name", "이름", 'maxlength="40" autocomplete="name"') : ""}
    ${signup && tech ? `
      <div class="auth-2">
        <div>${field("aCenter", "center", "서비스센터", 'maxlength="60" placeholder="예: 강남 서비스센터"')}</div>
        <div>${field("aNo", "employee_no", "사번", 'maxlength="30"')}</div>
      </div>
      ${field("aPhone", "phone", "연락처", 'type="tel" maxlength="30" autocomplete="tel"')}
      <p class="auth-note">관리자가 확인하고 승인하면 상담 요청과 스캔 등록을 쓸 수 있어요.</p>` : ""}
    <p class="auth-err" role="alert" hidden></p>
    <button class="primary auth-go">${signup ? "가입하기" : "로그인"}</button>
    ${switches(signup, tech)}`);
}
