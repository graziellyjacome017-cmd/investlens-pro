from __future__ import annotations

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from analyzer import analyze_stock, get_usd_brl_rate, normalize_ticker

DB_PATH = Path(__file__).resolve().parent / "investlens.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS portfolios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                owner_name TEXT NOT NULL,
                is_primary INTEGER NOT NULL DEFAULT 0,
                avatar_color TEXT NOT NULL DEFAULT 'emerald',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS holdings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                portfolio_id INTEGER NOT NULL,
                ticker TEXT NOT NULL,
                quantity REAL NOT NULL,
                avg_price REAL NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(portfolio_id, ticker),
                FOREIGN KEY(portfolio_id) REFERENCES portfolios(id) ON DELETE CASCADE
            );
            """
        )

        count = conn.execute("SELECT COUNT(*) FROM portfolios").fetchone()[0]
        if count == 0:
            now = datetime.now(timezone.utc).isoformat()
            cur1 = conn.execute(
                "INSERT INTO portfolios (name, owner_name, is_primary, avatar_color, created_at) VALUES (?, ?, ?, ?, ?)",
                ("Minha Carteira Principal", "Você", 1, "emerald", now),
            )
            p1_id = cur1.lastrowid
            seed_p1 = [
                ("PETR4.SA", 200, 33.50),
                ("WEGE3.SA", 120, 38.20),
                ("MXRF11.SA", 600, 9.10),
                ("HGLG11.SA", 35, 156.00),
                ("NVDA", 10, 112.00),
            ]
            for t, qty, avg in seed_p1:
                conn.execute(
                    "INSERT INTO holdings (portfolio_id, ticker, quantity, avg_price, created_at) VALUES (?, ?, ?, ?, ?)",
                    (p1_id, t, qty, avg, now),
                )

            cur2 = conn.execute(
                "INSERT INTO portfolios (name, owner_name, is_primary, avatar_color, created_at) VALUES (?, ?, ?, ?, ?)",
                ("Carteira do Lucas", "Lucas (Amigo)", 0, "sky", now),
            )
            p2_id = cur2.lastrowid
            seed_p2 = [
                ("VALE3.SA", 150, 59.80),
                ("ITUB4.SA", 220, 31.40),
                ("XPML11.SA", 55, 108.50),
                ("AAPL34.SA", 60, 82.00),
            ]
            for t, qty, avg in seed_p2:
                conn.execute(
                    "INSERT INTO holdings (portfolio_id, ticker, quantity, avg_price, created_at) VALUES (?, ?, ?, ?, ?)",
                    (p2_id, t, qty, avg, now),
                )
            conn.commit()


def list_portfolios_basic() -> list[dict[str, Any]]:
    init_db()
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT p.*, COUNT(h.id) AS holdings_count
            FROM portfolios p
            LEFT JOIN holdings h ON h.portfolio_id = p.id
            GROUP BY p.id
            ORDER BY p.is_primary DESC, p.id ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def create_portfolio(name: str, owner_name: str, is_primary: bool = False, avatar_color: str = "sky") -> dict[str, Any]:
    init_db()
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        if is_primary:
            conn.execute("UPDATE portfolios SET is_primary = 0")
        cur = conn.execute(
            "INSERT INTO portfolios (name, owner_name, is_primary, avatar_color, created_at) VALUES (?, ?, ?, ?, ?)",
            (name.strip(), owner_name.strip(), 1 if is_primary else 0, avatar_color, now),
        )
        conn.commit()
        pid = cur.lastrowid
        row = conn.execute("SELECT * FROM portfolios WHERE id = ?", (pid,)).fetchone()
        return dict(row)


def delete_portfolio(portfolio_id: int) -> bool:
    init_db()
    with _connect() as conn:
        cur = conn.execute("DELETE FROM portfolios WHERE id = ?", (portfolio_id,))
        conn.commit()
        return cur.rowcount > 0


def upsert_holding(portfolio_id: int, raw_ticker: str, quantity: float, avg_price: float, mode: str = "set") -> dict[str, Any]:
    init_db()
    if quantity <= 0 or avg_price <= 0:
        raise ValueError("Quantidade e preço médio devem ser maiores que zero.")

    ticker = normalize_ticker(raw_ticker)
    # Validate ticker exists in market
    stock_data = analyze_stock(ticker, period="1mo", include_news=False, include_deep=False)
    canonical_ticker = stock_data["ticker"]

    now = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        existing = conn.execute(
            "SELECT * FROM holdings WHERE portfolio_id = ? AND ticker = ?",
            (portfolio_id, canonical_ticker),
        ).fetchone()

        if existing and mode == "add":
            old_qty = float(existing["quantity"])
            old_avg = float(existing["avg_price"])
            new_qty = old_qty + quantity
            new_avg = ((old_qty * old_avg) + (quantity * avg_price)) / new_qty
            conn.execute(
                "UPDATE holdings SET quantity = ?, avg_price = ? WHERE id = ?",
                (round(new_qty, 6), round(new_avg, 4), existing["id"]),
            )
        elif existing:
            conn.execute(
                "UPDATE holdings SET quantity = ?, avg_price = ? WHERE id = ?",
                (round(quantity, 6), round(avg_price, 4), existing["id"]),
            )
        else:
            conn.execute(
                "INSERT INTO holdings (portfolio_id, ticker, quantity, avg_price, created_at) VALUES (?, ?, ?, ?, ?)",
                (portfolio_id, canonical_ticker, round(quantity, 6), round(avg_price, 4), now),
            )
        conn.commit()
    return get_enriched_portfolio(portfolio_id)


def delete_holding(portfolio_id: int, holding_id: int) -> dict[str, Any]:
    init_db()
    with _connect() as conn:
        conn.execute(
            "DELETE FROM holdings WHERE id = ? AND portfolio_id = ?",
            (holding_id, portfolio_id),
        )
        conn.commit()
    return get_enriched_portfolio(portfolio_id)


def get_enriched_portfolio(portfolio_id: int) -> dict[str, Any]:
    init_db()
    with _connect() as conn:
        p_row = conn.execute("SELECT * FROM portfolios WHERE id = ?", (portfolio_id,)).fetchone()
        if not p_row:
            raise ValueError(f"Carteira {portfolio_id} não encontrada.")
        h_rows = conn.execute(
            "SELECT * FROM holdings WHERE portfolio_id = ? ORDER BY id ASC",
            (portfolio_id,),
        ).fetchall()

    usd_brl = get_usd_brl_rate()
    enriched_holdings: list[dict[str, Any]] = []

    total_invested_brl = 0.0
    total_current_brl = 0.0
    total_annual_divs_brl = 0.0
    weighted_score_num = 0.0

    class_buckets: dict[str, float] = {}

    def _fetch_one(t_sym: str) -> dict[str, Any] | None:
        try:
            return analyze_stock(t_sym, period="3mo", include_news=False, include_deep=False)
        except Exception:
            return None

    tickers_list = [r["ticker"] for r in h_rows]
    fetched_map: dict[str, dict[str, Any] | None] = {}
    if tickers_list:
        with ThreadPoolExecutor(max_workers=min(8, len(tickers_list))) as pool:
            for t_sym, res_data in zip(tickers_list, pool.map(_fetch_one, tickers_list)):
                fetched_map[t_sym] = res_data

    for row in h_rows:
        t = row["ticker"]
        qty = float(row["quantity"])
        avg_p = float(row["avg_price"])
        data = fetched_map.get(t)
        if data is not None:
            curr_p = data["price"] or avg_p
            currency = data["currency"]
            fx = usd_brl if currency == "USD" else 1.0
            div_12m_per_share = data["dividends"]["total_12m"] or 0.0
            dy_current = data["fundamentals"]["dividend_yield_pct"] or 0.0
            yoc_pct = round((div_12m_per_share / avg_p) * 100, 2) if (avg_p > 0 and div_12m_per_share > 0) else dy_current
            score = data["scoring"]["overall_score"]
            verdict = data["scoring"]["verdict"]
            verdict_color = data["scoring"]["verdict_color"]
            asset_class = data["asset_class"]
            company_name = data["company_name"]
            display_ticker = data["display_ticker"]
            graham_p = data["fundamentals"].get("graham_fair_price")
            bazin_p = data["fundamentals"].get("bazin_ceiling_price")
        else:
            curr_p = avg_p
            currency = "BRL" if t.endswith(".SA") else "USD"
            fx = usd_brl if currency == "USD" else 1.0
            div_12m_per_share = 0.0
            dy_current = 0.0
            yoc_pct = 0.0
            score = 50
            verdict = "Neutro"
            verdict_color = "amber"
            asset_class = "Ativo"
            company_name = t
            display_ticker = t.replace(".SA", "")
            graham_p = None
            bazin_p = None

        invested_native = qty * avg_p
        current_native = qty * curr_p
        invested_brl = invested_native * fx
        current_brl = current_native * fx
        profit_brl = current_brl - invested_brl
        profit_pct = round(((curr_p - avg_p) / avg_p) * 100, 2) if avg_p > 0 else 0.0

        annual_divs_brl = (qty * div_12m_per_share) * fx
        if annual_divs_brl == 0 and dy_current > 0:
            annual_divs_brl = current_brl * (dy_current / 100.0)

        total_invested_brl += invested_brl
        total_current_brl += current_brl
        total_annual_divs_brl += annual_divs_brl
        weighted_score_num += score * current_brl
        class_buckets[asset_class] = class_buckets.get(asset_class, 0.0) + current_brl

        enriched_holdings.append(
            {
                "id": row["id"],
                "ticker": t,
                "display_ticker": display_ticker,
                "company_name": company_name,
                "asset_class": asset_class,
                "currency": currency,
                "fx_applied": round(fx, 4),
                "quantity": qty,
                "avg_price": round(avg_p, 2),
                "current_price": round(curr_p, 2),
                "invested_brl": round(invested_brl, 2),
                "current_brl": round(current_brl, 2),
                "profit_brl": round(profit_brl, 2),
                "profit_pct": profit_pct,
                "dy_current_pct": round(dy_current, 2),
                "yoc_pct": round(yoc_pct, 2),
                "annual_dividends_brl": round(annual_divs_brl, 2),
                "score": score,
                "verdict": verdict,
                "verdict_color": verdict_color,
                "graham_fair_price": graham_p,
                "bazin_ceiling_price": bazin_p,
            }
        )

    for h in enriched_holdings:
        h["weight_pct"] = round((h["current_brl"] / total_current_brl) * 100, 2) if total_current_brl > 0 else 0.0

    enriched_holdings.sort(key=lambda x: x["current_brl"], reverse=True)

    total_profit_brl = total_current_brl - total_invested_brl
    total_profit_pct = round((total_profit_brl / total_invested_brl) * 100, 2) if total_invested_brl > 0 else 0.0
    portfolio_yoc_pct = round((total_annual_divs_brl / total_invested_brl) * 100, 2) if total_invested_brl > 0 else 0.0
    portfolio_dy_pct = round((total_annual_divs_brl / total_current_brl) * 100, 2) if total_current_brl > 0 else 0.0
    portfolio_score = int(round(weighted_score_num / total_current_brl)) if total_current_brl > 0 else 0

    allocation_by_class = [
        {
            "name": cls_name,
            "value_brl": round(val, 2),
            "pct": round((val / total_current_brl) * 100, 2) if total_current_brl > 0 else 0.0,
        }
        for cls_name, val in sorted(class_buckets.items(), key=lambda kv: kv[1], reverse=True)
    ]

    # Smart New Contribution Engine ("Onde Aportar Hoje?")
    # Ranks positions that have Score >= 60 and lower current weight or discount vs fair price
    candidates = []
    for h in enriched_holdings:
        if h["score"] >= 58:
            discount_bonus = 12 if (h["graham_fair_price"] and h["current_price"] < h["graham_fair_price"]) else 0
            bazin_bonus = 10 if (h["bazin_ceiling_price"] and h["current_price"] < h["bazin_ceiling_price"]) else 0
            underweight_factor = max(0.5, (28.0 - min(25.0, h["weight_pct"])) / 15.0)
            priority = (h["score"] + discount_bonus + bazin_bonus) * underweight_factor
            candidates.append({**h, "aporte_priority": round(priority, 1)})
    candidates.sort(key=lambda x: x["aporte_priority"], reverse=True)
    top_candidates = candidates[:3]
    sum_prio = sum(c["aporte_priority"] for c in top_candidates) or 1.0
    aporte_plan = [
        {
            "ticker": c["ticker"],
            "display_ticker": c["display_ticker"],
            "asset_class": c["asset_class"],
            "currency": c["currency"],
            "current_price": c["current_price"],
            "fx_applied": c["fx_applied"],
            "score": c["score"],
            "share_pct": round((c["aporte_priority"] / sum_prio) * 100, 1),
            "reason": (
                f"Score {c['score']}/100 • Peso atual {c['weight_pct']:.1f}%"
                + (" • Abaixo de Graham" if (c["graham_fair_price"] and c["current_price"] < c["graham_fair_price"]) else "")
                + (" • Abaixo do Teto Bazin" if (c["bazin_ceiling_price"] and c["current_price"] < c["bazin_ceiling_price"]) else "")
            ),
        }
        for c in top_candidates
    ]

    return {
        "portfolio": dict(p_row),
        "usd_brl_rate": usd_brl,
        "summary": {
            "total_invested_brl": round(total_invested_brl, 2),
            "total_current_brl": round(total_current_brl, 2),
            "total_profit_brl": round(total_profit_brl, 2),
            "total_profit_pct": total_profit_pct,
            "annual_dividends_brl": round(total_annual_divs_brl, 2),
            "monthly_dividends_brl": round(total_annual_divs_brl / 12.0, 2),
            "portfolio_dy_pct": portfolio_dy_pct,
            "portfolio_yoc_pct": portfolio_yoc_pct,
            "quality_score": portfolio_score,
            "assets_count": len(enriched_holdings),
            "classes_count": len(allocation_by_class),
        },
        "allocation_by_class": allocation_by_class,
        "holdings": enriched_holdings,
        "smart_aporte_plan": aporte_plan,
    }


def get_friends_leaderboard() -> list[dict[str, Any]]:
    portfolios = list_portfolios_basic()
    board: list[dict[str, Any]] = []
    for p in portfolios:
        try:
            enriched = get_enriched_portfolio(p["id"])
            s = enriched["summary"]
            best_asset = None
            if enriched["holdings"]:
                best_h = max(enriched["holdings"], key=lambda h: h["profit_pct"])
                best_asset = f"{best_h['display_ticker']} ({best_h['profit_pct']:+.1f}%)"
            board.append(
                {
                    "id": p["id"],
                    "name": p["name"],
                    "owner_name": p["owner_name"],
                    "is_primary": bool(p["is_primary"]),
                    "avatar_color": p["avatar_color"],
                    "total_current_brl": s["total_current_brl"],
                    "total_invested_brl": s["total_invested_brl"],
                    "total_profit_brl": s["total_profit_brl"],
                    "total_profit_pct": s["total_profit_pct"],
                    "portfolio_yoc_pct": s["portfolio_yoc_pct"],
                    "monthly_dividends_brl": s["monthly_dividends_brl"],
                    "quality_score": s["quality_score"],
                    "assets_count": s["assets_count"],
                    "classes_count": s["classes_count"],
                    "best_asset": best_asset or "—",
                }
            )
        except Exception:
            continue

    # Rank primarily by total profitability %, tie-break by quality_score
    board.sort(key=lambda x: (x["total_profit_pct"], x["quality_score"]), reverse=True)
    return board
