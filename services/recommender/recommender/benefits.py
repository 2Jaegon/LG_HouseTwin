"""LG_benefits(n8n) 할인 혜택 수집 API 연동 및 규칙 기반 최대 할인 계산기.

LLM 추측 없이 검증 통과 혜택(`schema_version 2`)과 카탈로그 가격만을 바탕으로
안전한 최대 할인 예상가와 `'확인 필요'`(조건부·구독·중복 미확인) 목록을 계산한다.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Optional

NOTICE_TEXT = "결제 시점의 LGE.COM·카드사 안내가 우선합니다."
MAX_RESPONSE_BYTES = 10_000_000
KST = timezone(timedelta(hours=9))
_ISSUER_ALIASES = {
    "신한": "신한",
    "삼성": "삼성",
    "현대": "현대",
    "KB": "KB국민",
    "국민": "KB국민",
    "KB국민": "KB국민",
    "롯데": "롯데",
    "하나": "하나",
    "우리": "우리",
    "NH": "NH농협",
    "농협": "NH농협",
    "NH농협": "NH농협",
    "BC": "BC",
    "비씨": "BC",
    "네이버": "네이버페이",
    "N페이": "네이버페이",
    "네이버페이": "네이버페이",
    "카카오": "카카오페이",
    "카카오페이": "카카오페이",
    "토스": "토스페이",
    "토스페이": "토스페이",
}
CONDITIONAL_TITLE_KEYWORDS = (
    "응모",
    "추첨",
    "리뷰",
    "포토리뷰",
    "교체보상",
    "교체 보상",
    "웨딩",
    "신혼",
    "첫구매",
    "첫 구매",
    "임직원",
    "복지",
)


def normalize_sku(sku: str | None) -> str:
    """전체 모델 코드(예: DUE6BGE.AKOR)를 LG_benefits 기준 기본 코드(DUE6BGE)로 정규화한다."""
    s = str(sku or "").strip()
    if not s:
        return ""
    return s.split(".", 1)[0].strip().upper()


def safe_http_url(url: Any) -> Optional[str]:
    """외부 URL은 http/https 스킴과 호스트가 있는 경우만 허용한다."""
    if not isinstance(url, str):
        return None
    s = url.strip()
    if not s:
        return None
    try:
        parsed = urllib.parse.urlparse(s)
    except ValueError:
        return None
    if parsed.scheme.lower() in ("http", "https") and parsed.netloc:
        return s
    return None


def normalize_issuer(name: Any) -> str:
    """카드·간편결제사 표기 변형('신한카드', '국민', 'N페이' 등)을 정규화한다."""
    s = str(name or "").strip()
    if not s:
        return ""
    if s.endswith("카드") and len(s) > 2:
        s = s[:-2].strip()
    return _ISSUER_ALIASES.get(s, _ISSUER_ALIASES.get(s.upper(), s))


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201
        raise urllib.error.HTTPError(req.full_url, code, f"Redirect blocked: {msg}", headers, fp)


_NO_REDIRECT_OPENER = urllib.request.build_opener(_NoRedirectHandler())


def _default_fetcher(url: str, headers: dict[str, str], timeout: float) -> str:
    if safe_http_url(url) is None:
        raise ValueError("허용되지 않은 URL 스킴입니다.")
    req = urllib.request.Request(url, headers=headers)
    with _NO_REDIRECT_OPENER.open(req, timeout=timeout) as resp:  # noqa: S310
        return resp.read(MAX_RESPONSE_BYTES).decode("utf-8")


class LgbClient:
    """LG_benefits n8n 웹훅(`GET /webhook/lgb-benefits?include=products,models`) 클라이언트."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout_s: Optional[float] = None,
        cache_ttl_s: Optional[float] = None,
        negative_ttl_s: Optional[float] = None,
        fetcher: Optional[Callable[[str, dict[str, str], float], str]] = None,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        self._base_url = base_url
        self._api_key = api_key
        self._timeout_s = timeout_s
        self._cache_ttl_s = cache_ttl_s
        self._negative_ttl_s = negative_ttl_s
        self.fetcher = fetcher or _default_fetcher
        self.clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._fetch_lock = threading.Lock()
        self._cache: Optional[dict[str, Any]] = None
        self._cached_at: float = 0.0
        self._last_fail_at: Optional[float] = None
        self._last_fail_note: Optional[str] = None

    def _cfg(self) -> tuple[str, str, float, float, float]:
        base = (self._base_url if self._base_url is not None else os.getenv("LGB_API_BASE_URL", "http://127.0.0.1:5678")).strip()
        key = (self._api_key if self._api_key is not None else os.getenv("LGB_API_KEY", "")).strip()
        timeout = float(self._timeout_s if self._timeout_s is not None else os.getenv("LGB_TIMEOUT_S", "5"))
        ttl = float(self._cache_ttl_s if self._cache_ttl_s is not None else os.getenv("LGB_CACHE_TTL_S", "600"))
        neg_ttl = float(self._negative_ttl_s if self._negative_ttl_s is not None else os.getenv("LGB_NEGATIVE_TTL_S", "15"))
        return base, key, timeout, ttl, neg_ttl

    def get_snapshot(self, force: bool = False) -> tuple[Optional[dict[str, Any]], bool, Optional[str]]:
        """`(snapshot, fallback_used, error_note)` 반환. 절대 api_key를 에러 문구에 넣지 않는다."""
        base, key, timeout, ttl, neg_ttl = self._cfg()
        with self._lock:
            now_t = self.clock()
            if not force and self._cache is not None and (now_t - self._cached_at) < ttl:
                return self._cache, False, None

        if not base or not key:
            with self._lock:
                if self._cache is not None:
                    return self._cache, True, "LG_benefits API 설정이 비어 있어 이전 캐시를 사용합니다."
            return None, True, "LG_benefits API 연동 설정(LGB_API_KEY)이 필요합니다."

        if safe_http_url(base) is None:
            with self._lock:
                if self._cache is not None:
                    return self._cache, True, "LG_benefits API URL 형식이 올바르지 않습니다."
            return None, True, "LG_benefits API URL 형식이 올바르지 않습니다."

        url = f"{base.rstrip('/')}/webhook/lgb-benefits?include=products,models"
        with self._fetch_lock:
            with self._lock:
                now_t = self.clock()
                if not force and self._cache is not None and (now_t - self._cached_at) < ttl:
                    return self._cache, False, None
                if (
                    not force
                    and neg_ttl > 0
                    and self._last_fail_at is not None
                    and (now_t - self._last_fail_at) < neg_ttl
                ):
                    if self._cache is not None:
                        return self._cache, True, self._last_fail_note
                    return None, True, self._last_fail_note

            try:
                raw = self.fetcher(url, {"X-LGB-Key": key, "Accept": "application/json"}, timeout)
                data = json.loads(raw)
                if not isinstance(data, dict) or "benefits" not in data:
                    raise ValueError("응답 형식이 올바르지 않습니다.")
            except UnicodeEncodeError:
                note = "LG_benefits API 키(LGB_API_KEY) 형식이 올바르지 않습니다."
            except urllib.error.HTTPError as e:
                note = f"LG_benefits API 오류 (HTTP {e.code})"
            except (urllib.error.URLError, TimeoutError, OSError):
                note = "LG_benefits API 연결 시간 초과 또는 네트워크 오류"
            except (ValueError, json.JSONDecodeError):
                note = "LG_benefits API 응답 파싱 실패"
            else:
                with self._lock:
                    self._cache = data
                    self._cached_at = self.clock()
                    self._last_fail_at = None
                    self._last_fail_note = None
                return data, False, None

            with self._lock:
                self._last_fail_at = self.clock()
                self._last_fail_note = note
                if self._cache is not None:
                    return self._cache, True, note
            return None, True, note


def _as_int(v: Any) -> Optional[int]:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return int(round(v))
    return None


def _allows_stacking(text: Any) -> bool:
    if not isinstance(text, str) or not text.strip():
        return False
    t = text.strip()
    if any(bad in t for bad in ("불가", "제외", "없음", "안됨", "안 됨", "제한", "되지 않", "미적용")):
        return False
    return "중복" in t and ("가능" in t or "허용" in t)


def _is_expired(period: Any, ref_date: str) -> bool:
    if not isinstance(period, dict):
        return False
    until = period.get("until")
    if isinstance(until, str) and len(until.strip()) >= 10:
        return until.strip()[:10] < ref_date
    return False


def _conditional_reason(benefit: dict[str, Any], item_count: int = 1) -> Optional[str]:
    """일시불 즉시 할인과 구독·다품목 미충족·조건부(응모/리뷰/교체/대상인증)·단순 안내를 분리한다."""
    cat = str(benefit.get("category") or "")
    title = str(benefit.get("title") or "")
    if cat == "구독" or "구독" in title:
        return "구독 전용 혜택 (일시불 구매가 미반영)"
    if cat == "다품목·패키지":
        if item_count < 2:
            return "다품목 2개 이상 구매 시 적용"
        if "최대" in title and _as_int(benefit.get("max_amount")) is None:
            return "조합별 차등 할인율 (단짝 번들가 또는 상세 확인 필요)"
    if cat == "사용 보상" or any(kw in title for kw in CONDITIONAL_TITLE_KEYWORDS):
        return "조건부 추가 혜택 (응모·리뷰·교체·대상 인증 필요)"
    cards = benefit.get("cards") or []
    if cards and all(
        isinstance(c, dict)
        and _as_int(c.get("flat_amount")) is None
        and not isinstance(c.get("rate_pct"), (int, float))
        for c in cards
    ):
        return "결제 안내 (무이자 할부)"
    return None


def _index_products(raw_products: Any) -> dict[str, dict[str, Any]]:
    idx: dict[str, dict[str, Any]] = {}
    if isinstance(raw_products, dict):
        for k, v in raw_products.items():
            if isinstance(v, dict):
                idx[normalize_sku(k)] = v
    elif isinstance(raw_products, list):
        for p in raw_products:
            if isinstance(p, dict):
                code = normalize_sku(p.get("model_code") or p.get("sku") or p.get("model"))
                if code:
                    idx[code] = p
    return idx


def _lookup_catalog_price(sku: str, norm: str, catalog_prices: dict[str, int]) -> Optional[int]:
    for k in (sku, norm):
        if k in catalog_prices and catalog_prices[k] is not None:
            return _as_int(catalog_prices[k])
    for k, v in catalog_prices.items():
        if normalize_sku(k) == norm and v is not None:
            return _as_int(v)
    return None


def _find_best_bundle(
    per_model: list[dict[str, Any]],
    bundle_pairs: list[dict[str, Any]],
) -> Optional[dict[str, Any]]:
    if len(per_model) < 2 or not bundle_pairs:
        return None
    idx_by_norm: dict[str, list[int]] = {}
    for i, m in enumerate(per_model):
        idx_by_norm.setdefault(m["normalized_sku"], []).append(i)

    best_by_pair: dict[tuple[str, str], dict[str, Any]] = {}
    for bp in bundle_pairs:
        if not isinstance(bp, dict):
            continue
        m_code = normalize_sku(bp.get("main_model"))
        p_code = normalize_sku(bp.get("partner_model"))
        if not m_code or not p_code or m_code == p_code:
            continue
        if m_code not in idx_by_norm or p_code not in idx_by_norm:
            continue
        m_price = _as_int(bp.get("main_price"))
        p_price = _as_int(bp.get("partner_price"))
        if m_price is None or p_price is None:
            continue
        i_m = idx_by_norm[m_code][0]
        i_p = idx_by_norm[p_code][0]
        bundle_sum = m_price + p_price
        base_m = per_model[i_m]["base_price"]
        base_p = per_model[i_p]["base_price"]
        pair_base = (base_m + base_p) if (base_m is not None and base_p is not None) else None
        if pair_base is not None:
            discount = max(0, pair_base - bundle_sum)
        else:
            # 한쪽 기본가를 모를 때는 기본가가 확인된 품목의 차액만 반영해 할인 과다 차감을 막는다
            discount = (max(0, base_m - m_price) if base_m is not None else 0) + (
                max(0, base_p - p_price) if base_p is not None else 0
            )
        cand = {
            "main_idx": i_m,
            "partner_idx": i_p,
            "main_model": m_code,
            "main_name": bp.get("main_name") or m_code,
            "partner_model": p_code,
            "partner_name": bp.get("partner_name") or p_code,
            "main_price": m_price,
            "partner_price": p_price,
            "bundle_total_price": bundle_sum,
            "bundle_discount": discount,
            "pair_base_price": pair_base,
            "url": safe_http_url(bp.get("url")),
        }
        pair_key = (min(m_code, p_code), max(m_code, p_code))
        prev = best_by_pair.get(pair_key)
        if prev is None or cand["bundle_total_price"] < prev["bundle_total_price"]:
            best_by_pair[pair_key] = cand

    if not best_by_pair:
        return None
    return max(best_by_pair.values(), key=lambda c: (c["bundle_discount"], -c["bundle_total_price"]))


def _find_bundle_suggestions(
    per_model: list[dict[str, Any]],
    bundle_pairs: list[dict[str, Any]],
    lgb_products: dict[str, dict[str, Any]],
    available_skus: Optional[set[str]] = None,
) -> list[dict[str, Any]]:
    if not per_model or not bundle_pairs:
        return []
    placed_norms = {m["normalized_sku"] for m in per_model}
    avail_norms = {normalize_sku(s) for s in (available_skus or set())}
    best_by_pair: dict[tuple[str, str], dict[str, Any]] = {}

    for m in per_model:
        if m.get("in_bundle"):
            continue
        self_norm = m["normalized_sku"]
        for bp in bundle_pairs:
            if not isinstance(bp, dict):
                continue
            m_code = normalize_sku(bp.get("main_model"))
            p_code = normalize_sku(bp.get("partner_model"))
            m_price = _as_int(bp.get("main_price"))
            p_price = _as_int(bp.get("partner_price"))
            if not m_code or not p_code or m_price is None or p_price is None:
                continue

            if m_code == self_norm and p_code not in placed_norms:
                partner_code = p_code
                partner_name = bp.get("partner_name") or p_code
                partner_price = p_price
            elif p_code == self_norm and m_code not in placed_norms:
                partner_code = m_code
                partner_name = bp.get("main_name") or m_code
                partner_price = m_price
            else:
                continue

            bundle_total = m_price + p_price
            discount = (_as_int(bp.get("main_discount")) or 0) + (_as_int(bp.get("partner_discount")) or 0)
            partner_prod = lgb_products.get(partner_code) or {}
            partner_base = _as_int(partner_prod.get("selling_price"))
            if m["base_price"] is not None and partner_base is not None:
                discount = max(discount, max(0, m["base_price"] + partner_base - bundle_total))

            if discount <= 0 or discount <= (m.get("discount_amount") or 0):
                continue

            key = (self_norm, partner_code)
            cand = {
                "for_model": self_norm,
                "partner_model": partner_code,
                "partner_name": partner_name,
                "partner_bundle_price": partner_price,
                "bundle_total_price": bundle_total,
                "bundle_discount": discount,
                "in_catalog": partner_code in avail_norms,
                "url": safe_http_url(bp.get("url")),
            }
            prev = best_by_pair.get(key)
            if prev is None or cand["bundle_total_price"] < prev["bundle_total_price"]:
                best_by_pair[key] = cand

    ranked = sorted(
        best_by_pair.values(),
        key=lambda c: (not c["in_catalog"], -c["bundle_discount"], c["bundle_total_price"]),
    )
    return ranked[:3]


def _eval_card_benefit(
    b: dict[str, Any],
    eligible_spend: int,
    preferred_channel: Optional[str],
    preferred_card_issuer: Optional[str],
) -> tuple[int, Optional[dict[str, Any]]]:
    best_amt = 0
    best_card: Optional[dict[str, Any]] = None
    for card in b.get("cards") or []:
        if not isinstance(card, dict):
            continue
        ch = card.get("channel")
        if preferred_channel and ch and ch != preferred_channel:
            continue
        issuers = card.get("issuers") or []
        norm_pref = normalize_issuer(preferred_card_issuer)
        norm_issuers = {normalize_issuer(x) for x in issuers if x}
        if norm_pref and norm_pref not in norm_issuers:
            continue
        min_spend = _as_int(card.get("min_spend"))
        if min_spend is not None and eligible_spend < min_spend:
            continue
        amt = 0
        rate = card.get("rate_pct")
        flat = _as_int(card.get("flat_amount"))
        if isinstance(rate, (int, float)) and not isinstance(rate, bool) and eligible_spend > 0:
            amt = int(round(eligible_spend * float(rate) / 100.0))
        elif flat is not None:
            amt = flat
        cap = _as_int(card.get("cap"))
        if cap is not None and amt > cap:
            amt = cap
        if amt > best_amt:
            best_amt = amt
            best_card = card
    return best_amt, best_card


def _select_group_benefits(cands: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    """같은 모델군에 대해 중복 허용 그룹 합산 vs 단일 최대 혜택 중 큰 쪽만 선택한다."""
    if not cands:
        return [], [], 0
    stackable_cands = [c for c in cands if c["stackable"]]
    # 카드·결제 혜택은 중복 문구가 있더라도 결제 수단 1건만 적용 가능하다
    stackable_cards = [c for c in stackable_cands if c.get("category") == "카드·결제"]
    if len(stackable_cards) > 1:
        best_stack_card = max(stackable_cards, key=lambda c: c["discount_amount"])
        stackable_cands = [
            c for c in stackable_cands
            if c.get("category") != "카드·결제" or c is best_stack_card
        ]
    stackable_sum = sum(c["discount_amount"] for c in stackable_cands)
    best_single = max(cands, key=lambda c: c["discount_amount"])
    best_single_amt = best_single["discount_amount"]

    if stackable_cands and stackable_sum >= best_single_amt:
        chosen = stackable_cands
        total = stackable_sum
    else:
        chosen = [best_single]
        total = best_single_amt
    chosen_ids = {c["id"] for c in chosen}
    unapplied = [c for c in cands if c["id"] not in chosen_ids]
    return chosen, unapplied, total


def _to_needs_check(c: dict[str, Any], reason: str) -> dict[str, Any]:
    return {
        "id": c.get("id"),
        "title": c.get("title"),
        "category": c.get("category"),
        "discount_amount": c.get("discount_amount"),
        "reason": reason,
        "source_url": safe_http_url(c.get("source_url")),
        "image_read": bool(c.get("image_read")),
    }


def _distribute_discounts(
    chosen: list[dict[str, Any]],
    base_by_idx: dict[int, int],
    initial: Optional[dict[int, int]] = None,
) -> dict[int, int]:
    per_idx = dict(initial or {})
    for c in chosen:
        idxs = c["_indices"]
        if len(idxs) == 1:
            i0 = idxs[0]
            per_idx[i0] = per_idx.get(i0, 0) + c["discount_amount"]
        elif idxs:
            rem = c["discount_amount"]
            sub_base = sum(base_by_idx.get(i, 0) for i in idxs) or 1
            for pos, i0 in enumerate(idxs):
                part = rem if pos == len(idxs) - 1 else int(round(c["discount_amount"] * base_by_idx.get(i0, 0) / sub_base))
                per_idx[i0] = per_idx.get(i0, 0) + part
                rem -= part
    return per_idx


def estimate_benefits(
    skus: list[str],
    snapshot: Optional[dict[str, Any]],
    catalog_prices: Optional[dict[str, int]] = None,
    preferred_channel: Optional[str] = "LGE.COM",
    preferred_card_issuer: Optional[str] = None,
    fallback_used: bool = False,
    error_note: Optional[str] = None,
    available_skus: Optional[set[str]] = None,
    catalog_names: Optional[dict[str, str]] = None,
) -> dict[str, Any]:
    """선택된 모델 목록에 대한 기본가·최대 할인 예상가·적용 혜택·확인 필요·번들 추천을 계산한다."""
    cat_prices = catalog_prices or {}
    cat_names = catalog_names or {}
    snap = snapshot if isinstance(snapshot, dict) else None
    lgb_products = _index_products(snap.get("products")) if snap else {}

    per_model: list[dict[str, Any]] = []
    unknown_price_skus: list[str] = []
    for raw_sku in skus:
        norm = normalize_sku(raw_sku)
        if not norm:
            continue
        lgb_p = lgb_products.get(norm) or {}
        cat_p = _lookup_catalog_price(raw_sku, norm, cat_prices)
        catalog_price = cat_p if cat_p is not None and cat_p > 0 else None
        selling = _as_int(lgb_p.get("selling_price"))
        if selling is not None and selling > 0:
            base_price = selling
            price_source = "lgb_products"
        else:
            base_price = catalog_price
            price_source = "catalog" if base_price is not None else "unknown"
        if base_price is None:
            unknown_price_skus.append(raw_sku)
        price_mismatch = bool(
            price_source == "lgb_products"
            and catalog_price is not None
            and base_price is not None
            and catalog_price != base_price
        )
        per_model.append(
            {
                "sku": raw_sku,
                "normalized_sku": norm,
                "display_name": lgb_p.get("display_name") or cat_names.get(raw_sku) or cat_names.get(norm) or raw_sku,
                "base_price": base_price,
                "catalog_price": catalog_price,
                "price_mismatch": price_mismatch,
                "estimated_price": base_price,
                "discount_amount": 0,
                "price_source": price_source,
                "coupon_amount": _as_int(lgb_p.get("coupon_amount")) or 0,
                "card_name": lgb_p.get("card_name"),
                "card_rate": lgb_p.get("card_rate"),
                "card_discount_amount": _as_int(lgb_p.get("card_discount_amount")),
                "last_benefit_price": _as_int(lgb_p.get("last_benefit_price")),
                "in_bundle": False,
                "source_url": safe_http_url(lgb_p.get("url")),
            }
        )

    base_total = sum(m["base_price"] for m in per_model if m["base_price"] is not None)
    catalog_total = sum(
        m["catalog_price"] if m["catalog_price"] is not None else (m["base_price"] or 0)
        for m in per_model
        if m["catalog_price"] is not None or m["base_price"] is not None
    )

    if snap is None:
        return {
            "available": False,
            "health_status": "unknown",
            "health_notice": None,
            "notice": NOTICE_TEXT,
            "base_total_price": base_total,
            "catalog_total_price": catalog_total,
            "estimated_min_price": base_total,
            "max_discount_amount": 0,
            "unknown_price_skus": unknown_price_skus,
            "bundle_applied": None,
            "bundle_suggestions": [],
            "per_model": per_model,
            "applied_benefits": [],
            "needs_check_benefits": [],
            "fallback_used": True,
            "error_note": error_note or "할인 혜택 정보를 불러올 수 없습니다.",
            "checked_at": None,
        }

    health = snap.get("health") or {}
    health_status = str(health.get("status") or "ok")
    health_notice = "혜택 정보 확인 중" if health_status == "warn" else None
    gen_at = snap.get("generated_at")
    if not fallback_used and isinstance(gen_at, str) and len(gen_at.strip()) >= 10:
        ref_date = gen_at.strip()[:10]
    else:
        ref_date = datetime.now(KST).strftime("%Y-%m-%d")

    raw_bundle = _find_best_bundle(per_model, snap.get("bundle_pairs") or [])

    def _evaluate_benefits_for_indices(
        target_indices: list[int],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int, dict[int, int], list[dict[str, Any]]]:
        if not target_indices:
            return [], [], 0, {}, []
        target_norms = {per_model[i]["normalized_sku"] for i in target_indices}
        coupon_discounts: dict[int, int] = {}
        official_coupons: list[dict[str, Any]] = []
        official_cards: list[dict[str, Any]] = []
        post_coupon_by_idx: dict[int, int] = {}
        raw_base_by_idx: dict[int, int] = {}

        for i in target_indices:
            m = per_model[i]
            bp = m["base_price"] or 0
            raw_base_by_idx[i] = bp
            c_amt = min(m["coupon_amount"], bp) if m["coupon_amount"] > 0 and bp > 0 else 0
            coupon_discounts[i] = c_amt
            post_coupon_by_idx[i] = max(0, bp - c_amt)
            if c_amt > 0:
                official_coupons.append(
                    {
                        "id": f"lge_coupon_{m['normalized_sku']}",
                        "title": f"LGE.COM 상품 쿠폰 ({m['normalized_sku']})",
                        "category": "쿠폰",
                        "discount_amount": c_amt,
                        "rate_pct": None,
                        "period": None,
                        "stacking": "LGE.COM 상품 공식 쿠폰",
                        "stackable": True,
                        "conditions": [],
                        "image_read": False,
                        "source_url": m.get("source_url"),
                        "checked_at": snap.get("generated_at"),
                        "matched_models": [m["normalized_sku"]],
                        "issuers": None,
                        "_indices": [i],
                    }
                )
            p_card_amt = m["card_discount_amount"]
            norm_pref_issuer = normalize_issuer(preferred_card_issuer)
            norm_item_issuer = normalize_issuer(m.get("card_name"))
            if (
                p_card_amt is not None
                and p_card_amt > 0
                and (not preferred_channel or preferred_channel == "LGE.COM")
                and (not norm_pref_issuer or (norm_item_issuer and norm_pref_issuer == norm_item_issuer))
            ):
                issuer_label = norm_item_issuer or "제휴"
                official_cards.append(
                    {
                        "id": f"lge_card_{m['normalized_sku']}",
                        "title": f"LGE.COM 카드 할인 ({issuer_label} {m.get('card_rate')}%)"
                        if m.get("card_rate")
                        else f"LGE.COM 카드 할인 ({issuer_label})",
                        "category": "카드·결제",
                        "discount_amount": p_card_amt,
                        "rate_pct": m.get("card_rate"),
                        "period": None,
                        "stacking": "결제일 할인은 카드 서비스와 중복 지급 불가",
                        "stackable": False,
                        "conditions": [],
                        "image_read": False,
                        "source_url": m.get("source_url"),
                        "checked_at": snap.get("generated_at"),
                        "matched_models": [m["normalized_sku"]],
                        "issuers": [issuer_label] if norm_item_issuer else None,
                        "_indices": [i],
                        "_issuer_key": issuer_label,
                    }
                )

        # 동일 카드사 공식 카드 할인은 복수 상품 합산 후보로 묶어 다품목 비교가 가능하게 한다
        if len(official_cards) > 1:
            by_issuer: dict[str, list[dict[str, Any]]] = {}
            for oc in official_cards:
                by_issuer.setdefault(oc.get("_issuer_key") or "제휴", []).append(oc)
            grouped_official_cards: list[dict[str, Any]] = []
            for issuer_key, group in by_issuer.items():
                if len(group) == 1:
                    grouped_official_cards.append(group[0])
                else:
                    rates = {g.get("rate_pct") for g in group if g.get("rate_pct")}
                    rate_str = f" {next(iter(rates))}%" if len(rates) == 1 else ""
                    grouped_official_cards.append(
                        {
                            "id": f"lge_card_{issuer_key}_{len(group)}",
                            "title": f"LGE.COM 카드 할인 ({issuer_key}{rate_str})",
                            "category": "카드·결제",
                            "discount_amount": sum(g["discount_amount"] for g in group),
                            "rate_pct": next(iter(rates)) if len(rates) == 1 else None,
                            "period": None,
                            "stacking": "결제일 할인은 카드 서비스와 중복 지급 불가",
                            "stackable": False,
                            "conditions": [],
                            "image_read": False,
                            "source_url": next((g.get("source_url") for g in group if g.get("source_url")), None),
                            "checked_at": snap.get("generated_at"),
                            "matched_models": [mm for g in group for mm in g["matched_models"]],
                            "issuers": [issuer_key] if issuer_key != "제휴" else None,
                            "_indices": [idx for g in group for idx in g["_indices"]],
                        }
                    )
            official_cards = grouped_official_cards
        for oc in official_cards:
            oc.pop("_issuer_key", None)

        local_needs: list[dict[str, Any]] = []
        benefit_cands: list[dict[str, Any]] = []
        distinct_count = len({m["normalized_sku"] for m in per_model})
        for b in snap.get("benefits") or []:
            if not isinstance(b, dict):
                continue
            if _is_expired(b.get("period"), ref_date):
                continue
            channels = b.get("channels") or []
            if preferred_channel and channels and preferred_channel not in channels:
                continue

            matched_sources: list[dict[str, Any]] = []
            matched_models: set[str] = set()
            for src in b.get("sources") or []:
                if not isinstance(src, dict):
                    continue
                src_models = {normalize_sku(m) for m in (src.get("models") or [])}
                hit = target_norms & src_models
                if hit:
                    matched_sources.append(src)
                    matched_models |= hit
            if not matched_models:
                continue

            primary_url = safe_http_url(matched_sources[0].get("url")) if matched_sources else None
            image_read = bool(b.get("image_read"))

            brs = [r for r in (b.get("bundle_rules") or []) if isinstance(r, dict) and _as_int(r.get("min_items")) is not None]
            if brs:
                req_min = min(_as_int(r.get("min_items")) for r in brs if _as_int(r.get("min_items")) is not None)
                if distinct_count < req_min:
                    local_needs.append(
                        {
                            "id": b.get("id"),
                            "title": b.get("title"),
                            "category": b.get("category"),
                            "discount_amount": _as_int(b.get("max_amount")),
                            "reason": f"다품목 {req_min}개 이상 구매 시 적용",
                            "source_url": primary_url,
                            "image_read": image_read,
                        }
                    )
                    continue

            cond_reason = _conditional_reason(b, distinct_count)
            if cond_reason:
                local_needs.append(
                    {
                        "id": b.get("id"),
                        "title": b.get("title"),
                        "category": b.get("category"),
                        "discount_amount": _as_int(b.get("max_amount")),
                        "reason": cond_reason,
                        "source_url": primary_url,
                        "image_read": image_read,
                    }
                )
                continue

            matched_idxs = [i for i in target_indices if per_model[i]["normalized_sku"] in matched_models]
            eligible_post_coupon = sum(post_coupon_by_idx[i] for i in matched_idxs)

            if b.get("cards"):
                card_eligible_idxs = [i for i in matched_idxs if per_model[i]["card_discount_amount"] != 0]
                if not card_eligible_idxs:
                    local_needs.append(
                        {
                            "id": b.get("id"),
                            "title": b.get("title"),
                            "category": b.get("category"),
                            "discount_amount": None,
                            "reason": "카드 할인 제외 대상 모델",
                            "source_url": primary_url,
                            "image_read": image_read,
                        }
                    )
                    continue
                matched_idxs = card_eligible_idxs
                eligible_post_coupon = sum(post_coupon_by_idx[i] for i in matched_idxs)
                amt, matched_card = _eval_card_benefit(b, eligible_post_coupon, preferred_channel, preferred_card_issuer)
                if amt <= 0:
                    continue
                rate_pct = matched_card.get("rate_pct") if matched_card else b.get("max_rate_pct")
            else:
                matched_card = None
                max_amt = _as_int(b.get("max_amount"))
                max_pct = b.get("max_rate_pct")
                if max_amt is not None and max_amt > 0:
                    amt = max_amt
                elif isinstance(max_pct, (int, float)) and not isinstance(max_pct, bool) and eligible_post_coupon > 0:
                    amt = int(round(eligible_post_coupon * float(max_pct) / 100.0))
                else:
                    local_needs.append(
                        {
                            "id": b.get("id"),
                            "title": b.get("title"),
                            "category": b.get("category"),
                            "discount_amount": None,
                            "reason": "혜택 금액 확인 필요",
                            "source_url": primary_url,
                            "image_read": image_read,
                        }
                    )
                    continue
                rate_pct = max_pct

            benefit_cands.append(
                {
                    "id": b.get("id"),
                    "title": b.get("title"),
                    "category": b.get("category"),
                    "discount_amount": amt,
                    "rate_pct": rate_pct,
                    "period": b.get("period"),
                    "stacking": b.get("stacking"),
                    "stackable": _allows_stacking(b.get("stacking")),
                    "conditions": b.get("conditions") or [],
                    "image_read": image_read,
                    "source_url": primary_url,
                    "checked_at": b.get("checked_at"),
                    "matched_models": sorted(matched_models),
                    "issuers": matched_card.get("issuers") if matched_card else None,
                    "_indices": matched_idxs,
                }
            )

        all_cands_without_coupon = benefit_cands + official_cards
        chosen_only, unapp_only, sum_only = _select_group_benefits(all_cands_without_coupon)
        if official_coupons:
            card_cands = [c for c in benefit_cands if c.get("category") == "카드·결제"]
            if len(target_indices) == 1 and official_cards:
                oc = official_cards[0]
                oc_rate = oc.get("rate_pct") or 0
                higher_card = [
                    c for c in card_cands
                    if (c.get("rate_pct") or 0) > oc_rate or c["discount_amount"] > oc["discount_amount"] + 1000
                ]
                card_or_official = higher_card if higher_card else official_cards
            else:
                card_or_official = card_cands + official_cards
            chosen_card, _, card_sum = _select_group_benefits(card_or_official)
            coupon_sum = sum(c["discount_amount"] for c in official_coupons)
            # 공식 상품 쿠폰이 없는 모델에 붙은 비-카드 혜택은 '카드와 중복 가능'할 때만 합산한다 (미확인 중복 가산 금지)
            non_coupon_stackable_extra = [
                c for c in benefit_cands
                if c.get("category") != "카드·결제"
                and c["stackable"]
                and not any(coupon_discounts.get(i, 0) > 0 for i in c["_indices"])
            ]
            chosen_extra, _, extra_sum = _select_group_benefits(non_coupon_stackable_extra)
            # 카드가 비-중복이면 stackable 추가 혜택과도 합산하지 않음 (카드 vs 추가 혜택 중 큰 쪽)
            if chosen_card and any(not c.get("stackable") for c in chosen_card) and extra_sum > 0:
                if card_sum >= extra_sum:
                    chosen_extra, extra_sum = [], 0
                else:
                    chosen_card, card_sum = [], 0
            with_coupon_total = coupon_sum + card_sum + extra_sum

            if with_coupon_total >= sum_only:
                chosen_all = official_coupons + chosen_card + chosen_extra
                chosen_ids = {c["id"] for c in chosen_all}
                unapplied_all = [c for c in benefit_cands if c["id"] not in chosen_ids]
                per_idx = _distribute_discounts(chosen_card + chosen_extra, post_coupon_by_idx, coupon_discounts)
                return chosen_all, unapplied_all, with_coupon_total, per_idx, local_needs

        per_idx = _distribute_discounts(chosen_only, raw_base_by_idx)
        return chosen_only, [c for c in unapp_only if not str(c.get("id", "")).startswith("lge_card_")], sum_only, per_idx, local_needs

    all_indices = list(range(len(per_model)))
    bundle_applied: Optional[dict[str, Any]] = None
    applied_raw: list[dict[str, Any]] = []
    unapplied_raw: list[dict[str, Any]] = []
    needs_check: list[dict[str, Any]] = []
    total_discount = 0
    per_idx_discount: dict[int, int] = {}

    if raw_bundle:
        b_idxs = {raw_bundle["main_idx"], raw_bundle["partner_idx"]}
        rest_idxs = [i for i in all_indices if i not in b_idxs]
        rest_chosen, rest_unapp, rest_disc, rest_per_idx, rest_needs = _evaluate_benefits_for_indices(rest_idxs)
        bundle_plus_rest = raw_bundle["bundle_discount"] + rest_disc

        all_chosen, all_unapp, all_disc, all_per_idx, all_needs = _evaluate_benefits_for_indices(all_indices)

        if bundle_plus_rest >= all_disc:
            i_m, i_p = raw_bundle["main_idx"], raw_bundle["partner_idx"]
            per_model[i_m]["in_bundle"] = True
            per_model[i_p]["in_bundle"] = True
            per_model[i_m]["estimated_price"] = raw_bundle["main_price"]
            per_model[i_p]["estimated_price"] = raw_bundle["partner_price"]
            per_model[i_m]["discount_amount"] = max(0, (per_model[i_m]["base_price"] or 0) - raw_bundle["main_price"])
            per_model[i_p]["discount_amount"] = max(0, (per_model[i_p]["base_price"] or 0) - raw_bundle["partner_price"])
            bundle_applied = {k: v for k, v in raw_bundle.items() if k not in ("main_idx", "partner_idx")}
            applied_raw = rest_chosen
            unapplied_raw = rest_unapp
            needs_check.extend(rest_needs)
            needs_check.extend(all_needs)
            total_discount = bundle_plus_rest
            per_idx_discount = rest_per_idx

            if any(per_model[i]["coupon_amount"] > 0 for i in b_idxs):
                needs_check.append(
                    {
                        "id": "bundle_coupon_recheck",
                        "title": "번들 적용 상품 쿠폰",
                        "category": "쿠폰",
                        "discount_amount": None,
                        "reason": "번들가 적용 시 쿠폰 재계산 필요",
                        "source_url": bundle_applied.get("url"),
                        "image_read": False,
                    }
                )
        else:
            applied_raw = all_chosen
            unapplied_raw = all_unapp
            needs_check.extend(all_needs)
            total_discount = all_disc
            per_idx_discount = all_per_idx
    else:
        applied_raw, unapplied_raw, total_discount, per_idx_discount, local_needs = _evaluate_benefits_for_indices(all_indices)
        needs_check.extend(local_needs)

    for i, disc in per_idx_discount.items():
        if not per_model[i]["in_bundle"] and per_model[i]["base_price"] is not None:
            applied_d = min(per_model[i]["base_price"], disc)
            per_model[i]["discount_amount"] = applied_d
            per_model[i]["estimated_price"] = max(0, per_model[i]["base_price"] - applied_d)

    applied_benefits = [
        {k: v for k, v in c.items() if k not in ("stackable", "_indices")}
        for c in applied_raw
    ]
    deduped_needs: list[dict[str, Any]] = []
    seen_need_keys: set[tuple[Any, Any]] = set()
    for item in [*needs_check, *(_to_needs_check(c, "중복 적용 여부 확인 필요") for c in unapplied_raw)]:
        key = (item.get("id"), item.get("reason"))
        if key not in seen_need_keys:
            seen_need_keys.add(key)
            deduped_needs.append(item)
    needs_check = deduped_needs

    max_discount = min(base_total, total_discount) if base_total > 0 else 0
    estimated_min = max(0, base_total - max_discount)
    bundle_suggestions = _find_bundle_suggestions(per_model, snap.get("bundle_pairs") or [], lgb_products, available_skus)

    return {
        "available": True,
        "health_status": health_status,
        "health_notice": health_notice,
        "notice": NOTICE_TEXT,
        "base_total_price": base_total,
        "catalog_total_price": catalog_total,
        "estimated_min_price": estimated_min,
        "max_discount_amount": max_discount,
        "unknown_price_skus": unknown_price_skus,
        "bundle_applied": bundle_applied,
        "bundle_suggestions": bundle_suggestions,
        "per_model": per_model,
        "applied_benefits": applied_benefits,
        "needs_check_benefits": needs_check,
        "fallback_used": fallback_used,
        "error_note": error_note,
        "checked_at": snap.get("generated_at") or health.get("checked_at"),
    }
