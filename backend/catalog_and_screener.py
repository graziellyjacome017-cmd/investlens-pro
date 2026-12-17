from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

import httpx
import yfinance as yf

CATALOG_CACHE_FILE = Path(__file__).resolve().parent / "b3_catalog_cache.json"
CATALOG_TTL_SECONDS = 1800  # 30 minutes

_MEM_CATALOG: dict[str, Any] = {"ts": 0.0, "items": [], "by_ticker": {}}
_YF_SEARCH_CACHE: dict[str, tuple[float, list[dict[str, Any]]]] = {}


def _map_brapi_class(item: dict[str, Any]) -> str:
    t = (item.get("type") or "").lower()
    st = (item.get("subType") or "").lower()
    stock = (item.get("stock") or "").upper()

    if st == "fii":
        return "FII"
    if st == "fi-agro":
        return "Fiagro"
    if st == "fi-infra":
        return "FI-Infra"
    if st == "etf":
        return "ETF"
    if t == "bdr" or st == "bdr":
        return "BDR"
    if t == "fund":
        return "FII" if stock.endswith("11") else "Fundo B3"
    return "Ação B3"


def load_b3_catalog(force_refresh: bool = False) -> list[dict[str, Any]]:
    now = time.time()
    if not force_refresh and _MEM_CATALOG["items"] and (now - _MEM_CATALOG["ts"] < CATALOG_TTL_SECONDS):
        return _MEM_CATALOG["items"]

    # Try disk cache first if fresh
    if not force_refresh and CATALOG_CACHE_FILE.exists():
        try:
            age = now - CATALOG_CACHE_FILE.stat().st_mtime
            if age < CATALOG_TTL_SECONDS:
                cached_items = json.loads(CATALOG_CACHE_FILE.read_text(encoding="utf-8"))
                if isinstance(cached_items, list) and len(cached_items) > 100:
                    _MEM_CATALOG["ts"] = now
                    _MEM_CATALOG["items"] = cached_items
                    _MEM_CATALOG["by_ticker"] = {x["display_symbol"]: x for x in cached_items}
                    return cached_items
        except Exception:
            pass

    # Fetch live 2,000+ B3 catalog from Brapi public list endpoint
    items: list[dict[str, Any]] = []
    try:
        with httpx.Client(timeout=10.0, follow_redirects=True) as client:
            resp = client.get("https://brapi.dev/api/quote/list")
            if resp.status_code == 200:
                raw_stocks = resp.json().get("stocks") or []
                for s in raw_stocks:
                    code = (s.get("stock") or "").strip().upper()
                    if not code:
                        continue
                    # Skip fractional tickers ending in F unless explicitly searched
                    if len(code) >= 6 and code.endswith("F") and code[:-1].isalnum() and code[-2].isdigit():
                        continue
                    asset_class = _map_brapi_class(s)
                    items.append(
                        {
                            "symbol": f"{code}.SA",
                            "display_symbol": code,
                            "name": (s.get("name") or code).strip(),
                            "asset_class": asset_class,
                            "exchange": "B3",
                            "sector": s.get("sector") or asset_class,
                            "subsector": s.get("subsector") or "",
                            "price": s.get("close"),
                            "change_pct": s.get("change"),
                            "volume": s.get("volume") or 0,
                            "market_cap": s.get("market_cap"),
                            "logo": s.get("logo") or "",
                            "currency": "BRL",
                        }
                    )
    except Exception:
        pass

    # Fallback to disk cache even if older when offline
    if not items and CATALOG_CACHE_FILE.exists():
        try:
            items = json.loads(CATALOG_CACHE_FILE.read_text(encoding="utf-8"))
        except Exception:
            items = []

    if items:
        _MEM_CATALOG["ts"] = now
        _MEM_CATALOG["items"] = items
        _MEM_CATALOG["by_ticker"] = {x["display_symbol"]: x for x in items}
        try:
            CATALOG_CACHE_FILE.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    return items


def get_b3_catalog_metadata(ticker: str) -> dict[str, Any] | None:
    load_b3_catalog()
    clean = ticker.upper().replace(".SA", "")
    return _MEM_CATALOG["by_ticker"].get(clean)


def universal_search(query: str, limit: int = 16) -> list[dict[str, Any]]:
    q = (query or "").strip()
    if not q:
        return []
    q_lower = q.lower()
    q_upper = q.upper().replace(".SA", "")

    catalog = load_b3_catalog()
    b3_matches: list[tuple[int, float, dict[str, Any]]] = []

    for item in catalog:
        disp = item["display_symbol"]
        name_l = item["name"].lower()
        sub_l = (item.get("subsector") or "").lower()
        cls_l = item["asset_class"].lower()

        if disp == q_upper:
            prio = 0
        elif disp.startswith(q_upper):
            prio = 1
        elif q_lower in disp.lower():
            prio = 2
        elif name_l.startswith(q_lower):
            prio = 3
        elif q_lower in name_l:
            prio = 4
        elif q_lower in sub_l or q_lower == cls_l:
            prio = 5
        else:
            continue

        vol = float(item.get("volume") or 0)
        b3_matches.append((prio, -vol, item))

    b3_matches.sort(key=lambda x: (x[0], x[1]))
    results: list[dict[str, Any]] = [m[2] for m in b3_matches[:limit]]
    seen_symbols = {r["symbol"] for r in results}

    # Also query Yahoo Finance global search for international stocks, REITs, ETFs, Crypto, or unlisted B3
    now = time.time()
    yf_items: list[dict[str, Any]] = []
    if q_lower in _YF_SEARCH_CACHE and (now - _YF_SEARCH_CACHE[q_lower][0] < 300):
        yf_items = _YF_SEARCH_CACHE[q_lower][1]
    else:
        queries_to_try = [q]
        if re.match(r"^[A-Z]{4}\d{1,2}$", q_upper):
            queries_to_try.append(f"{q_upper}.SA")
        seen_yf: set[str] = set()
        for q_try in queries_to_try:
            try:
                s_obj = yf.Search(q_try, max_results=10)
                for quote in getattr(s_obj, "quotes", []) or []:
                    sym = (quote.get("symbol") or "").upper()
                    qt = (quote.get("quoteType") or "").upper()
                    if not sym or sym in seen_yf or qt not in {"EQUITY", "ETF", "MUTUALFUND", "CRYPTOCURRENCY", "INDEX"}:
                        continue
                    seen_yf.add(sym)
                    name = quote.get("longname") or quote.get("shortname") or sym
                    exch = quote.get("exchDisp") or quote.get("exchange") or "Global"
                    if qt == "CRYPTOCURRENCY" or sym.endswith("-USD"):
                        ac = "Cripto"
                    elif qt == "ETF":
                        ac = "ETF Global" if not sym.endswith(".SA") else "ETF"
                    elif sym.endswith(".SA") and sym.replace(".SA", "").endswith("11"):
                        ac = "FII / Fundo B3"
                    elif sym.endswith(".SA"):
                        ac = "Ação B3"
                    else:
                        ac = "Internacional"
                    yf_items.append(
                        {
                            "symbol": sym,
                            "display_symbol": sym.replace(".SA", ""),
                            "name": name,
                            "asset_class": ac,
                            "exchange": exch,
                            "sector": quote.get("sectorDisp") or ac,
                            "subsector": quote.get("industryDisp") or "",
                            "price": None,
                            "change_pct": None,
                            "volume": 0,
                            "market_cap": None,
                            "logo": "",
                            "currency": "BRL" if sym.endswith(".SA") else "USD",
                        }
                    )
            except Exception:
                pass
        _YF_SEARCH_CACHE[q_lower] = (now, yf_items)

    # Interleave exact global ticker matches at the top (e.g., NVDA, AAPL, O, VOO)
    merged: list[dict[str, Any]] = []
    for y_item in yf_items:
        if y_item["display_symbol"] == q_upper and y_item["symbol"] not in seen_symbols:
            merged.append(y_item)
            seen_symbols.add(y_item["symbol"])

    for b_item in results:
        merged.append(b_item)

    for y_item in yf_items:
        if y_item["symbol"] not in seen_symbols:
            merged.append(y_item)
            seen_symbols.add(y_item["symbol"])

    # Always guarantee direct yfinance lookup when user types any valid ticker code (B3 or Global)
    if re.match(r"^[A-Z0-9\-\.]{2,12}$", q_upper):
        if re.match(r"^[A-Z]{4}\d{1,2}$", q_upper):
            direct_sa = f"{q_upper}.SA"
            if direct_sa not in seen_symbols:
                merged.insert(
                    0,
                    {
                        "symbol": direct_sa,
                        "display_symbol": q_upper,
                        "name": f"Buscar direto no Yahoo Finance ({direct_sa})",
                        "asset_class": "FII / B3" if q_upper.endswith("11") else "BDR" if q_upper[-2:] in {"31", "32", "33", "34", "35", "39"} else "Ação B3",
                        "exchange": "B3 (yfinance)",
                        "sector": "Busca Direta",
                        "subsector": "",
                        "price": None,
                        "change_pct": None,
                        "volume": 0,
                        "market_cap": None,
                        "logo": "",
                        "currency": "BRL",
                    },
                )
                seen_symbols.add(direct_sa)
        elif q_upper not in seen_symbols and f"{q_upper}.SA" not in seen_symbols:
            merged.append(
                {
                    "symbol": q_upper,
                    "display_symbol": q_upper,
                    "name": f"Buscar código direto no Yahoo Finance ({q_upper})",
                    "asset_class": "Internacional",
                    "exchange": "Global (yfinance)",
                    "sector": "Busca Direta",
                    "subsector": "",
                    "price": None,
                    "change_pct": None,
                    "volume": 0,
                    "market_cap": None,
                    "logo": "",
                    "currency": "USD",
                }
            )

    return merged[:limit]


def explore_market_catalog(
    category: str = "all",
    search: str = "",
    sort_by: str = "volume",
    page: int = 1,
    page_size: int = 36,
) -> dict[str, Any]:
    catalog = load_b3_catalog()

    cat_map = {
        "stocks": {"Ação B3"},
        "fiis": {"FII", "Fiagro", "FI-Infra"},
        "fii_only": {"FII"},
        "fiagros": {"Fiagro", "FI-Infra"},
        "bdrs": {"BDR"},
        "etfs": {"ETF"},
    }

    filtered = catalog
    if category in cat_map:
        allowed = cat_map[category]
        filtered = [x for x in filtered if x["asset_class"] in allowed]

    q = (search or "").strip().lower()
    if q:
        filtered = [
            x
            for x in filtered
            if q in x["display_symbol"].lower()
            or q in x["name"].lower()
            or q in (x.get("subsector") or "").lower()
            or q in (x.get("sector") or "").lower()
        ]

    if sort_by == "change_desc":
        filtered = sorted(filtered, key=lambda x: float(x.get("change_pct") or -9999), reverse=True)
    elif sort_by == "change_asc":
        filtered = sorted(filtered, key=lambda x: float(x.get("change_pct") or 9999))
    elif sort_by == "market_cap":
        filtered = sorted(filtered, key=lambda x: float(x.get("market_cap") or 0), reverse=True)
    else:
        filtered = sorted(filtered, key=lambda x: float(x.get("volume") or 0), reverse=True)

    total = len(filtered)
    start = max(0, (page - 1) * page_size)
    end = start + page_size

    # Counts per asset class across entire B3 catalog
    counts: dict[str, int] = {"all": len(catalog), "stocks": 0, "fiis": 0, "bdrs": 0, "etfs": 0}
    for x in catalog:
        ac = x["asset_class"]
        if ac == "Ação B3":
            counts["stocks"] += 1
        elif ac in {"FII", "Fiagro", "FI-Infra"}:
            counts["fiis"] += 1
        elif ac == "BDR":
            counts["bdrs"] += 1
        elif ac == "ETF":
            counts["etfs"] += 1

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
        "catalog_counts": counts,
        "items": filtered[start:end],
    }
