"""집 안 요소마다 짧은 해시번호 (#a3f9c). 하우니에 '#번호'로 적으면 그 대상을 콕 집는다.

- 새로 저장하지 않는다. 이미 있는 id에서 계산한다: FNV-1a 32비트("종류:id") → 16진수 8자리.
- 보여 줄 때는 앞 5자리. 같은 집에서 앞자리가 겹치면 겹치지 않을 때까지 늘린다.
- 웹(apps/web/js/objhash.js)이 같은 규칙으로 계산한다. 웹이 모르는 요소가 있어 길이가 달라도
  서버는 앞자리로 찾으니(resolve) 같은 대상을 가리킨다. 둘 이상 걸리면 모호하다고 돌려준다.
"""
from __future__ import annotations

import re

SHORT = 5
TOKEN = re.compile(r"#([0-9a-f]{4,8})(?![0-9a-z])", re.I)  # 뒤에 한글 조사가 붙어도 된다


def fnv1a(text: str) -> str:
    h = 0x811C9DC5
    for b in text.encode("utf-8"):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


def shorten(fulls: dict) -> dict:
    """{key: 8자리} → {key: 겹치지 않는 가장 짧은 앞자리 (5자리부터)}"""
    out = {}
    for k, f in fulls.items():
        n = SHORT
        while n < len(f) and any(o[:n] == f[:n] for kk, o in fulls.items() if kk != k):
            n += 1
        out[k] = f[:n]
    return out


def tokens(text: str) -> list[str]:
    return [m.lower() for m in TOKEN.findall(text or "")]


def resolve(toks: list[str], fulls: dict) -> tuple[list[dict], dict]:
    """앞자리로 찾는다. (찾은 것 [{token, key}], 못 찾은 것 {token: unknown | ambiguous})"""
    hit, miss = [], {}
    for t in dict.fromkeys(toks):
        keys = [k for k, f in fulls.items() if f.startswith(t)]
        if len(keys) == 1:
            hit.append({"token": t, "key": keys[0]})
        else:
            miss[t] = "ambiguous" if keys else "unknown"
    return hit, miss
