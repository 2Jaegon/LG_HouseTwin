"""계정: 고객·설계·기사·관리자. 비밀번호는 scrypt로만 저장하고, 로그인 토큰은 해시만 저장한다.

- 고객: 가입하면 바로 쓴다.
- 설계: 가입하면 바로 쓴다. 집에 대한 권한은 없고, 고객이 보낸 기준본만 본다 (service_handover.my_handovers).
- 기사: 서비스센터·사번·연락처를 받아 가입하고, 관리자가 승인해야 기사 기능을 쓴다.
- 관리자: 가입으로는 만들 수 없다. 서버 .env의 ADMIN_EMAIL·ADMIN_PASSWORD로 시작할 때 만든다.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
from datetime import datetime, timedelta, timezone

from .store import Store

EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,24}$")
ROLES = ("customer", "designer", "technician")
BELONGING_GROUPS = ("mine", "furniture", "storage")  # 내 짐으로 둘 수 있는 가구 묶음 (core/decor.py group)
PURPOSES = ("move", "remodel", "appliance", "browse")  # 가입 설문: 이사·입주, 리모델링, 가전 바꾸기, 둘러보기
TECH_STATUSES = ("pending", "approved", "suspended", "rejected")
SESSION_DAYS = 30
CODE_CHARS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # 받는 사람 코드: 헷갈리는 0·O·1·I·L은 뺀다
_SCRYPT = dict(n=2**14, r=8, p=1, dklen=32)


class AuthError(Exception):
    """401: 로그인이 필요하거나 토큰이 틀림"""


class Forbidden(Exception):
    """403: 로그인은 했지만 권한이 없음"""


class Conflict(Exception):
    """409: 이미 있는 이메일"""


class NeedInfo(Exception):
    """428: 구글로 기사 가입할 때 서비스센터·사번·연락처가 더 필요함"""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, **_SCRYPT)
    return f"scrypt${salt.hex()}${h.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, salt, h = stored.split("$")
        got = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), **_SCRYPT)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(got.hex(), h)


# 없는 이메일로 로그인해도 시간이 비슷하게 걸리게 (이메일 존재 여부 노출 방지)
_DUMMY = hash_password(secrets.token_hex(8))


def _token_id(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def public(u: dict) -> dict:
    out = {k: v for k, v in u.items() if k not in ("pw", "google_sub", "sessions_from")}
    if u.get("google_sub"):
        out["google"] = True
    return out


class Accounts:
    def __init__(self, db: Store):
        self.db = db
        self.ensure_admin()

    # ---- 관리자 ----
    def ensure_admin(self) -> None:
        email, pw = os.getenv("ADMIN_EMAIL", "").strip().lower(), os.getenv("ADMIN_PASSWORD", "")
        if not email or not pw:
            return
        if len(pw) < 10:
            raise ValueError("ADMIN_PASSWORD는 10자 이상이어야 합니다")
        u = self.find_by_email(email)
        pw_changed = False
        if u is None:
            uid = self.db.next_id("u")
            u = {"user_id": uid, "email": email, "name": "관리자", "role": "admin", "status": "active",
                 "created_at": _now().isoformat(timespec="seconds")}
            self.db.put("email", email, {"user_id": uid})
        elif u["role"] != "admin":
            raise ValueError("ADMIN_EMAIL이 이미 고객·기사 계정으로 쓰이고 있습니다")
        else:
            pw_changed = not verify_password(pw, u.get("pw", ""))
        if not verify_password(pw, u.get("pw", "")):
            u["pw"] = hash_password(pw)
        self.db.put("user", u["user_id"], u)
        if pw_changed:
            self.revoke_user_sessions(u["user_id"])
            self.db.audit("admin_password_rotated", u["user_id"], {})

    # ---- 조회 ----
    def find_by_email(self, email: str) -> dict | None:
        ref = self.db.get("email", email.strip().lower())
        return self.db.get("user", ref["user_id"]) if ref else None

    def get(self, uid: str) -> dict | None:
        return self.db.get("user", uid)

    # ---- 가입·로그인 ----
    def signup(self, email: str, password: str, name: str, role: str, phone: str | None = None,
               center: str | None = None, employee_no: str | None = None) -> tuple[str, dict]:
        email = email.strip().lower()
        if not EMAIL_RE.match(email):
            raise ValueError("이메일 형식이 아닙니다")
        if role not in ROLES:
            raise ValueError("가입 유형은 고객·설계·기사만 됩니다")
        if not (8 <= len(password) <= 128):
            raise ValueError("비밀번호는 8자 이상 128자 이하")
        if not name.strip():
            raise ValueError("이름을 넣어 주세요")
        if role == "technician" and not all(x and x.strip() for x in (phone, center, employee_no)):
            raise ValueError("기사 가입은 연락처·서비스센터·사번이 필요합니다")
        if self.find_by_email(email):
            raise Conflict("이미 가입된 이메일입니다")
        uid = self.db.next_id("u")
        if not self.db.put_if_absent("email", email, {"user_id": uid}):
            raise Conflict("이미 가입된 이메일입니다")
        u = {"user_id": uid, "email": email, "name": name.strip(), "role": role,
             "status": "pending" if role == "technician" else "active",
             "created_at": _now().isoformat(timespec="seconds"), "pw": hash_password(password)}
        if role == "technician":
            u.update(phone=phone.strip(), center=center.strip(), employee_no=employee_no.strip())
        self.db.put("user", uid, u)
        self.db.audit("signup", uid, {"role": role})
        return self._issue(u), public(u)

    def login(self, email: str, password: str) -> tuple[str, dict]:
        u = self.find_by_email(email)
        ok = verify_password(password, u["pw"] if u and u.get("pw") else _DUMMY)
        if not (u and ok):
            raise AuthError("이메일 또는 비밀번호가 맞지 않습니다")
        if u["status"] in ("suspended", "rejected"):
            raise Forbidden("이용이 중지된 계정입니다. 관리자에게 문의해 주세요")
        return self._issue(u), public(u)

    def google_login(self, g: dict, role: str = "customer", phone: str | None = None,
                     center: str | None = None, employee_no: str | None = None) -> tuple[str, dict, bool]:
        """구글이 확인한 계정 g={sub,email,name}으로 로그인. 같은 구글 계정·같은 이메일이 있으면 그 계정에 연결하고,
        없으면 새로 만든다(고객은 바로, 기사는 정보를 받아 승인 대기).
        구글이 확인한 이메일이 서버 .env ADMIN_EMAIL이면 관리자로 들어간다(없으면 만들고, 고객이면 올린다)."""
        ref = self.db.get("gsub", g["sub"])
        u = self.get(ref["user_id"]) if ref else self.find_by_email(g["email"])
        is_admin_email = g["email"].strip().lower() == os.getenv("ADMIN_EMAIL", "").strip().lower() != ""
        if is_admin_email:
            g = {**g, "email": g["email"].strip().lower()}
            if u is None:
                uid = self.db.next_id("u")
                u = {"user_id": uid, "email": g["email"], "name": "관리자", "role": "admin", "status": "active",
                     "created_at": _now().isoformat(timespec="seconds")}
                self.db.put("email", g["email"], {"user_id": uid})
            elif u["role"] != "admin" and u["email"] == g["email"]:
                # 관리자 계정이 생기기 전에 이 이메일이 고객으로 먼저 만들어졌을 때
                u.update(role="admin", status="active", name="관리자")
                self.db.audit("admin_promoted", u["user_id"], {})
        created = u is None
        if created:
            if role not in ROLES:
                raise ValueError("가입 유형은 고객·설계·기사만 됩니다")
            tech = role == "technician"
            if tech and not all(x and x.strip() for x in (phone, center, employee_no)):
                raise NeedInfo("기사 가입은 서비스센터·사번·연락처가 필요해요")
            uid = self.db.next_id("u")
            u = {"user_id": uid, "email": g["email"], "name": g["name"] or g["email"].split("@")[0], "role": role,
                 "status": "pending" if tech else "active", "created_at": _now().isoformat(timespec="seconds")}
            if tech:
                u.update(phone=phone.strip(), center=center.strip(), employee_no=employee_no.strip())
            self.db.put("email", g["email"], {"user_id": uid})
        elif u["role"] == "admin" and not is_admin_email:
            raise Forbidden("관리자 계정은 구글로 로그인할 수 없어요")
        if u["status"] in ("suspended", "rejected"):
            raise Forbidden("이용이 중지된 계정입니다. 관리자에게 문의해 주세요")
        if u.get("google_sub") and u["google_sub"] != g["sub"]:
            # 같은 이메일이라도 이미 다른 구글 계정이 연결돼 있으면 바꿔 끼우지 않는다
            raise AuthError("이 이메일에는 다른 구글 계정이 연결돼 있어요")
        if not u.get("google_sub") and u["role"] == "admin":
            # 관리자 비밀번호는 .env 것이라 끄지 않는다(끄면 서버를 켤 때마다 관리자 로그인이 다 끊긴다)
            u["google_sub"] = g["sub"]
            self.db.put("gsub", g["sub"], {"user_id": u["user_id"]})
        elif not u.get("google_sub"):
            u["google_sub"] = g["sub"]
            # 남이 이 이메일로 먼저 비밀번호 가입해 뒀을 수 있다: 구글로 주인이 확인되면 그 비밀번호는 끈다
            u.pop("pw", None)
            # 그 사람이 비밀번호로 받아 둔 로그인도 끊는다: 이 시각 전에 낸 토큰은 받지 않는다
            u["sessions_from"] = _now().isoformat()
            self.db.put("gsub", g["sub"], {"user_id": u["user_id"]})
        self.db.put("user", u["user_id"], u)
        return self._issue(u), public(u), created

    def set_prefs(self, uid: str, purpose: str | None, interests: list[str]) -> dict:
        """가입 설문 답(또는 '나중에')을 계정에 적는다. prefs가 있으면 다시 묻지 않는다. 가전 종류는 Service.set_prefs가 본다."""
        if purpose is not None and purpose not in PURPOSES:
            raise ValueError("알 수 없는 목적이에요")
        picked = list(dict.fromkeys(interests))
        u = self.get(uid)
        u["prefs"] = {"purpose": purpose, "interests": picked}
        self.db.put("user", uid, u)
        return public(u)

    # ---- 내 짐 (스캔 물건·보유 가전·모의 가전을 집을 넘어 들고 다닌다) ----
    def belongings(self, uid: str) -> dict:
        """계정에 모아 둔 짐. 계정 문서와 따로 둔다 (통째로 다시 쓰다 그사이 바뀐 로그인 상태를 되돌리지 않게)."""
        return {"items": list((self.db.get("belongings", uid) or {}).get("items") or [])}

    def set_belongings(self, uid: str, items: list[dict]) -> dict:
        """짐 목록을 통째로 바꾼다. 놓을 모양이 있는 종류, 5 cm~5 m 크기만 받는다."""
        from .decor import DECOR
        self.get(uid)
        seen = set()
        for it in items:
            if it["category"] not in DECOR or DECOR[it["category"]]["group"] not in BELONGING_GROUPS:
                raise ValueError("놓을 수 없는 종류예요")
            if not all(isinstance(v, (int, float)) and 0.05 <= v <= 5 for v in it["size_m"]):
                raise ValueError("크기는 5 cm에서 5 m 사이여야 해요")
            if it["id"] in seen:
                raise ValueError("같은 짐 번호가 두 번 있어요")
            seen.add(it["id"])
        self.db.put("belongings", uid, {"items": items})
        return {"items": items}

    # ---- 받는 사람 코드 (함께 보기) ----
    def handover_code(self, uid: str) -> str:
        """고객이 기준본을 보낼 때 넣는 여섯 글자. 처음 볼 때 만들고 그 뒤로 그대로다.
        가입 이메일은 본인 확인을 하지 않아서, 이메일로 보내면 남이 먼저 가입해 둔 계정에 연락처가 갈 수 있다."""
        while not (mine := self.db.get("ho_code_of", uid)):  # 계정 문서에 두면 통째로 다시 쓰다 그사이 바뀐 상태를 되돌린다
            code = "".join(secrets.choice(CODE_CHARS) for _ in range(6))
            if self.db.put_if_absent("ho_code", code, {"user_id": uid}):
                self.db.put_if_absent("ho_code_of", uid, {"code": code})
        return mine["code"]

    def find_by_code(self, code: str) -> dict | None:
        ref = self.db.get("ho_code", re.sub(r"[^A-Z0-9]", "", code.upper()))
        u = self.get(ref["user_id"]) if ref else None
        return u if u and u["status"] not in ("suspended", "rejected") else None

    def _issue(self, u: dict) -> str:
        token = secrets.token_urlsafe(32)
        now_t = _now()
        exp = (now_t + timedelta(days=SESSION_DAYS)).isoformat()
        self.db.purge_expired_sessions(now_t.isoformat())
        self.db.put("session", _token_id(token), {"user_id": u["user_id"], "expires_at": exp,
                                                   "issued_at": now_t.isoformat()}, parent=u["user_id"])
        return token

    def revoke_user_sessions(self, uid: str) -> int:
        return self.db.delete_by_parent("session", uid)

    def logout(self, token: str) -> None:
        self.db.delete("session", _token_id(token))

    def user_for_token(self, token: str | None) -> dict | None:
        """토큰이 맞고 계정이 살아 있으면 계정(비밀번호 해시 뺀 것)."""
        if not token:
            return None
        sid = _token_id(token)
        s = self.db.get("session", sid)
        if not s:
            return None
        if datetime.fromisoformat(s["expires_at"]) < _now():
            self.db.delete("session", sid)
            return None
        u = self.get(s["user_id"])
        if not u or u["status"] in ("suspended", "rejected"):
            return None
        if u.get("sessions_from") and (s.get("issued_at") or "") < u["sessions_from"]:
            self.db.delete("session", sid)  # 구글로 주인이 확인되기 전에 낸 로그인
            return None
        return public(u)

    # ---- 기사 관리 (관리자) ----
    def technicians(self) -> list[dict]:
        return [public(u) for u in self.db.list("user") if u["role"] == "technician"]

    def set_technician_status(self, uid: str, status: str) -> dict:
        if status not in TECH_STATUSES:
            raise ValueError(f"status는 {TECH_STATUSES} 중 하나")
        u = self.get(uid)
        if not u or u["role"] != "technician":
            raise KeyError(f"기사 계정 없음: {uid}")
        u["status"] = status
        u["status_at"] = _now().isoformat(timespec="seconds")
        self.db.put("user", uid, u)
        if status in ("suspended", "rejected"):
            self.revoke_user_sessions(uid)
        self.db.audit("tech_status", uid, {"status": status})
        return public(u)


def is_approved_tech(u: dict | None) -> bool:
    return bool(u) and (u["role"] == "admin" or (u["role"] == "technician" and u["status"] == "approved"))
