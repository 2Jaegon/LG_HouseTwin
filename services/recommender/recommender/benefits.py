"""LG_benefits(Google Sheets / n8n) 할인 혜택 연동 및 규칙 기반 최대 할인 계산기.

LLM 추측 없이 검증 통과 혜택(`schema_version 2`)과 카탈로그 가격만을 바탕으로
안전한 최대 할인 예상가와 `'확인 필요'`(조건부·구독·중복 미확인) 목록을 계산한다.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import io
import json
import logging
import math
import os
import posixpath
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Optional
import xml.etree.ElementTree as ET
import zipfile
import zlib

logger = logging.getLogger(__name__)

NOTICE_TEXT = "결제 시점의 LGE.COM·카드사 안내가 우선합니다."
MAX_RESPONSE_BYTES = 10_000_000
MAX_XLSX_XML_BYTES = 30_000_000
MAX_XLSX_TOTAL_BYTES = 50_000_000
MAX_XLSX_MEMBERS = 100
MAX_XLSX_SHEETS = 32
MAX_XLSX_COLS = 256
MAX_XLSX_ROWS = 50_000
MAX_DFS_STEPS = 50_000
MAX_NUM_ABS = 1_000_000_000_000
KST = timezone(timedelta(hours=9))
_VALID_SHEET_ID_RE = re.compile(r"^[A-Za-z0-9_-]{10,120}$")
_KST_DISPLAY_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2}:\d{2})\s*KST$", re.IGNORECASE)
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_XLSX_COL_REF_RE = re.compile(r"^([A-Z]{1,3})(\d+)$")
_SKU_TOKEN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{1,39}$")
_ALLOWED_SHEETS_HOST_RE = re.compile(
    r"^(?:docs\.google\.com|docs\.googleusercontent\.com|doc-[a-z0-9-]+(?:-sheets)?\.googleusercontent\.com)$"
)
_XLSX_NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_XLSX_NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_UNSET = object()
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
_ISSUER_PATTERNS: tuple[tuple[str, str], ...] = (
    ("신한", "신한"),
    ("삼성", "삼성"),
    ("현대", "현대"),
    ("KB국민", "KB국민"),
    ("KB", "KB국민"),
    ("국민", "KB국민"),
    ("롯데", "롯데"),
    ("로카", "롯데"),
    ("하나", "하나"),
    ("우리", "우리"),
    ("NH농협", "NH농협"),
    ("NH", "NH농협"),
    ("농협", "NH농협"),
    ("비씨", "BC"),
    ("BC", "BC"),
    ("네이버페이", "네이버페이"),
    ("네이버", "네이버페이"),
    ("N페이", "네이버페이"),
    ("카카오페이", "카카오페이"),
    ("카카오", "카카오페이"),
    ("토스페이", "토스페이"),
    ("토스", "토스페이"),
)
# 자유 제목/카드명에서 복수 발급사를 뽑을 때는 일반 한국어('우리', '하나', '국민') 오탐을 막기 위해 명시적 카드사 표기만 허용한다
_ISSUER_TEXT_PATTERNS: tuple[tuple[str, str], ...] = (
    ("신한", "신한"),
    ("삼성", "삼성"),
    ("현대", "현대"),
    ("KB국민", "KB국민"),
    ("국민카드", "KB국민"),
    ("KB카드", "KB국민"),
    ("롯데", "롯데"),
    ("로카", "롯데"),
    ("하나카드", "하나"),
    ("하나PAY", "하나"),
    ("하나페이", "하나"),
    ("우리카드", "우리"),
    ("NH농협", "NH농협"),
    ("농협카드", "NH농협"),
    ("비씨", "BC"),
    ("BC", "BC"),
    ("네이버페이", "네이버페이"),
    ("N페이", "네이버페이"),
    ("카카오페이", "카카오페이"),
    ("토스페이", "토스페이"),
)
NO_CARD_ISSUERS = {"NONE", "__NONE__", "없음", "미적용"}
EASY_PAY_ISSUERS = {"네이버페이", "카카오페이", "토스페이", "페이코"}
AFFILIATE_CARD_KEYWORDS = (
    "플러스 서비스",
    "TRIP TO 로카",
    "로카",
    "LGE.COM 신한",
    "구독엔로카",
    "현대카드M",
    "현대카드 M",
    "제휴카드",
    "특별 캐시백",
    "스페셜 캐시백",
)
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
    "퀴즈",
    "QUIZ",
)
ALL_PRODUCT_TOKENS = {"전 제품", "ALL"}
LGB_CODE_TO_KO = {
    "REFRIGERATOR": "냉장고",
    "KIMCHI_REFRIGERATOR": "김치냉장고",
    "WASHER": "세탁기",
    "DRYER": "건조기",
    "STYLER": "스타일러",
    "SHOE_CARE": "슈케어",
    "DISHWASHER": "식기세척기",
    "COOKING": "조리가전",
    "WATER_PURIFIER": "정수기",
    "AIR_CONDITIONER": "에어컨",
    "AIR_PURIFIER": "공기청정기",
    "DEHUMIDIFIER": "제습기",
    "VACUUM": "청소기",
    "TV": "TV",
    "AUDIO": "오디오",
    "PC_MONITOR": "PC·모니터",
    "PROJECTOR": "프로젝터",
    "BEAUTY": "뷰티",
    "MASSAGE": "안마의자",
    "PLANT": "식물재배기",
    "FURNITURE": "가구",
}
CATALOG_TO_LGB_PRODUCTS: dict[str, tuple[str, ...]] = {
    "refrigerator": ("냉장고", "REFRIGERATOR"),
    "freezer": ("냉장고", "REFRIGERATOR"),
    "wine_cellar": ("냉장고", "REFRIGERATOR"),
    "kimchi_refrigerator": ("김치냉장고", "KIMCHI_REFRIGERATOR"),
    "washer": ("세탁기", "WASHER"),
    "wash_tower": ("세탁기", "건조기", "WASHER", "DRYER"),
    "washer_dryer": ("세탁기", "건조기", "WASHER", "DRYER"),
    "dryer": ("건조기", "DRYER"),
    "styler": ("스타일러", "STYLER"),
    "shoe_care": ("슈케어", "SHOE_CARE"),
    "dishwasher": ("식기세척기", "DISHWASHER"),
    "cooktop": ("조리가전", "COOKING"),
    "microwave": ("조리가전", "COOKING"),
    "oven": ("조리가전", "COOKING"),
    "water_purifier": ("정수기", "WATER_PURIFIER"),
    "air_conditioner": ("에어컨", "AIR_CONDITIONER"),
    "air_purifier": ("공기청정기", "AIR_PURIFIER"),
    "humidifier": ("공기청정기", "AIR_PURIFIER"),
    "dehumidifier": ("제습기", "DEHUMIDIFIER"),
    "vacuum": ("청소기", "VACUUM"),
    "tv": ("TV",),
    "portable_tv": ("TV",),
    "massage_chair": ("안마의자", "MASSAGE"),
    "plant_grower": ("식물재배기", "PLANT"),
}


def normalize_sku(sku: str | None) -> str:
    """전체 모델 코드(예: DUE6BGE.AKOR)를 LG_benefits 기준 기본 코드(DUE6BGE)로 정규화한다."""
    s = str(sku or "").strip()
    if not s:
        return ""
    return s.split(".", 1)[0].strip().upper()


def safe_http_url(url: Any) -> Optional[str]:
    """외부 URL은 http/https 스킴, 유효 호스트가 있고 인증정보·제어문자가 없는 경우만 허용한다."""
    if not isinstance(url, str):
        return None
    s = url.strip()
    if not s or any(ch in s for ch in ("\r", "\n", "\t", "\\")) or any(ch.isspace() for ch in s):
        return None
    try:
        parsed = urllib.parse.urlparse(s)
        _ = parsed.port
    except ValueError:
        return None
    if (
        parsed.scheme.lower() in ("http", "https")
        and parsed.hostname
        and parsed.username is None
        and parsed.password is None
    ):
        return s
    return None


def _is_allowed_sheets_url(url: Any) -> bool:
    """Google Sheets 다운로드 및 허용된 Googleusercontent 리다이렉트 호스트만 허용한다."""
    s = safe_http_url(url)
    if not s:
        return False
    try:
        parsed = urllib.parse.urlparse(s)
        port = parsed.port
    except ValueError:
        return False
    host = (parsed.hostname or "").lower()
    return (
        parsed.scheme.lower() == "https"
        and port in (None, 443)
        and bool(_ALLOWED_SHEETS_HOST_RE.match(host))
    )


def normalize_issuer(name: Any) -> str:
    """카드·간편결제사 표기 변형('신한카드', 'LGE.COM 신한카드', '하나Pay카드' 등)을 정규화한다."""
    s = str(name or "").strip()
    if not s:
        return ""
    if s.endswith("카드") and len(s) > 2:
        s = s[:-2].strip()
    direct = _ISSUER_ALIASES.get(s) or _ISSUER_ALIASES.get(s.upper())
    if direct:
        return direct
    up = s.upper()
    for pat, canon in _ISSUER_PATTERNS:
        if pat.upper() in up:
            return canon
    return s


def _extract_all_issuers(text: Any) -> list[str]:
    """'카카오페이 X 비씨카드' 같은 복합 표기에서 포함된 모든 명시적 카드·결제사를 추출한다."""
    s = str(text or "").strip()
    if not s:
        return []
    up = s.upper()
    out: list[str] = []
    for pat, canon in _ISSUER_TEXT_PATTERNS:
        if pat.upper() in up and canon not in out:
            out.append(canon)
    return out


def _issuers_from_card(card: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for raw in [*(card.get("issuers") or []), card.get("card")]:
        n = normalize_issuer(raw)
        if n and n not in out:
            out.append(n)
    for n in _extract_all_issuers(card.get("card_name")):
        if n not in out:
            out.append(n)
    return out


def _is_affiliate_card_offer(title: Any, card: Optional[dict[str, Any]] = None) -> bool:
    """특정 제휴카드 발급·서비스 가입·전월실적 등이 필요한 특가 카드 혜택을 구분한다."""
    if isinstance(card, dict):
        kind = str(card.get("kind") or "").strip()
        if kind == "제휴카드" or card.get("new_customer_only") is True:
            return True
        prev_spend = _as_int(card.get("prev_month_spend"))
        if prev_spend is not None and prev_spend > 0:
            return True
        cn = str(card.get("card_name") or card.get("card") or "").upper()
        if any(kw.upper() in cn for kw in AFFILIATE_CARD_KEYWORDS):
            return True
    t = str(title or "").upper()
    return any(kw.upper() in t for kw in AFFILIATE_CARD_KEYWORDS)


def _is_multi_item_benefit(benefit: dict[str, Any]) -> bool:
    """구독 전용을 제외한 다품목·패키지·번들 할인 혜택 여부를 판별한다."""
    cat = str(benefit.get("category") or "")
    title = _sanitize_title(benefit.get("title"))
    if cat == "구독" or "구독" in title:
        return False
    return bool(
        cat == "다품목·패키지"
        or "다품목" in title
        or "단짝 가전" in title
        or "번들 할인" in title
        or benefit.get("bundle_rules")
    )


def _primary_ko_group(labels: set[str]) -> Optional[str]:
    ko = sorted(
        {
            _to_ko_product_label(t)
            for t in labels
            if t and t not in ALL_PRODUCT_TOKENS and not t.isascii()
        }
    )
    if not ko:
        ko = sorted(
            {
                _to_ko_product_label(t)
                for t in labels
                if t and t not in ALL_PRODUCT_TOKENS and _to_ko_product_label(t) != t
            }
        )
    return ko[0] if ko else None


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201
        raise urllib.error.HTTPError(req.full_url, code, f"Redirect blocked: {msg}", headers, fp)


_NO_REDIRECT_OPENER = urllib.request.build_opener(_NoRedirectHandler())


class _GoogleSheetsRedirectHandler(urllib.request.HTTPRedirectHandler):
    """구글 스프레드시트 내보내기 리다이렉트만 허용하고 로그인·외부 호스트 전환은 차단한다."""

    max_redirections = 4
    max_repeats = 2

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201
        if not _is_allowed_sheets_url(newurl):
            bad_host = urllib.parse.urlparse(str(newurl or "")).hostname or "-"
            logger.warning("Blocked Google Sheets redirect to host=%s", bad_host)
            raise urllib.error.HTTPError(
                req.full_url,
                403,
                "구글 스프레드시트 공개 권한 필요 ('링크가 있는 모든 사용자: 뷰어')",
                headers,
                fp,
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_SHEETS_OPENER = urllib.request.build_opener(_GoogleSheetsRedirectHandler())


def _default_fetcher(url: str, headers: dict[str, str], timeout: float) -> str:
    if safe_http_url(url) is None:
        raise ValueError("허용되지 않은 URL 스킴입니다.")
    req = urllib.request.Request(url, headers=headers)
    with _NO_REDIRECT_OPENER.open(req, timeout=timeout) as resp:  # noqa: S310
        return resp.read(MAX_RESPONSE_BYTES).decode("utf-8")


def _default_sheets_fetcher(url: str, timeout: float) -> bytes:
    if not _is_allowed_sheets_url(url):
        raise ValueError("허용되지 않은 Google Sheets URL입니다.")
    req = urllib.request.Request(url, headers={"User-Agent": "LG-HouseTwin/1.0"})
    with _SHEETS_OPENER.open(req, timeout=timeout) as resp:  # noqa: S310
        raw = resp.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("스프레드시트 응답 크기가 허용 한도를 초과했습니다.")
        return raw


def _xlsx_col_index(cell_ref: str) -> Optional[int]:
    m = _XLSX_COL_REF_RE.match(cell_ref.strip())
    if not m:
        return None
    idx = 0
    for ch in m.group(1):
        idx = idx * 26 + (ord(ch) - 64)
    ci = idx - 1
    if ci < 0 or ci >= MAX_XLSX_COLS:
        return None
    return ci


def _read_xml_bounded(zf: zipfile.ZipFile, member: str, total_read: list[int]) -> ET.Element:
    info = zf.getinfo(member)
    if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        raise ValueError("지원되지 않는 ZIP 압축 방식입니다.")
    if info.file_size > MAX_XLSX_XML_BYTES:
        raise ValueError("XLSX XML 크기가 허용 한도를 초과했습니다.")
    chunks: list[bytes] = []
    size = 0
    with zf.open(info) as fp:
        while True:
            chunk = fp.read(65536)
            if not chunk:
                break
            size += len(chunk)
            total_read[0] += len(chunk)
            if size > MAX_XLSX_XML_BYTES or total_read[0] > MAX_XLSX_TOTAL_BYTES:
                raise ValueError("XLSX 압축 해제 크기가 허용 한도를 초과했습니다.")
            chunks.append(chunk)
    data = b"".join(chunks)
    head = data[:4096].upper()
    if b"<!DOCTYPE" in head or b"<!ENTITY" in head:
        raise ValueError("XLSX XML DTD 선언은 허용되지 않습니다.")
    return ET.fromstring(data)


def parse_xlsx_sheets(raw: bytes) -> dict[str, list[list[str]]]:
    """Google Sheets `export?format=xlsx` 바이트를 외부 라이브러리 없이 탭별 2차원 문자열 배열로 파싱한다."""
    ns = {"m": _XLSX_NS_MAIN}
    t_tag = f"{{{_XLSX_NS_MAIN}}}t"
    r_tag = f"{{{_XLSX_NS_MAIN}}}r"
    r_id_attr = f"{{{_XLSX_NS_REL}}}id"
    out: dict[str, list[list[str]]] = {}

    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        infos = zf.infolist()
        if len(infos) > MAX_XLSX_MEMBERS:
            raise ValueError("XLSX 내부 파일 수가 허용 한도를 초과했습니다.")
        names_set = {i.filename for i in infos}
        total_read = [0]

        sst: list[str] = []
        if "xl/sharedStrings.xml" in names_set:
            sst_root = _read_xml_bounded(zf, "xl/sharedStrings.xml", total_read)
            for si in sst_root.findall("m:si", ns):
                parts: list[str] = []
                for child in si:
                    if child.tag == t_tag:
                        parts.append(child.text or "")
                    elif child.tag == r_tag:
                        t_el = child.find("m:t", ns)
                        if t_el is not None and t_el.text:
                            parts.append(t_el.text)
                sst.append("".join(parts))

        rel_root = _read_xml_bounded(zf, "xl/_rels/workbook.xml.rels", total_read)
        rels: dict[str, str] = {}
        for rel in rel_root:
            if rel.attrib.get("TargetMode", "") == "External":
                continue
            rel_type = rel.attrib.get("Type", "")
            if rel_type and not rel_type.endswith("/worksheet"):
                continue
            rid = rel.attrib.get("Id")
            target = rel.attrib.get("Target", "")
            if rid and target:
                rels[rid] = target

        wb_root = _read_xml_bounded(zf, "xl/workbook.xml", total_read)
        seen_targets: set[str] = set()
        sheet_count = 0
        for sh in wb_root.findall(".//m:sheet", ns):
            sheet_count += 1
            if sheet_count > MAX_XLSX_SHEETS:
                break
            name = sh.attrib.get("name", "")
            rid = sh.attrib.get(r_id_attr, "")
            raw_target = rels.get(rid, "").strip()
            if not name or not raw_target or "\\" in raw_target:
                continue
            joined = posixpath.normpath(
                raw_target.lstrip("/") if raw_target.startswith("/xl/") else posixpath.join("xl", raw_target.lstrip("/"))
            )
            if not joined.startswith("xl/") or ".." in joined.split("/"):
                continue
            if joined not in names_set or joined in seen_targets:
                continue
            seen_targets.add(joined)

            s_root = _read_xml_bounded(zf, joined, total_read)
            rows: list[list[str]] = []
            for row_el in s_root.findall(".//m:sheetData/m:row", ns):
                if len(rows) >= MAX_XLSX_ROWS:
                    break
                row: list[str] = []
                next_col = 0
                for cell in row_el.findall("m:c", ns):
                    ref = cell.attrib.get("r", "")
                    if ref:
                        ci = _xlsx_col_index(ref)
                        if ci is None:
                            continue
                    else:
                        if next_col >= MAX_XLSX_COLS:
                            continue
                        ci = next_col
                    next_col = ci + 1
                    if ci >= len(row):
                        row.extend([""] * (ci + 1 - len(row)))
                    ctype = cell.attrib.get("t", "")
                    v_el = cell.find("m:v", ns)
                    if ctype == "e":
                        val = ""
                    elif ctype == "s" and v_el is not None and v_el.text is not None:
                        try:
                            s_idx = int(v_el.text)
                            val = sst[s_idx] if 0 <= s_idx < len(sst) else ""
                        except ValueError:
                            val = ""
                    elif ctype == "inlineStr":
                        val = "".join(el.text or "" for el in cell.iter(t_tag))
                    elif ctype == "b" and v_el is not None and v_el.text is not None:
                        val = "TRUE" if v_el.text == "1" else "FALSE"
                    elif v_el is not None and v_el.text is not None:
                        val = v_el.text
                    else:
                        val = ""
                    row[ci] = val
                rows.append(row)
            out[name] = rows
    return out


def _sheet_rows_as_dicts(rows: list[list[str]]) -> list[dict[str, str]]:
    if not rows:
        return []
    headers = [" ".join(str(h).lstrip("\ufeff").split()) for h in rows[0]]
    out: list[dict[str, str]] = []
    for raw_row in rows[1:]:
        if not any(str(c).strip() for c in raw_row):
            continue
        item: dict[str, str] = {}
        for idx, hdr in enumerate(headers):
            if not hdr or hdr in item:
                continue
            item[hdr] = str(raw_row[idx]).strip() if idx < len(raw_row) else ""
        out.append(item)
    return out


def _parse_sheet_num(v: Any) -> Optional[float | int]:
    s = str(v if v is not None else "").strip().replace(",", "")
    if not s:
        return None
    try:
        f = float(s)
    except ValueError:
        return None
    if not math.isfinite(f) or abs(f) > MAX_NUM_ABS:
        return None
    if f.is_integer():
        return int(f)
    return round(f, 4)


def _parse_sheet_int(v: Any) -> Optional[int]:
    n = _parse_sheet_num(v)
    return int(round(n)) if n is not None else None


def _parse_sheet_nonneg_int(v: Any) -> Optional[int]:
    n = _parse_sheet_int(v)
    return n if (n is not None and n >= 0) else None


def _parse_sheet_rate(v: Any) -> Optional[float | int]:
    n = _parse_sheet_num(v)
    if n is None or float(n) <= 0 or float(n) > 100:
        return None
    return n


def _parse_sheet_date(v: Any) -> Optional[str]:
    s = str(v if v is not None else "").strip()
    if not s or s == "상시":
        return None
    if len(s) >= 10 and _ISO_DATE_RE.match(s[:10]):
        try:
            return date.fromisoformat(s[:10]).isoformat()
        except ValueError:
            return None
    n = _parse_sheet_num(s)
    if n is not None and 30000 <= float(n) <= 70000:
        return (date(1899, 12, 30) + timedelta(days=int(math.floor(float(n))))).isoformat()
    return None


def _parse_sheet_kst_iso(v: Any) -> Optional[str]:
    s = str(v if v is not None else "").strip()
    if not s:
        return None
    m = _KST_DISPLAY_RE.match(s)
    if m:
        try:
            date.fromisoformat(m.group(1))
            return f"{m.group(1)}T{m.group(2)}+09:00"
        except ValueError:
            return None
    if len(s) >= 10 and _ISO_DATE_RE.match(s[:10]):
        try:
            date.fromisoformat(s[:10])
            return s
        except ValueError:
            return None
    n = _parse_sheet_num(s)
    if n is not None and 30000 <= float(n) <= 70000:
        dt = datetime(1899, 12, 30, tzinfo=KST) + timedelta(days=float(n))
        return dt.replace(microsecond=0).isoformat()
    return None


def build_snapshot_from_sheets(sheets: dict[str, list[list[str]]]) -> dict[str, Any]:
    """정규화된 LG_benefit 시트 탭 데이터를 recommender가 사용하는 `schema_version 2` 스냅샷으로 조립한다."""
    if not isinstance(sheets, dict) or "혜택_마스터" not in sheets or "상품_카탈로그" not in sheets:
        raise ValueError("LG_benefit 시트 필수 탭(혜택_마스터/상품_카탈로그)이 없습니다.")

    # 1) 요약_현황
    summary_map: dict[str, str] = {}
    for row in _sheet_rows_as_dicts(sheets.get("요약_현황") or []):
        k = row.get("항목", "")
        if k:
            summary_map[k] = row.get("값", "")
    generated_at = _parse_sheet_kst_iso(summary_map.get("기준시각(KST)"))
    health_status = (summary_map.get("수집상태") or "ok").strip() or "ok"

    # 2) 상품_카탈로그
    products_by_code: dict[str, dict[str, Any]] = {}
    for row in _sheet_rows_as_dicts(sheets.get("상품_카탈로그") or []):
        norm = normalize_sku(row.get("모델코드"))
        if not norm:
            continue
        combo_flag = row.get("다품목대상", "").strip().upper() == "Y"
        products_by_code[norm] = {
            "model_code": norm,
            "display_name": row.get("제품명") or norm,
            "product": row.get("가전분류") or None,
            "sub_category": row.get("세부분류") or None,
            "selling_price": _parse_sheet_nonneg_int(row.get("판매가")),
            "coupon_amount": _parse_sheet_nonneg_int(row.get("쿠폰할인")),
            "card_name": row.get("카드사") or None,
            "card_rate": _parse_sheet_rate(row.get("카드할인율(%)")),
            "card_discount_amount": _parse_sheet_nonneg_int(row.get("카드할인액")),
            "bundle_discount_amount": _parse_sheet_nonneg_int(row.get("번들할인")),
            "last_benefit_price": _parse_sheet_nonneg_int(row.get("최대혜택가")),
            "model_status": row.get("상태") or None,
            "url": safe_http_url(row.get("출처_URL")),
            "flags": {"combo": True} if combo_flag else {},
        }

    # 3) 모델_결제혜택 -> product.payment_benefits.rows
    pb_by_code: dict[str, dict[str, Any]] = {}
    for row in _sheet_rows_as_dicts(sheets.get("모델_결제혜택") or []):
        norm = normalize_sku(row.get("모델코드"))
        if not norm:
            continue
        row_url = safe_http_url(row.get("출처_URL"))
        row_seen = _parse_sheet_kst_iso(row.get("확인시각"))
        entry = pb_by_code.setdefault(
            norm,
            {
                "display_name": row.get("제품명") or norm,
                "url": row_url,
                "seen_at": row_seen,
                "rows": [],
            },
        )
        if not entry["url"] and row_url:
            entry["url"] = row_url
        if not entry["seen_at"] and row_seen:
            entry["seen_at"] = row_seen
        months_raw = row.get("무이자개월", "")
        months_val = _parse_sheet_int(months_raw) if (months_raw and "," not in months_raw) else (months_raw or None)
        entry["rows"].append(
            {
                "kind": row.get("종류") or "",
                "card": row.get("카드·결제수단") or "",
                "benefit": row.get("혜택") or "",
                "condition": row.get("조건") or "",
                "rate": _parse_sheet_rate(row.get("할인율(%)")),
                "amount": _parse_sheet_nonneg_int(row.get("정액할인")),
                "cap": _parse_sheet_nonneg_int(row.get("최대한도")),
                "min_spend": _parse_sheet_nonneg_int(row.get("최소결제")),
                "prev_month_spend": _parse_sheet_nonneg_int(row.get("전월실적")),
                "new_customer_only": row.get("신규전용", "").strip().upper() == "Y",
                "months": months_val,
            }
        )
    for norm, pb in pb_by_code.items():
        prod = products_by_code.setdefault(
            norm,
            {
                "model_code": norm,
                "display_name": pb["display_name"],
                "url": pb["url"],
                "flags": {},
            },
        )
        prod["payment_benefits"] = {
            "url": pb["url"],
            "seen_at": pb["seen_at"],
            "rows": pb["rows"],
        }

    # 4) 번들_짝제품
    bundle_pairs: list[dict[str, Any]] = []
    for row in _sheet_rows_as_dicts(sheets.get("번들_짝제품") or []):
        main_m = normalize_sku(row.get("본품_모델코드"))
        part_m = normalize_sku(row.get("짝_모델코드"))
        main_p = _parse_sheet_nonneg_int(row.get("본품_번들가"))
        part_p = _parse_sheet_nonneg_int(row.get("짝_번들가"))
        if not main_m or not part_m or not main_p or not part_p:
            continue
        bundle_pairs.append(
            {
                "url": safe_http_url(row.get("출처_URL")),
                "main_model": main_m,
                "main_name": row.get("본품_제품명") or main_m,
                "main_price": main_p,
                "main_discount": _parse_sheet_nonneg_int(row.get("본품_할인")) or 0,
                "partner_model": part_m,
                "partner_name": row.get("짝_제품명") or part_m,
                "partner_price": part_p,
                "partner_discount": _parse_sheet_nonneg_int(row.get("짝_할인")) or 0,
            }
        )

    # 5) 카드_결제조건 (동일 조건의 카드사들을 하나로 묶고, 다단계 조건 간 card_name 교차 오염을 막는다)
    cards_grouped: dict[str, dict[tuple[Any, ...], dict[str, Any]]] = {}
    for row in _sheet_rows_as_dicts(sheets.get("카드_결제조건") or []):
        bid = row.get("benefit_id", "")
        if not bid:
            continue
        issuer_raw = row.get("카드사", "").strip()
        issuer_val = "기타" if issuer_raw in ("전체/기타", "") else issuer_raw
        kind = row.get("할인방식") or None
        rate_pct = _parse_sheet_rate(row.get("할인율(%)"))
        flat_amount = _parse_sheet_nonneg_int(row.get("정액할인"))
        min_spend = _parse_sheet_nonneg_int(row.get("최소결제"))
        cap = _parse_sheet_nonneg_int(row.get("최대한도"))
        prev_spend = _parse_sheet_nonneg_int(row.get("전월실적"))
        months_str = row.get("무이자개월", "")
        channel = row.get("채널") or None
        excl = tuple(x.strip() for x in row.get("제외조건", "").split(",") if x.strip())
        explicit_card_name = row.get("카드상품명", "").strip()
        new_only = row.get("신규전용", "").strip().upper() == "Y"
        benefit_title_hint = row.get("혜택명") or ""
        gkey = (kind, rate_pct, flat_amount, min_spend, cap, prev_spend, months_str, channel, excl, explicit_card_name, new_only)
        b_cards = cards_grouped.setdefault(bid, {})
        if gkey not in b_cards:
            months_list: list[int] = []
            for part in (months_str.split(",") if months_str else []):
                mv = _parse_sheet_nonneg_int(part)
                if mv is not None and mv > 0:
                    months_list.append(mv)
            scalar_months = _parse_sheet_nonneg_int(months_str) if (months_str and "," not in months_str and not months_list) else None
            b_cards[gkey] = {
                "issuers": [],
                "kind": kind,
                "rate_pct": rate_pct,
                "flat_amount": flat_amount,
                "min_spend": min_spend,
                "cap": cap,
                "prev_month_spend": prev_spend,
                "installment_months": months_list or None,
                "months": scalar_months,
                "channel": channel,
                "excludes": list(excl) if excl else None,
                "new_customer_only": True if new_only else None,
                "card_name": explicit_card_name or None,
                "_title_hint": benefit_title_hint,
            }
        if issuer_val not in b_cards[gkey]["issuers"]:
            b_cards[gkey]["issuers"].append(issuer_val)

    for b_cards in cards_grouped.values():
        single_card = len(b_cards) == 1
        for card_obj in b_cards.values():
            hint = card_obj.pop("_title_hint", "")
            # 카드상품명 열이 없는 구 시트에서도 단일 카드 조건일 때만 복수 결제사·제휴 키워드 폴백을 허용한다
            if not card_obj.get("card_name") and single_card and len(card_obj["issuers"]) == 1 and card_obj["issuers"][0] != "기타":
                card_obj["card_name"] = hint or None

    # 6) 혜택_대상모델 -> sources[] (허용된 매칭범위만 통과시키고 대상미확정·빈 MODEL은 차단한다)
    sources_by_bid: dict[str, list[dict[str, Any]]] = {}
    target_bucket: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in _sheet_rows_as_dicts(sheets.get("혜택_대상모델") or []):
        bid = row.get("benefit_id", "")
        if not bid:
            continue
        scope = row.get("매칭범위", "").strip().upper()
        if scope not in ("MODEL", "CATEGORY", "ALL", "품목공통", "전제품공통"):
            continue
        url = safe_http_url(row.get("출처_URL")) or ""
        if scope == "MODEL":
            mcode = normalize_sku(row.get("모델코드"))
            if not mcode or not _SKU_TOKEN_RE.match(mcode):
                continue
        mode = "MODEL" if scope == "MODEL" else "COMMON"
        bkey = (bid, mode, url)
        entry = target_bucket.setdefault(bkey, {"url": url or None, "products": [], "models": []})
        for tok in [x.strip() for x in row.get("대상_가전", "").split(",") if x.strip()]:
            if tok not in ("대상미확정", "미확인", "-") and tok not in entry["products"]:
                entry["products"].append(tok)
        if scope == "MODEL" and mcode not in entry["models"]:
            entry["models"].append(mcode)
    for (bid, mode, _), src_entry in target_bucket.items():
        if mode == "MODEL" and not src_entry["models"]:
            continue
        sources_by_bid.setdefault(bid, []).append(
            {k: list(v) if isinstance(v, list) else v for k, v in src_entry.items() if k != "models" or v}
        )

    # 7) 혜택_마스터
    benefits: list[dict[str, Any]] = []
    seen_benefit_ids: set[str] = set()
    for row in _sheet_rows_as_dicts(sheets.get("혜택_마스터") or []):
        bid = row.get("benefit_id", "")
        if not bid or bid in seen_benefit_ids:
            continue
        seen_benefit_ids.add(bid)
        master_prods = [
            x.strip()
            for x in row.get("대상_가전", "").split(",")
            if x.strip() and x.strip() not in ("대상미확정", "미확인", "-")
        ]
        rep_url = safe_http_url(row.get("대표_URL"))
        srcs = [
            {k: list(v) if isinstance(v, list) else v for k, v in s.items()}
            for s in sources_by_bid.get(bid, [])
        ]
        scope_label = row.get("대상_범위", "").strip()
        if scope_label == "대상미확정":
            srcs = []
        elif not srcs and scope_label in ("전제품공통", "품목공통"):
            srcs = [{"url": rep_url, "products": master_prods or (["전 제품"] if scope_label == "전제품공통" else [])}]
        elif srcs:
            concrete_master = [mp for mp in master_prods if mp not in ALL_PRODUCT_TOKENS]
            for src in srcs:
                if not src.get("url") and rep_url:
                    src["url"] = rep_url
                if not src.get("products"):
                    src["products"] = list(concrete_master or master_prods)

        p_from = _parse_sheet_date(row.get("시작일"))
        p_until = _parse_sheet_date(row.get("종료일"))
        period = {"from": p_from, "until": p_until} if (p_from or p_until) else None
        cards = [
            {k: v for k, v in c.items() if v is not None}
            for c in cards_grouped.get(bid, {}).values()
        ]
        conditions = [x.strip() for x in row.get("받는_조건", "").split(" / ") if x.strip()]
        cautions = [x.strip() for x in row.get("주의사항", "").split(" / ") if x.strip()]
        channels = [x.strip() for x in row.get("채널", "").split(",") if x.strip()]
        bundle_rules = None
        raw_br = row.get("번들규칙_JSON", "").strip()
        if raw_br.startswith("["):
            try:
                parsed_br = json.loads(raw_br)
                if isinstance(parsed_br, list):
                    bundle_rules = parsed_br
            except json.JSONDecodeError:
                bundle_rules = None

        b_obj: dict[str, Any] = {
            "id": bid,
            "title": row.get("제목") or bid,
            "category": row.get("분류") or None,
            "channels": channels,
            "period": period,
            "max_amount": _parse_sheet_nonneg_int(row.get("최대_금액")),
            "max_rate_pct": _parse_sheet_rate(row.get("최대_할인율(%)")),
            "summary": row.get("요약") or None,
            "cards": cards,
            "bundle_rules": bundle_rules,
            "conditions": conditions,
            "cautions": cautions,
            "stacking": row.get("중복_규칙") or None,
            "image_read": row.get("이미지판독", "").strip().upper() == "Y",
            "self_verified": row.get("자체검증", "").upper() == "Y",
            "sources": srcs,
            "checked_at": _parse_sheet_kst_iso(row.get("최종_확인시각")),
        }
        benefits.append(b_obj)

    return {
        "schema_version": 2,
        "generated_at": generated_at,
        "health": {"status": health_status, "checked_at": generated_at},
        "benefits": benefits,
        "bundle_pairs": bundle_pairs,
        "products": list(products_by_code.values()),
    }


class LgbClient:
    """LG_benefits(Google Sheets 공개 읽기 또는 n8n 웹훅 API) 데이터 클라이언트."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout_s: Optional[float] = None,
        cache_ttl_s: Optional[float] = None,
        negative_ttl_s: Optional[float] = None,
        fetcher: Optional[Callable[[str, dict[str, str], float], str]] = None,
        clock: Optional[Callable[[], float]] = None,
        source: Optional[str] = None,
        sheets_id: Optional[str] = None,
        sheets_fetcher: Optional[Callable[[str, float], bytes]] = None,
    ) -> None:
        self._base_url = base_url
        self._api_key = api_key
        self._timeout_s = timeout_s
        self._cache_ttl_s = cache_ttl_s
        self._negative_ttl_s = negative_ttl_s
        self._source = source
        self._sheets_id = sheets_id
        self.fetcher = fetcher or _default_fetcher
        self.sheets_fetcher = sheets_fetcher or _default_sheets_fetcher
        self.clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._fetch_lock = threading.Lock()
        self._cache: Optional[dict[str, Any]] = None
        self._cache_key: Optional[tuple[str, str, str]] = None
        self._cached_at: float = 0.0
        self._last_fail_at: Optional[float] = None
        self._last_fail_note: Optional[str] = None

    @staticmethod
    def _env_float(name: str, default: str, lo: float, hi: float) -> float:
        raw = os.getenv(name, "").strip() or default
        try:
            f = float(raw)
        except ValueError:
            f = float(default)
        if not math.isfinite(f):
            f = float(default)
        return max(lo, min(hi, f))

    def _cfg(self) -> tuple[str, str, str, str, float, float, float]:
        env_sheets_id = os.getenv("LGB_SHEETS_ID", "").strip()
        sheets_id = (self._sheets_id if self._sheets_id is not None else env_sheets_id).strip()
        if self._source is not None:
            source = self._source.strip().lower()
        elif self._sheets_id is not None:
            source = "sheets"
        elif self._base_url is not None or self._api_key is not None:
            source = "api"
        else:
            env_source = os.getenv("LGB_SOURCE", "").strip().lower()
            source = env_source or ("sheets" if sheets_id else "api")
        base = (self._base_url if self._base_url is not None else os.getenv("LGB_API_BASE_URL", "http://127.0.0.1:5678")).strip()
        key = (self._api_key if self._api_key is not None else os.getenv("LGB_API_KEY", "")).strip()
        timeout = (
            float(self._timeout_s)
            if self._timeout_s is not None
            else self._env_float("LGB_TIMEOUT_S", "15", 1.0, 60.0)
        )
        ttl = (
            float(self._cache_ttl_s)
            if self._cache_ttl_s is not None
            else self._env_float("LGB_CACHE_TTL_S", "600", 0.0, 86400.0)
        )
        neg_ttl = (
            float(self._negative_ttl_s)
            if self._negative_ttl_s is not None
            else self._env_float("LGB_NEGATIVE_TTL_S", "15", 0.0, 3600.0)
        )
        return source, sheets_id, base, key, timeout, ttl, neg_ttl

    def get_snapshot(self, force: bool = False) -> tuple[Optional[dict[str, Any]], bool, Optional[str]]:
        """`(snapshot, fallback_used, error_note)` 반환. 절대 api_key·내부 URL을 에러 문구에 넣지 않는다."""
        source, sheets_id, base, key, timeout, ttl, neg_ttl = self._cfg()
        if source not in ("sheets", "api"):
            return None, True, f"지원되지 않는 LGB_SOURCE 설정입니다: {source}"

        cfg_key = (source, sheets_id if source == "sheets" else "", base if source == "api" else "")
        with self._lock:
            if self._cache_key is not None and self._cache_key != cfg_key:
                self._cache = None
                self._cached_at = 0.0
                self._last_fail_at = None
                self._last_fail_note = None
            self._cache_key = cfg_key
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

        if source == "sheets":
            if not sheets_id:
                with self._lock:
                    if self._cache is not None:
                        return self._cache, True, "Google Sheets ID가 비어 있어 이전 캐시를 사용합니다."
                return None, True, "Google Sheets 연동 설정(LGB_SHEETS_ID)이 필요합니다."
            if not _VALID_SHEET_ID_RE.match(sheets_id):
                with self._lock:
                    if self._cache is not None:
                        return self._cache, True, "Google Sheets ID 형식이 올바르지 않습니다."
                return None, True, "Google Sheets ID 형식이 올바르지 않습니다."
            url = f"https://docs.google.com/spreadsheets/d/{sheets_id}/export?format=xlsx"
        else:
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

        has_stale = self._cache is not None and not force
        acquired = self._fetch_lock.acquire(blocking=not has_stale)
        if not acquired:
            with self._lock:
                if self._cache is not None:
                    return self._cache, True, None
            self._fetch_lock.acquire()

        try:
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
                if source == "sheets":
                    raw_bytes = self.sheets_fetcher(url, timeout)
                    data = build_snapshot_from_sheets(parse_xlsx_sheets(raw_bytes))
                    if self._cache is not None and not data.get("benefits") and not data.get("products"):
                        raise ValueError("동기화 중 일시적으로 빈 시트가 반환되었습니다.")
                else:
                    raw = self.fetcher(url, {"X-LGB-Key": key, "Accept": "application/json"}, timeout)
                    data = json.loads(raw)
                if not isinstance(data, dict) or "benefits" not in data:
                    raise ValueError("응답 형식이 올바르지 않습니다.")
            except UnicodeEncodeError:
                note = "LG_benefits API 키(LGB_API_KEY) 형식이 올바르지 않습니다."
            except urllib.error.HTTPError as e:
                try:
                    code = e.code
                finally:
                    e.close()
                logger.warning("Benefit fetch HTTP error source=%s status=%s", source, code)
                if source == "sheets" and code in (401, 403):
                    note = f"구글 스프레드시트 공개 권한이 필요합니다 ('링크가 있는 모든 사용자: 뷰어', HTTP {code})"
                elif source == "sheets":
                    note = f"구글 스프레드시트 조회 오류 (HTTP {code})"
                else:
                    note = f"LG_benefits API 오류 (HTTP {code})"
            except (urllib.error.URLError, TimeoutError, OSError):
                logger.warning("Benefit fetch network/timeout source=%s", source)
                note = (
                    "구글 스프레드시트 연결 시간 초과 또는 네트워크 오류"
                    if source == "sheets"
                    else "LG_benefits API 연결 시간 초과 또는 네트워크 오류"
                )
            except (
                ValueError,
                json.JSONDecodeError,
                zipfile.BadZipFile,
                ET.ParseError,
                KeyError,
                zlib.error,
                RuntimeError,
                NotImplementedError,
                OverflowError,
                TypeError,
            ) as exc:
                logger.warning("Benefit parse failure source=%s err=%s", source, type(exc).__name__)
                note = (
                    "구글 스프레드시트 데이터 파싱 실패"
                    if source == "sheets"
                    else "LG_benefits API 응답 파싱 실패"
                )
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
        finally:
            self._fetch_lock.release()


def _as_int(v: Any) -> Optional[int]:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        if not math.isfinite(float(v)) or abs(float(v)) > MAX_NUM_ABS:
            return None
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


_HIDDEN_TAB_RE = re.compile(r"^\s*[\[(]숨은\s*탭(?:\s*[:：][^\]\)]*)?[\])]\s*")


def _sanitize_title(title: Any) -> str:
    return _HIDDEN_TAB_RE.sub("", str(title or "")).strip()


def _has_deterministic_bundle_rule(benefit: dict[str, Any]) -> bool:
    for r in benefit.get("bundle_rules") or []:
        if not isinstance(r, dict):
            continue
        if (_as_int(r.get("flat_amount")) or 0) > 0 or (_as_int(r.get("per_item_amount")) or 0) > 0:
            return True
        rate = r.get("discount_rate")
        if isinstance(rate, (int, float)) and not isinstance(rate, bool) and rate > 0:
            return True
    return False


def _eval_bundle_benefit(
    b: dict[str, Any],
    distinct_count: int,
    eligible_spend: int,
    eligible_labels: Optional[set[str]] = None,
) -> Optional[int]:
    best: Optional[int] = None
    for rule in b.get("bundle_rules") or []:
        if not isinstance(rule, dict):
            continue
        min_items = _as_int(rule.get("min_items"))
        if min_items is not None and distinct_count < min_items:
            continue
        min_spend = _as_int(rule.get("min_total_spend"))
        if min_spend is not None and eligible_spend < min_spend:
            continue
        req = rule.get("required_products") or []
        concrete_req = [str(x).strip() for x in req if isinstance(x, str) and x.strip() and x.strip() not in ALL_PRODUCT_TOKENS]
        if concrete_req and eligible_labels is not None:
            if not all(_labels_for_product_tag(r) & eligible_labels for r in concrete_req):
                continue
        amt: Optional[int] = None
        flat = _as_int(rule.get("flat_amount"))
        per_item = _as_int(rule.get("per_item_amount"))
        rate = rule.get("discount_rate")
        if flat is not None and flat > 0:
            amt = flat
        elif per_item is not None and per_item > 0:
            amt = per_item * max(1, distinct_count)
        elif isinstance(rate, (int, float)) and not isinstance(rate, bool) and rate > 0 and eligible_spend > 0:
            ratio = float(rate) if float(rate) <= 1.0 else float(rate) / 100.0
            amt = int(round(eligible_spend * ratio))
        if amt is None or amt <= 0:
            continue
        cap = _as_int(rule.get("cap"))
        if cap is not None and amt > cap:
            amt = cap
        if best is None or amt > best:
            best = amt
    return best


def _conditional_reason(benefit: dict[str, Any], item_count: int = 1) -> Optional[str]:
    """일시불 즉시 할인과 구독·다품목 미충족·조건부(응모/리뷰/교체/대상인증)·단순 안내를 분리한다."""
    cat = str(benefit.get("category") or "")
    title = _sanitize_title(benefit.get("title"))
    if cat == "구독" or "구독" in title:
        return "구독 전용 혜택 (일시불 구매가 미반영)"
    if cat == "다품목·패키지" or "다품목" in title:
        if item_count < 2:
            return "다품목 2개 이상 구매 시 적용"
        if "최대" in title and _as_int(benefit.get("max_amount")) is None:
            return "조합별 차등 할인율 (단짝 번들가 또는 상세 확인 필요)"
        if not _has_deterministic_bundle_rule(benefit):
            return "다품목 품목·구간별 차등 혜택 (상세 조건 확인 필요)"
    title_up = title.upper()
    if cat == "사용 보상" or any(kw.upper() in title_up for kw in CONDITIONAL_TITLE_KEYWORDS):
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


def _lookup_catalog_str(sku: str, norm: str, mapping: dict[str, str]) -> Optional[str]:
    for k in (sku, norm):
        v = mapping.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    for k, v in mapping.items():
        if normalize_sku(k) == norm and isinstance(v, str) and v.strip():
            return v.strip()
    return None


def _labels_for_product_tag(tag: Any) -> set[str]:
    if not isinstance(tag, str) or not tag.strip():
        return set()
    s = tag.strip()
    low = s.lower()
    if low in CATALOG_TO_LGB_PRODUCTS:
        return set(CATALOG_TO_LGB_PRODUCTS[low])
    up = s.upper()
    if up in LGB_CODE_TO_KO:
        return {LGB_CODE_TO_KO[up], up}
    return {s}


def _to_ko_product_label(token: str) -> str:
    return LGB_CODE_TO_KO.get(token.upper(), token)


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
        if m_price is None or p_price is None or m_price <= 0 or p_price <= 0:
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
    include_affiliate_cards: bool = True,
) -> tuple[int, Optional[dict[str, Any]]]:
    best_amt = 0
    best_card: Optional[dict[str, Any]] = None
    clean_title = _sanitize_title(b.get("title"))
    norm_pref = normalize_issuer(preferred_card_issuer)
    for card in b.get("cards") or []:
        if not isinstance(card, dict):
            continue
        ch = card.get("channel")
        if preferred_channel and ch and ch != preferred_channel:
            continue
        if not include_affiliate_cards and _is_affiliate_card_offer(clean_title, card):
            continue
        norm_issuers = set(_issuers_from_card(card))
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


def _card_issuers(b: dict[str, Any], matched_card: Optional[dict[str, Any]] = None) -> list[str]:
    if matched_card and isinstance(matched_card, dict):
        from_matched = _issuers_from_card(matched_card)
        if from_matched:
            return from_matched
    seen: list[str] = []
    for c in b.get("cards") or []:
        if not isinstance(c, dict):
            continue
        for n in _issuers_from_card(c):
            if n and n not in seen:
                seen.append(n)
    return seen


def _card_detail(card: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if not isinstance(card, dict):
        return None
    return {
        "kind": card.get("kind"),
        "rate_pct": card.get("rate_pct"),
        "flat_amount": _as_int(card.get("flat_amount")),
        "min_spend": _as_int(card.get("min_spend")),
        "cap": _as_int(card.get("cap")),
        "prev_month_spend": _as_int(card.get("prev_month_spend")),
        "excludes": list(card.get("excludes") or []),
    }


def _extract_target_products(sources: list[dict[str, Any]]) -> list[str]:
    labels = {
        _to_ko_product_label(str(p).strip())
        for src in sources
        if isinstance(src, dict)
        for p in (src.get("products") or [])
        if isinstance(p, str) and p.strip()
    }
    concrete = sorted(x for x in labels if x not in ALL_PRODUCT_TOKENS)
    return concrete if concrete else sorted(labels)


def _benefit_rate_pct(b: dict[str, Any], matched_card: Optional[dict[str, Any]] = None) -> Optional[float]:
    if matched_card and isinstance(matched_card.get("rate_pct"), (int, float)) and not isinstance(matched_card.get("rate_pct"), bool):
        return float(matched_card["rate_pct"])
    mr = b.get("max_rate_pct")
    if isinstance(mr, (int, float)) and not isinstance(mr, bool):
        return float(mr)
    rates = [
        float(c["rate_pct"])
        for c in (b.get("cards") or [])
        if isinstance(c, dict) and isinstance(c.get("rate_pct"), (int, float)) and not isinstance(c.get("rate_pct"), bool)
    ]
    return max(rates) if rates else None


def _is_cap_amount(b: dict[str, Any], reason: str, discount_amount: Optional[int]) -> bool:
    if discount_amount is None:
        return False
    title = _sanitize_title(b.get("title"))
    cat = str(b.get("category") or "")
    if "최대" in title or "다품목" in cat or "다품목" in title or "구독" in cat or "구독" in reason:
        return True
    return False


def _select_group_benefits(cands: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    """선택된 모델 집합에 대해 카드 1건 + 모델별 겹치지 않는 비-중복 혜택(또는 중복 가능 혜택)의 최대 합을 찾는다."""
    if not cands:
        return [], [], 0

    card_cands = [c for c in cands if c.get("category") == "카드·결제"]
    promo_cands = [c for c in cands if c.get("category") != "카드·결제"]

    best_nonstack_by_idxs: dict[tuple[int, ...], dict[str, Any]] = {}
    stackable_promos: list[dict[str, Any]] = []
    for c in promo_cands:
        if c["stackable"]:
            stackable_promos.append(c)
        else:
            key = tuple(sorted(c["_indices"]))
            prev = best_nonstack_by_idxs.get(key)
            if prev is None or c["discount_amount"] > prev["discount_amount"]:
                best_nonstack_by_idxs[key] = c
    reduced_promos = list(best_nonstack_by_idxs.values()) + stackable_promos

    promo_masks = []
    for c in reduced_promos:
        m = 0
        for idx in c["_indices"]:
            m |= 1 << idx
        promo_masks.append((c, m, bool(c["stackable"]), c["discount_amount"]))

    def _best_promos(card_mask: int, card_stackable: bool) -> tuple[list[dict[str, Any]], int]:
        if not promo_masks:
            return [], 0
        eligible = []
        for c, m, is_st, amt in promo_masks:
            if card_mask and not card_stackable and (m & card_mask):
                continue
            if card_mask and not is_st and (m & card_mask):
                continue
            eligible.append((c, m, is_st, amt))
        eligible.sort(key=lambda x: (-x[3], -int(x[2])))
        if len(eligible) > 24:
            non_st = [x for x in eligible if not x[2]][:14]
            st = [x for x in eligible if x[2]][:10]
            eligible = st + non_st
        n = len(eligible)

        suffix_sum = [0] * (n + 1)
        for i in range(n - 1, -1, -1):
            suffix_sum[i] = suffix_sum[i + 1] + max(0, eligible[i][3])

        best_amt = 0
        best_pick: list[dict[str, Any]] = []
        steps = 0

        def dfs(pos: int, nonst_mask: int, st_mask: int, cur_amt: int, picked: list[dict[str, Any]]) -> None:
            nonlocal best_amt, best_pick, steps
            steps += 1
            if steps > MAX_DFS_STEPS:
                return
            if cur_amt > best_amt:
                best_amt = cur_amt
                best_pick = list(picked)
            if pos >= n or cur_amt + suffix_sum[pos] <= best_amt:
                return
            c, m, is_st, amt = eligible[pos]
            can_take = (not (m & nonst_mask)) if is_st else (not (m & (nonst_mask | st_mask)))
            if can_take:
                picked.append(c)
                dfs(
                    pos + 1,
                    nonst_mask if is_st else (nonst_mask | m),
                    (st_mask | m) if is_st else st_mask,
                    cur_amt + amt,
                    picked,
                )
                picked.pop()
            dfs(pos + 1, nonst_mask, st_mask, cur_amt, picked)

        dfs(0, 0, 0, 0, [])
        return best_pick, best_amt

    best_total = -1
    best_chosen: list[dict[str, Any]] = []
    for card in [None, *card_cands]:
        if card is None:
            c_mask, c_st, c_amt = 0, True, 0
        else:
            c_mask = 0
            for idx in card["_indices"]:
                c_mask |= 1 << idx
            c_st = bool(card["stackable"])
            c_amt = card["discount_amount"]
        picked_promos, p_amt = _best_promos(c_mask, c_st)
        tot = c_amt + p_amt
        cand_list = ([card] if card is not None else []) + picked_promos
        if tot > best_total or (tot == best_total and len(cand_list) < len(best_chosen)):
            best_total = tot
            best_chosen = cand_list

    if best_total < 0:
        best_total = 0
    chosen_refs = {id(c) for c in best_chosen}
    unapplied = [c for c in cands if id(c) not in chosen_refs]
    return best_chosen, unapplied, best_total


def _to_needs_check(c: dict[str, Any], reason: str) -> dict[str, Any]:
    return {
        "id": c.get("id"),
        "title": _sanitize_title(c.get("title")),
        "category": c.get("category"),
        "discount_amount": c.get("discount_amount"),
        "rate_pct": c.get("rate_pct"),
        "is_max_cap": False,
        "is_affiliate_card": bool(c.get("is_affiliate_card")),
        "reason": reason,
        "period": c.get("period"),
        "target_products": list(c.get("target_products") or []),
        "matched_models": list(c.get("matched_models") or []),
        "issuers": list(c.get("issuers") or []),
        "conditions": list(c.get("conditions") or [])[:3],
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
    catalog_categories: Optional[dict[str, str]] = None,
    include_affiliate_cards: bool = True,
) -> dict[str, Any]:
    """선택된 모델 목록에 대한 기본가·최대 할인 예상가·적용 혜택·확인 필요·번들 추천을 계산한다."""
    cat_prices = catalog_prices or {}
    cat_names = catalog_names or {}
    cat_cats = catalog_categories or {}
    raw_pref = str(preferred_card_issuer or "").strip()
    no_card_mode = raw_pref.upper() in NO_CARD_ISSUERS or raw_pref in NO_CARD_ISSUERS
    effective_pref_issuer: Optional[str] = None if (no_card_mode or not raw_pref) else raw_pref
    snap = snapshot if isinstance(snapshot, dict) else None
    lgb_products = _index_products(snap.get("products")) if snap else {}

    per_model: list[dict[str, Any]] = []
    model_labels_by_idx: dict[int, set[str]] = {}
    payment_benefits_by_idx: dict[int, Any] = {}
    unknown_price_skus: list[str] = []
    for raw_sku in skus:
        norm = normalize_sku(raw_sku)
        if not norm:
            continue
        lgb_p = lgb_products.get(norm) or {}
        labels = _labels_for_product_tag(_lookup_catalog_str(raw_sku, norm, cat_cats)) | _labels_for_product_tag(
            lgb_p.get("product")
        )
        idx = len(per_model)
        model_labels_by_idx[idx] = labels
        payment_benefits_by_idx[idx] = lgb_p.get("payment_benefits")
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
        flags = lgb_p.get("flags") if isinstance(lgb_p.get("flags"), dict) else {}
        raw_pdp_url = lgb_p.get("url")
        if not raw_pdp_url and isinstance(flags.get("url"), str) and flags["url"].startswith("/"):
            raw_pdp_url = f"https://www.lge.co.kr{flags['url']}"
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
                "coupon_amount": max(0, _as_int(lgb_p.get("coupon_amount")) or 0),
                "card_name": lgb_p.get("card_name"),
                "card_rate": lgb_p.get("card_rate"),
                "card_discount_amount": _as_int(lgb_p.get("card_discount_amount")),
                "bundle_discount_amount": max(0, _as_int(lgb_p.get("bundle_discount_amount")) or 0),
                "is_multi_item_eligible": bool(flags.get("combo") is True),
                "last_benefit_price": _as_int(lgb_p.get("last_benefit_price")),
                "in_bundle": False,
                "source_url": safe_http_url(raw_pdp_url),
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
            "bundle_alternative": None,
            "bundle_suggestions": [],
            "selected_card_summary": None,
            "multi_item_summary": None,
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
    ref_date = datetime.now(KST).strftime("%Y-%m-%d")
    if not fallback_used and isinstance(gen_at, str) and len(gen_at.strip()) >= 10 and _ISO_DATE_RE.match(gen_at.strip()[:10]):
        try:
            ref_date = date.fromisoformat(gen_at.strip()[:10]).isoformat()
        except ValueError:
            pass

    raw_bundle = _find_best_bundle(per_model, snap.get("bundle_pairs") or [])
    all_distinct_groups = sorted(
        {
            grp
            for idx in range(len(per_model))
            for grp in ([_primary_ko_group(model_labels_by_idx.get(idx, set()))] if _primary_ko_group(model_labels_by_idx.get(idx, set())) else [])
        }
    )

    def _evaluate_benefits_for_indices(
        target_indices: list[int],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int, dict[int, int], list[dict[str, Any]]]:
        if not target_indices:
            return [], [], 0, {}, []
        target_norms = {per_model[i]["normalized_sku"] for i in target_indices}
        coupon_discounts: dict[int, int] = {}
        official_coupons: list[dict[str, Any]] = []
        official_cards: list[dict[str, Any]] = []
        local_needs: list[dict[str, Any]] = []
        post_coupon_by_idx: dict[int, int] = {}
        raw_base_by_idx: dict[int, int] = {}
        norm_pref_issuer = "" if no_card_mode else normalize_issuer(effective_pref_issuer)

        for i in target_indices:
            m = per_model[i]
            bp = m["base_price"] or 0
            raw_base_by_idx[i] = bp
            c_amt = min(m["coupon_amount"], bp) if m["coupon_amount"] > 0 and bp > 0 else 0
            coupon_discounts[i] = c_amt
            post_coupon_by_idx[i] = max(0, bp - c_amt)
            if c_amt > 0:
                m_labels = sorted({_to_ko_product_label(t) for t in (model_labels_by_idx.get(i) or set()) if t not in ALL_PRODUCT_TOKENS and not t.isascii()})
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
                        "target_products": m_labels,
                        "matched_models": [m["normalized_sku"]],
                        "issuers": None,
                        "card_detail": None,
                        "_indices": [i],
                    }
                )

        # 상품 상세 '구매 혜택 안내'(payment_benefits)로 수집된 카드·간편결제사별 조건을 우선 평가한다
        has_pdp_payment_rows: set[int] = set()
        if not no_card_mode and (not preferred_channel or preferred_channel == "LGE.COM"):
            pb_groups: dict[tuple[Any, ...], dict[str, Any]] = {}
            special_rows_seen: set[tuple[str, str]] = set()
            for i in target_indices:
                m = per_model[i]
                pb = payment_benefits_by_idx.get(i)
                rows = pb.get("rows") if isinstance(pb, dict) else None
                if not isinstance(rows, list) or not rows:
                    continue
                pb_url = safe_http_url(pb.get("url")) or m.get("source_url")
                m_labels = sorted({_to_ko_product_label(t) for t in (model_labels_by_idx.get(i) or set()) if t not in ALL_PRODUCT_TOKENS and not t.isascii()})
                model_has_calc_row = False
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    kind_s = str(row.get("kind") or "").strip()
                    card_raw = str(row.get("card") or "").strip()
                    benefit_raw = str(row.get("benefit") or "").strip()
                    rate_raw = row.get("rate")
                    rate_val = float(rate_raw) if isinstance(rate_raw, (int, float)) and not isinstance(rate_raw, bool) and rate_raw > 0 else None
                    flat_val = _as_int(row.get("amount"))
                    if flat_val is not None and flat_val <= 0:
                        flat_val = None
                    if kind_s == "특별 캐시백" or (not rate_val and not flat_val and _is_affiliate_card_offer(benefit_raw, {"kind": kind_s, "card_name": card_raw})):
                        sp_issuers = _extract_all_issuers(card_raw or benefit_raw)
                        if norm_pref_issuer and sp_issuers and norm_pref_issuer not in sp_issuers:
                            continue
                        sp_key = (benefit_raw or kind_s, ",".join(sp_issuers))
                        if sp_key not in special_rows_seen:
                            special_rows_seen.add(sp_key)
                            local_needs.append(
                                {
                                    "id": f"lge_pb_special_{len(special_rows_seen)}",
                                    "title": benefit_raw or f"LGE.COM {kind_s}",
                                    "category": "카드·결제",
                                    "discount_amount": None,
                                    "rate_pct": None,
                                    "is_max_cap": False,
                                    "is_affiliate_card": True,
                                    "reason": "제휴카드 전용 특가 (상세 조건 확인 필요)",
                                    "period": None,
                                    "target_products": m_labels,
                                    "matched_models": [m["normalized_sku"]],
                                    "issuers": sp_issuers,
                                    "conditions": [str(row.get("condition"))] if row.get("condition") else [],
                                    "source_url": pb_url,
                                    "image_read": False,
                                }
                            )
                        continue
                    row_issuers = _extract_all_issuers(card_raw)
                    if not row_issuers:
                        single_iss = normalize_issuer(card_raw)
                        row_issuers = [single_iss] if single_iss else []
                    if not row_issuers or (rate_val is None and flat_val is None):
                        continue
                    if rate_val is not None and (rate_val <= 0 or rate_val > 100):
                        continue
                    model_has_calc_row = True
                    if m["card_discount_amount"] is not None and m["card_discount_amount"] <= 0:
                        continue
                    cap_val = _as_int(row.get("cap"))
                    if cap_val is not None and cap_val < 0:
                        cap_val = None
                    min_val = _as_int(row.get("min_spend"))
                    if min_val is not None and min_val < 0:
                        min_val = None
                    is_aff = _is_affiliate_card_offer(
                        benefit_raw,
                        {
                            "kind": kind_s,
                            "card_name": card_raw,
                            "prev_month_spend": row.get("prev_month_spend"),
                            "new_customer_only": row.get("new_customer_only"),
                        },
                    )
                    for issuer_norm in row_issuers:
                        gkey = (issuer_norm, kind_s or "결제일 할인", rate_val, flat_val, cap_val, min_val, is_aff)
                        g = pb_groups.setdefault(
                            gkey,
                            {
                                "issuer": issuer_norm,
                                "kind": kind_s or "결제일 할인",
                                "rate": rate_val,
                                "flat": flat_val,
                                "cap": cap_val,
                                "min_spend": min_val,
                                "is_aff": is_aff,
                                "conds": [],
                                "url": pb_url,
                                "indices": [],
                                "labels": set(),
                            },
                        )
                        if i not in g["indices"]:
                            g["indices"].append(i)
                            g["labels"] |= set(m_labels)
                        if row.get("condition") and str(row["condition"]) not in g["conds"]:
                            g["conds"].append(str(row["condition"]))
                if model_has_calc_row:
                    has_pdp_payment_rows.add(i)

            pdp_evaluated: list[dict[str, Any]] = []
            for g in pb_groups.values():
                if norm_pref_issuer and norm_pref_issuer != g["issuer"]:
                    continue
                idxs = g["indices"]
                elig_spend = sum(post_coupon_by_idx[idx] for idx in idxs)
                if g["min_spend"] is not None and elig_spend < g["min_spend"]:
                    continue
                if g["rate"] is not None and elig_spend > 0:
                    amt = int(round(elig_spend * float(g["rate"]) / 100.0))
                else:
                    amt = g["flat"] or 0
                if g["cap"] is not None and amt > g["cap"]:
                    amt = g["cap"]
                if amt <= 0:
                    continue
                rate_num = int(g["rate"]) if g["rate"] is not None and float(g["rate"]).is_integer() else g["rate"]
                if g["is_aff"] and not include_affiliate_cards:
                    local_needs.append(
                        {
                            "id": f"lge_pb_aff_{g['issuer']}_{g['kind']}",
                            "title": f"LGE.COM {g['kind']} ({g['issuer']}{f' {rate_num}%' if rate_num else ''})",
                            "category": "카드·결제",
                            "discount_amount": amt,
                            "rate_pct": rate_num,
                            "is_max_cap": False,
                            "is_affiliate_card": True,
                            "reason": "제휴카드 전용 특가 (제휴카드 포함 선택 시 반영)",
                            "period": None,
                            "target_products": sorted(g["labels"]),
                            "matched_models": sorted(per_model[idx]["normalized_sku"] for idx in idxs),
                            "issuers": [g["issuer"]],
                            "conditions": g["conds"][:3],
                            "source_url": g["url"],
                            "image_read": False,
                        }
                    )
                    continue
                pdp_evaluated.append({**g, "amt": amt, "rate_num": rate_num})

            # 같은 할인율·조건·적용 모델에서 금액이 동일한 일반 카드는 하나의 카드로 병합한다
            merged_pb: dict[tuple[Any, ...], dict[str, Any]] = {}
            for ev in pdp_evaluated:
                mkey = (ev["kind"], ev["rate_num"], ev["flat"], ev["cap"], ev["min_spend"], ev["is_aff"], ev["amt"], tuple(ev["indices"]))
                cur = merged_pb.get(mkey)
                if cur is None:
                    merged_pb[mkey] = {**ev, "issuers": [ev["issuer"]]}
                else:
                    if ev["issuer"] not in cur["issuers"]:
                        cur["issuers"].append(ev["issuer"])
                    for cnd in ev["conds"]:
                        if cnd not in cur["conds"]:
                            cur["conds"].append(cnd)

            for m_idx, mv in enumerate(merged_pb.values()):
                issuers_sorted = sorted(mv["issuers"])
                rate_str = f" {mv['rate_num']}%" if mv["rate_num"] is not None else ""
                title_prefix = f"{mv['kind']}{rate_str}" if mv["kind"] else f"카드 할인{rate_str}"
                official_cards.append(
                    {
                        "id": f"lge_pb_{m_idx}_{'_'.join(issuers_sorted)}",
                        "title": f"LGE.COM {title_prefix}",
                        "category": "카드·결제",
                        "discount_amount": mv["amt"],
                        "rate_pct": mv["rate_num"],
                        "period": None,
                        "stacking": "결제일 할인은 카드 서비스와 중복 지급 불가" if "결제일" in mv["kind"] else None,
                        "stackable": False,
                        "conditions": mv["conds"][:3],
                        "image_read": False,
                        "source_url": mv["url"],
                        "checked_at": snap.get("generated_at"),
                        "target_products": sorted(mv["labels"]),
                        "matched_models": [per_model[idx]["normalized_sku"] for idx in mv["indices"]],
                        "issuers": issuers_sorted,
                        "is_affiliate_card": bool(mv["is_aff"]),
                        "card_detail": {
                            "kind": mv["kind"],
                            "rate_pct": mv["rate_num"],
                            "flat_amount": mv["flat"],
                            "min_spend": mv["min_spend"],
                            "cap": mv["cap"],
                            "prev_month_spend": None,
                            "excludes": [],
                        },
                        "_indices": list(mv["indices"]),
                    }
                )

        # PDP 결제혜택 표가 없는 모델만 기존 대표 카드 할인 금액(card_discount_amount)으로 폴백한다
        legacy_cards: list[dict[str, Any]] = []
        if not no_card_mode and (not preferred_channel or preferred_channel == "LGE.COM"):
            for i in target_indices:
                if i in has_pdp_payment_rows:
                    continue
                m = per_model[i]
                p_card_amt = m["card_discount_amount"]
                norm_item_issuer = normalize_issuer(m.get("card_name"))
                if (
                    p_card_amt is not None
                    and p_card_amt > 0
                    and (not norm_pref_issuer or (norm_item_issuer and norm_pref_issuer == norm_item_issuer))
                ):
                    issuer_label = norm_item_issuer or "제휴"
                    m_labels = sorted({_to_ko_product_label(t) for t in (model_labels_by_idx.get(i) or set()) if t not in ALL_PRODUCT_TOKENS and not t.isascii()})
                    title = (
                        f"LGE.COM 카드 할인 ({issuer_label} {m.get('card_rate')}%)"
                        if m.get("card_rate")
                        else f"LGE.COM 카드 할인 ({issuer_label})"
                    )
                    legacy_cards.append(
                        {
                            "id": f"lge_card_{m['normalized_sku']}",
                            "title": title,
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
                            "target_products": m_labels,
                            "matched_models": [m["normalized_sku"]],
                            "issuers": [issuer_label] if norm_item_issuer else None,
                            "is_affiliate_card": False,
                            "card_detail": {"kind": "결제일 할인", "rate_pct": m.get("card_rate"), "flat_amount": None, "min_spend": None, "cap": None, "prev_month_spend": None, "excludes": []},
                            "_indices": [i],
                            "_issuer_key": issuer_label,
                        }
                    )

        # 동일 카드사 공식 카드 할인은 복수 상품 합산 후보로 묶어 다품목 비교가 가능하게 한다
        if len(legacy_cards) > 1:
            by_issuer: dict[str, list[dict[str, Any]]] = {}
            for oc in legacy_cards:
                by_issuer.setdefault(oc.get("_issuer_key") or "제휴", []).append(oc)
            grouped_legacy: list[dict[str, Any]] = []
            for issuer_key, group in by_issuer.items():
                if len(group) == 1:
                    grouped_legacy.append(group[0])
                else:
                    rates = {g.get("rate_pct") for g in group if g.get("rate_pct")}
                    rate_str = f" {next(iter(rates))}%" if len(rates) == 1 else ""
                    single_rate = next(iter(rates)) if len(rates) == 1 else None
                    grouped_legacy.append(
                        {
                            "id": f"lge_card_{issuer_key}_{len(group)}",
                            "title": f"LGE.COM 카드 할인 ({issuer_key}{rate_str})",
                            "category": "카드·결제",
                            "discount_amount": sum(g["discount_amount"] for g in group),
                            "rate_pct": single_rate,
                            "period": None,
                            "stacking": "결제일 할인은 카드 서비스와 중복 지급 불가",
                            "stackable": False,
                            "conditions": [],
                            "image_read": False,
                            "source_url": next((g.get("source_url") for g in group if g.get("source_url")), None),
                            "checked_at": snap.get("generated_at"),
                            "target_products": sorted({tp for g in group for tp in (g.get("target_products") or [])}),
                            "matched_models": [mm for g in group for mm in g["matched_models"]],
                            "issuers": [issuer_key] if issuer_key != "제휴" else None,
                            "is_affiliate_card": False,
                            "card_detail": {"kind": "결제일 할인", "rate_pct": single_rate, "flat_amount": None, "min_spend": None, "cap": None, "prev_month_spend": None, "excludes": []},
                            "_indices": [idx for g in group for idx in g["_indices"]],
                        }
                    )
            legacy_cards = grouped_legacy
        for oc in legacy_cards:
            oc.pop("_issuer_key", None)
        official_cards.extend(legacy_cards)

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

            is_multi = _is_multi_item_benefit(b)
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
                if b.get("cards") and no_card_mode:
                    continue
                target_labels: set[str] = set()
                for idx in target_indices:
                    target_labels |= model_labels_by_idx.get(idx, set())
                cat_sources: list[dict[str, Any]] = []
                all_sources: list[dict[str, Any]] = []
                matched_ko_labels: set[str] = set()
                for src in b.get("sources") or []:
                    if not isinstance(src, dict):
                        continue
                    if src.get("models") and not is_multi:
                        continue
                    src_prods: set[str] = set()
                    for raw_prod in src.get("products") or []:
                        if isinstance(raw_prod, str) and raw_prod.strip():
                            p_tok = raw_prod.strip()
                            src_prods.add(p_tok)
                            if p_tok.upper() in LGB_CODE_TO_KO:
                                src_prods.add(LGB_CODE_TO_KO[p_tok.upper()])
                    cat_hits = (src_prods - ALL_PRODUCT_TOKENS) & target_labels
                    if cat_hits:
                        cat_sources.append(src)
                        matched_ko_labels |= {_to_ko_product_label(t) for t in cat_hits}
                    elif (src_prods & ALL_PRODUCT_TOKENS) or (is_multi and not src_prods):
                        all_sources.append(src)

                if not cat_sources and not all_sources:
                    continue

                if b.get("cards") and effective_pref_issuer:
                    norm_pref = normalize_issuer(effective_pref_issuer)
                    issuer_matched = any(
                        isinstance(card, dict)
                        and (not preferred_channel or not card.get("channel") or card.get("channel") == preferred_channel)
                        and norm_pref in set(_issuers_from_card(card))
                        for card in (b.get("cards") or [])
                    )
                    if not issuer_matched:
                        continue

                fallback_src = (cat_sources or all_sources)[0]
                prefix = f"{', '.join(sorted(matched_ko_labels)[:2])} 공통 혜택" if cat_sources else "전 제품 공통 혜택"
                brs_common = [
                    r for r in (b.get("bundle_rules") or [])
                    if isinstance(r, dict) and _as_int(r.get("min_items")) is not None
                ]
                req_min_common = min(
                    (_as_int(r.get("min_items")) for r in brs_common if _as_int(r.get("min_items")) is not None),
                    default=None,
                )
                cond_reason_common = _conditional_reason(b, distinct_count)
                if is_multi and distinct_count >= 2 and len(all_distinct_groups) < 2:
                    detail = "동일 제품군 조합은 다품목 캐시백 제외 (서로 다른 제품군 2종 이상 필요)"
                elif req_min_common is not None and distinct_count < req_min_common:
                    detail = f"다품목 {req_min_common}개 이상 구매 시 적용"
                elif cond_reason_common:
                    detail = cond_reason_common
                else:
                    detail = "대상 모델 적용 여부 확인 필요"
                common_amt = _as_int(b.get("max_amount"))
                clean_common_title = _sanitize_title(b.get("title"))
                cards_list = b.get("cards") or []
                common_aff = bool(
                    cards_list
                    and all(isinstance(c, dict) and _is_affiliate_card_offer(clean_common_title, c) for c in cards_list)
                )
                local_needs.append(
                    {
                        "id": b.get("id"),
                        "title": clean_common_title,
                        "category": b.get("category"),
                        "discount_amount": common_amt,
                        "rate_pct": _benefit_rate_pct(b),
                        "is_max_cap": _is_cap_amount(b, detail, common_amt),
                        "is_affiliate_card": common_aff,
                        "reason": detail if is_multi else f"{prefix} · {detail}",
                        "period": b.get("period"),
                        "target_products": sorted(matched_ko_labels) if cat_sources else ["전 제품"],
                        "matched_models": [],
                        "issuers": _card_issuers(b),
                        "conditions": [str(x) for x in (b.get("conditions") or []) if x][:3],
                        "source_url": safe_http_url(fallback_src.get("url")),
                        "image_read": bool(b.get("image_read")),
                    }
                )
                continue

            clean_title = _sanitize_title(b.get("title"))
            primary_url = safe_http_url(matched_sources[0].get("url")) if matched_sources else None
            image_read = bool(b.get("image_read"))
            target_prod_labels = _extract_target_products(matched_sources)
            matched_models_sorted = sorted(matched_models)
            cond_list = [str(x) for x in (b.get("conditions") or []) if x][:3]

            def _make_need(
                reason_str: str,
                disc_amt: Any = _UNSET,
                max_cap: Optional[bool] = None,
                issuers_override: Optional[list[str]] = None,
                aff_flag: bool = False,
            ) -> dict[str, Any]:
                amt_val = _as_int(b.get("max_amount")) if disc_amt is _UNSET else disc_amt
                return {
                    "id": b.get("id"),
                    "title": clean_title,
                    "category": b.get("category"),
                    "discount_amount": amt_val,
                    "rate_pct": _benefit_rate_pct(b),
                    "is_max_cap": _is_cap_amount(b, reason_str, amt_val) if max_cap is None else max_cap,
                    "is_affiliate_card": aff_flag,
                    "reason": reason_str,
                    "period": b.get("period"),
                    "target_products": target_prod_labels,
                    "matched_models": matched_models_sorted,
                    "issuers": issuers_override if issuers_override is not None else _card_issuers(b),
                    "conditions": cond_list,
                    "source_url": primary_url,
                    "image_read": image_read,
                }

            brs = [r for r in (b.get("bundle_rules") or []) if isinstance(r, dict) and _as_int(r.get("min_items")) is not None]
            if brs:
                req_min = min(_as_int(r.get("min_items")) for r in brs if _as_int(r.get("min_items")) is not None)
                if distinct_count < req_min:
                    local_needs.append(_make_need(f"다품목 {req_min}개 이상 구매 시 적용"))
                    continue

            cond_reason = _conditional_reason(b, distinct_count)
            if cond_reason:
                if is_multi and distinct_count >= 2 and len(all_distinct_groups) < 2:
                    cond_reason = "동일 제품군 조합은 다품목 캐시백 제외 (서로 다른 제품군 2종 이상 필요)"
                local_needs.append(_make_need(cond_reason))
                continue

            matched_idxs = [i for i in target_indices if per_model[i]["normalized_sku"] in matched_models]
            eligible_post_coupon = sum(post_coupon_by_idx[i] for i in matched_idxs)

            if b.get("cards"):
                if no_card_mode:
                    continue
                card_eligible_idxs = [i for i in matched_idxs if per_model[i]["card_discount_amount"] != 0]
                if not card_eligible_idxs:
                    local_needs.append(_make_need("카드 할인 제외 대상 모델", disc_amt=None, max_cap=False))
                    continue
                matched_idxs = card_eligible_idxs
                eligible_post_coupon = sum(post_coupon_by_idx[i] for i in matched_idxs)
                amt, matched_card = _eval_card_benefit(
                    b,
                    eligible_post_coupon,
                    preferred_channel,
                    effective_pref_issuer,
                    include_affiliate_cards=include_affiliate_cards,
                )
                if amt <= 0:
                    if not include_affiliate_cards:
                        prev_amt, prev_card = _eval_card_benefit(
                            b,
                            eligible_post_coupon,
                            preferred_channel,
                            effective_pref_issuer,
                            include_affiliate_cards=True,
                        )
                        if prev_amt > 0 and _is_affiliate_card_offer(clean_title, prev_card):
                            local_needs.append(
                                _make_need(
                                    "제휴카드 전용 특가 (제휴카드 포함 선택 시 반영)",
                                    disc_amt=prev_amt,
                                    max_cap=False,
                                    issuers_override=_card_issuers(b, prev_card),
                                    aff_flag=True,
                                )
                            )
                    continue
                rate_pct = matched_card.get("rate_pct") if matched_card else b.get("max_rate_pct")
                is_aff_cand = _is_affiliate_card_offer(clean_title, matched_card)
            else:
                matched_card = None
                is_aff_cand = False
                if b.get("bundle_rules"):
                    matched_idx_labels = set()
                    for idx in matched_idxs:
                        matched_idx_labels |= model_labels_by_idx.get(idx, set())
                    amt_bundle = _eval_bundle_benefit(b, distinct_count, eligible_post_coupon, matched_idx_labels)
                    if amt_bundle is None or amt_bundle <= 0:
                        local_needs.append(_make_need("다품목·번들 구간 조건 확인 필요", max_cap=True))
                        continue
                    amt = amt_bundle
                    rate_pct = b.get("max_rate_pct")
                else:
                    max_amt = _as_int(b.get("max_amount"))
                    max_pct = b.get("max_rate_pct")
                    if (
                        "최대" in clean_title
                        and max_amt is not None
                        and (max_amt >= eligible_post_coupon or any(kw in clean_title for kw in ("연 최대", "총 최대", "쿠폰팩", "다품목")))
                    ):
                        local_needs.append(_make_need("최대 한도형 혜택 (상세 구간 확인 필요)", max_cap=True))
                        continue
                    if max_amt is not None and max_amt > 0:
                        amt = max_amt
                    elif (
                        isinstance(max_pct, (int, float))
                        and not isinstance(max_pct, bool)
                        and 0 < float(max_pct) <= 100
                        and eligible_post_coupon > 0
                    ):
                        amt = int(round(eligible_post_coupon * float(max_pct) / 100.0))
                    else:
                        local_needs.append(_make_need("혜택 금액 확인 필요", disc_amt=None, max_cap=False))
                        continue
                    if amt <= 0:
                        continue
                    rate_pct = max_pct

            benefit_cands.append(
                {
                    "id": b.get("id"),
                    "title": clean_title,
                    "category": b.get("category"),
                    "discount_amount": amt,
                    "rate_pct": rate_pct,
                    "period": b.get("period"),
                    "stacking": b.get("stacking"),
                    "stackable": _allows_stacking(b.get("stacking")),
                    "conditions": cond_list,
                    "image_read": image_read,
                    "source_url": primary_url,
                    "checked_at": b.get("checked_at"),
                    "target_products": target_prod_labels,
                    "matched_models": matched_models_sorted,
                    "issuers": _card_issuers(b, matched_card) or None,
                    "is_affiliate_card": is_aff_cand,
                    "card_detail": _card_detail(matched_card),
                    "_indices": matched_idxs,
                }
            )

        all_cands_without_coupon = benefit_cands + official_cards
        chosen_only, unapp_only, sum_only = _select_group_benefits(all_cands_without_coupon)
        if official_coupons:
            card_cands = [c for c in benefit_cands if c.get("category") == "카드·결제"]
            if len(target_indices) == 1 and official_cards:
                best_oc = max(official_cards, key=lambda c: c["discount_amount"])
                oc_rate = best_oc.get("rate_pct") or 0
                higher_card = [
                    c for c in card_cands
                    if (c.get("rate_pct") or 0) > oc_rate or c["discount_amount"] > best_oc["discount_amount"] + 1000
                ]
                card_or_official = (higher_card + official_cards) if higher_card else official_cards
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
        return (
            chosen_only,
            [c for c in unapp_only if not str(c.get("id", "")).startswith(("lge_card_", "lge_pb_"))],
            sum_only,
            per_idx,
            local_needs,
        )

    all_indices = list(range(len(per_model)))
    bundle_applied: Optional[dict[str, Any]] = None
    bundle_alternative: Optional[dict[str, Any]] = None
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
                        "rate_pct": None,
                        "is_max_cap": False,
                        "reason": "번들가 적용 시 쿠폰 재계산 필요",
                        "period": None,
                        "target_products": [],
                        "matched_models": sorted(per_model[i]["normalized_sku"] for i in b_idxs),
                        "issuers": [],
                        "conditions": [],
                        "source_url": bundle_applied.get("url"),
                        "image_read": False,
                    }
                )
            bundle_card_cands = [
                c for c in (all_chosen + all_unapp)
                if c.get("category") == "카드·결제" and (set(c.get("_indices") or []) & b_idxs)
            ]
            if bundle_card_cands:
                top_bc = max(bundle_card_cands, key=lambda c: c.get("discount_amount") or 0)
                needs_check.append(
                    _to_needs_check(top_bc, "단짝 번들가 적용 시 카드 결제일 할인 추가 적용 여부 확인 필요")
                )
        else:
            applied_raw = all_chosen
            unapplied_raw = all_unapp
            needs_check.extend(all_needs)
            total_discount = all_disc
            per_idx_discount = all_per_idx
            diff_vs_best = all_disc - bundle_plus_rest
            bundle_alternative = {
                **{k: v for k, v in raw_bundle.items() if k not in ("main_idx", "partner_idx")},
                "diff_vs_best": diff_vs_best,
            }
            needs_check.append(
                {
                    "id": "bundle_alternative_pair",
                    "title": f"단짝 번들가 비교 ({raw_bundle['main_name']} + {raw_bundle['partner_name']})",
                    "category": "다품목·패키지",
                    "discount_amount": raw_bundle["bundle_discount"],
                    "rate_pct": None,
                    "is_max_cap": False,
                    "reason": f"개별 쿠폰+카드 조합이 {diff_vs_best:,}원 더 유리하여 미적용",
                    "period": None,
                    "target_products": [],
                    "matched_models": sorted([raw_bundle["main_model"], raw_bundle["partner_model"]]),
                    "issuers": [],
                    "conditions": [],
                    "source_url": raw_bundle.get("url"),
                    "image_read": False,
                }
            )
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
    seen_need_idx: dict[tuple[Any, Any, Any], int] = {}
    for item in [*needs_check, *(_to_needs_check(c, "중복 적용 여부 확인 필요") for c in unapplied_raw)]:
        clean_it_title = _sanitize_title(item.get("title"))
        item["title"] = clean_it_title
        key = (clean_it_title, item.get("category"), item.get("reason"))
        if key not in seen_need_idx:
            seen_need_idx[key] = len(deduped_needs)
            deduped_needs.append(item)
            continue
        prev = deduped_needs[seen_need_idx[key]]
        prev_models = list(prev.get("matched_models") or [])
        cur_models = list(item.get("matched_models") or [])
        disjoint = bool(prev_models and cur_models and not (set(prev_models) & set(cur_models)))
        prev["matched_models"] = sorted(set(prev_models) | set(cur_models))
        prev["target_products"] = sorted(set(prev.get("target_products") or []) | set(item.get("target_products") or []))
        prev["issuers"] = list(dict.fromkeys([*(prev.get("issuers") or []), *(item.get("issuers") or [])]))
        prev["conditions"] = list(dict.fromkeys([*(prev.get("conditions") or []), *(item.get("conditions") or [])]))[:3]
        if not prev.get("period") and item.get("period"):
            prev["period"] = item.get("period")
        if prev.get("rate_pct") is None and item.get("rate_pct") is not None:
            prev["rate_pct"] = item.get("rate_pct")
        if item.get("is_max_cap"):
            prev["is_max_cap"] = True
        pa, ca = prev.get("discount_amount"), item.get("discount_amount")
        if ca is not None:
            if pa is None:
                prev["discount_amount"] = ca
            elif prev.get("is_max_cap"):
                prev["discount_amount"] = max(pa, ca)
            elif disjoint:
                prev["discount_amount"] = pa + ca
            else:
                prev["discount_amount"] = max(pa, ca)
    needs_check = deduped_needs

    applied_cards = [b for b in applied_benefits if b.get("category") == "카드·결제"]
    top_applied_card = max(applied_cards, key=lambda c: c.get("discount_amount") or 0) if applied_cards else None
    selected_card_summary = {
        "mode": "none" if no_card_mode else ("issuer" if effective_pref_issuer else "auto"),
        "requested_issuer": "NONE" if no_card_mode else effective_pref_issuer,
        "include_affiliate_cards": bool(include_affiliate_cards),
        "applied_card_title": top_applied_card.get("title") if top_applied_card else None,
        "applied_issuers": list(top_applied_card.get("issuers") or []) if top_applied_card else [],
        "is_affiliate_card": bool(top_applied_card.get("is_affiliate_card")) if top_applied_card else False,
        "discount_amount": (top_applied_card.get("discount_amount") or 0) if top_applied_card else 0,
    }

    distinct_model_count = len({m["normalized_sku"] for m in per_model})
    combo_eligible_models = sorted({m["normalized_sku"] for m in per_model if m.get("is_multi_item_eligible")})
    applied_multi_benefits = [b for b in applied_benefits if _is_multi_item_benefit(b)]
    raw_multi_needs = [
        n for n in needs_check
        if n.get("id") != "bundle_alternative_pair"
        and n.get("category") != "구독"
        and "구독" not in str(n.get("title") or "")
        and (
            n.get("category") == "다품목·패키지"
            or "다품목" in str(n.get("title") or "")
            or "단짝 가전" in str(n.get("title") or "")
            or "번들 할인" in str(n.get("title") or "")
        )
    ]
    has_higher_cashback = any((n.get("discount_amount") or 0) >= 6_000_000 for n in raw_multi_needs)
    filtered_multi_needs = [
        n for n in raw_multi_needs
        if not (has_higher_cashback and n.get("id") in ("lg_multi_item_cashback", "lgb_25b276_lgb_lgecom_multifamily_cashback"))
    ] or raw_multi_needs
    filtered_multi_needs.sort(
        key=lambda n: (
            not bool(n.get("matched_models")),
            not bool(n.get("period")),
            -(n.get("discount_amount") or 0),
        )
    )
    available_multi_benefits = filtered_multi_needs[:4]

    norm_eff_issuer = normalize_issuer(effective_pref_issuer) if effective_pref_issuer else ""
    applied_issuers_set = set(selected_card_summary["applied_issuers"])
    easy_pay_active = (
        norm_eff_issuer in EASY_PAY_ISSUERS
        or (bool(applied_issuers_set) and applied_issuers_set.issubset(EASY_PAY_ISSUERS))
    )
    if distinct_model_count >= 2 and len(all_distinct_groups) >= 2 and easy_pay_active:
        multi_note = "간편결제(카카오페이·네이버페이·토스페이) 결제 건은 LGE.COM 다품목 캐시백 합산에서 제외됩니다."
    elif distinct_model_count >= 2 and len(all_distinct_groups) < 2:
        multi_note = "동일 제품군 복수 구매는 다품목 캐시백 대상에서 제외됩니다 (서로 다른 제품군 2종 이상 필요)."
    elif len(all_distinct_groups) >= 2:
        multi_note = "품목·모델 조합별 차등 지급으로 상단 예상가에 미합산되며, LGE.COM 장바구니에서 최종 캐시백·포인트를 확인할 수 있습니다."
    else:
        multi_note = "서로 다른 제품군 2종 이상을 함께 담으면 다품목·번들 혜택을 확인할 수 있습니다."

    multi_item_summary = {
        "distinct_model_count": distinct_model_count,
        "distinct_product_groups": all_distinct_groups,
        "combo_eligible_models": combo_eligible_models,
        "applied_multi_benefits": applied_multi_benefits,
        "available_multi_benefits": available_multi_benefits,
        "note": multi_note,
    }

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
        "bundle_alternative": bundle_alternative,
        "bundle_suggestions": bundle_suggestions,
        "selected_card_summary": selected_card_summary,
        "multi_item_summary": multi_item_summary,
        "per_model": per_model,
        "applied_benefits": applied_benefits,
        "needs_check_benefits": needs_check,
        "fallback_used": fallback_used,
        "error_note": error_note,
        "checked_at": snap.get("generated_at") or health.get("checked_at"),
    }
