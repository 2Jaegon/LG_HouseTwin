"""Shared catalogue names and identifiers for browsing and conversation.

Lookup is not an installation or purchase verdict. Existing catalogue filters remain
explicit; only a requested exact-model lookup can ignore the active room/category.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

from .ai_products import CATEGORY_WORDS
from .models import Product


def normalize_query(value: object) -> str:
    """Ignore Unicode width, case and spacing, without conflating SKU punctuation."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(value or "")).casefold())


def _aliases(value: object) -> list[str]:
    if not isinstance(value, str):
        return []
    return [x.strip() for x in re.split(r"[,|;\n]", value) if x.strip()]


def category_metadata(products: Iterable[Product] = ()) -> list[dict]:
    """Actual categories plus their existing shared names; new data needs no code list.

    A future category can register its display name/aliases in Product.options as
    category_label/category_aliases. With no products, return the shared registry.
    """
    common = {cat: (label, aliases) for cat, label, aliases in CATEGORY_WORDS}
    products = list(products)
    ids = list(dict.fromkeys(p.category for p in products)) if products else list(common)
    rows = {}
    for cat in ids:
        label, aliases = common.get(cat, (cat, ()))
        rows[cat] = {"id": cat, "label": label, "aliases": list(dict.fromkeys((cat, label, *aliases)))}
    for p in products:
        row = rows[p.category]
        label = p.options.get("category_label") or p.options.get("category_name")
        if isinstance(label, str) and label.strip():
            row["label"] = label.strip()
            row["aliases"].append(label.strip())
        row["aliases"].extend(_aliases(p.options.get("category_aliases")))
        row["aliases"] = list(dict.fromkeys(row["aliases"]))
    return list(rows.values())


def _spaced_pattern(value: str) -> str:
    # Match in the original text so the parser can associate each span with its clause.
    return r"\s*".join(re.escape(c) for c in unicodedata.normalize("NFKC", value) if not c.isspace())


def category_mentions(text: str, products: Iterable[Product] = ()) -> list[tuple[int, int, str]]:
    aliases = {normalize_query(alias): row["id"] for row in category_metadata(products) for alias in row["aliases"]}
    if not aliases or not text:
        return []
    words = sorted(aliases, key=len, reverse=True)
    patterns = [(_spaced_pattern(w) if not w.isascii() else r"(?<![A-Za-z0-9])" + _spaced_pattern(w) + r"(?![A-Za-z0-9])") for w in words]
    pattern = re.compile("|".join(patterns), re.I)
    return [(m.start(), m.end(), aliases[normalize_query(m.group())]) for m in pattern.finditer(text)]


def categories_in_text(text: str, products: Iterable[Product] = ()) -> list[str]:
    return list(dict.fromkeys(cat for _, _, cat in category_mentions(text, products)))


def _identifiers(product: Product) -> list[str]:
    return list(dict.fromkeys(str(x) for x in (product.sku, product.options.get("sales_code"),
        product.options.get("model_code"), *_aliases(product.options.get("aliases")),
        *_aliases(product.options.get("search_aliases"))) if x))


def model_matches_in_text(text: str, products: Iterable[Product]) -> list[Product]:
    """Resolve registered identifiers in order, retaining shared-code color variants."""
    if not text:
        return []
    by_key = {}
    for p in products:
        for key in _identifiers(p):
            by_key.setdefault(normalize_query(key), []).append(p)
    if not by_key:
        return []
    words = sorted(by_key, key=len, reverse=True)
    pattern = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(_spaced_pattern(w) for w in words) + r")(?![A-Za-z0-9])", re.I)
    out, seen = [], set()
    for match in pattern.finditer(text):
        key = normalize_query(match.group())
        for p in sorted(by_key[key], key=lambda p: normalize_query(p.sku) != key):
            if p.sku not in seen:
                seen.add(p.sku)
                out.append(p)
    return out


def query_products(products: Iterable[Product], query: str | None = None, category: str | None = None,
                   zone: str | None = None, install_type: str | None = None, *,
                   global_model_query: bool = False) -> list[Product]:
    products = list(products)
    q = normalize_query(query)
    identifiers = {p.sku: [normalize_query(x) for x in _identifiers(p)] for p in products} if q else {}
    exact_model = bool(q and any(q in keys for keys in identifiers.values()))
    out = products if global_model_query and exact_model else [p for p in products
        if (not category or p.category == category) and (not zone or zone in p.zone_fit)
        and (not install_type or p.install_type == install_type)]
    if not q:
        return out
    metadata = category_metadata(products)
    category_keys = {row["id"]: [normalize_query(a) for a in row["aliases"]] for row in metadata}
    exact_categories = {cat for cat, aliases in category_keys.items() if q in aliases}
    if exact_categories and not exact_model:
        return [p for p in out if p.category in exact_categories]
    tokens = [normalize_query(t) for t in re.split(r"\s+", (query or "").strip()) if t]
    found = []
    for p in out:
        names = [normalize_query(p.name), *identifiers[p.sku], *category_keys[p.category],
                 *(normalize_query(c.color) for c in p.cmf_options if c.color)]
        if q not in identifiers[p.sku] and not any(q in name for name in names) and not all(any(t in name for name in names) for t in tokens):
            continue
        rank = 0 if q == normalize_query(p.sku) else 1 if q in identifiers[p.sku] else 2 if q == normalize_query(p.name) else 3
        found.append((rank, p))
    return [p for _, p in sorted(found, key=lambda row: row[0])]
