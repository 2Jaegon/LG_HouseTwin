"""요소 해시번호: 웹(apps/web/js/objhash.js)과 같은 규칙. 하우니에서 #번호로 대상을 콕 집는다."""
from core.objhash import fnv1a, resolve, shorten, tokens

# FNV-1a 32비트 표준 시험값 (웹 테스트 tests/web/objhash.test.mjs도 같은 값을 본다)
CROSS = {"placement:pl_001": "866c2faa"}


def test_fnv1a_standard_vectors():
    assert fnv1a("") == "811c9dc5"
    assert fnv1a("a") == "e40c292c"
    assert fnv1a("foobar") == "bf9cf968"


def test_fnv1a_matches_web():
    for k, v in CROSS.items():
        assert fnv1a(k) == v


def test_shorten_default_five_and_grows_on_shared_prefix():
    got = shorten({"a": "abcde111", "b": "abcde222", "c": "12345678"})
    assert got == {"a": "abcde1", "b": "abcde2", "c": "12345"}


def test_tokens_reads_hash_marks_only():
    assert tokens("#abcde 왼쪽으로 30cm, #12345도") == ["abcde", "12345"]
    assert tokens("3번 #색 #ab") == []  # 4자 미만·16진수가 아닌 것은 번호가 아니다


def test_resolve_by_prefix_and_reports_ambiguous():
    fulls = {("placement", "pl_1"): "abcde111", ("object", "o3"): "abcde222", ("wall", "w1"): "12345678"}
    hit, miss = resolve(["12345", "abcde1", "abcde", "fffff"], fulls)
    assert [h["key"] for h in hit] == [("wall", "w1"), ("placement", "pl_1")]
    assert miss == {"abcde": "ambiguous", "fffff": "unknown"}
