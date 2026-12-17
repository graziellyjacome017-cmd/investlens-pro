from __future__ import annotations

import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from analyzer import analyze_stock, get_usd_brl_rate, normalize_ticker

DB_PATH = Path(__file__).resolve().parent / "investlens.db"


def _get_database_url() -> str:
    # 1. Check standard environment variable
    env_url = (os.environ.get("DATABASE_URL") or "").strip()
    if env_url:
        return env_url
    # 2. Check Streamlit Cloud Secrets if running inside Streamlit
    try:
        import streamlit as st

        sec_url = str(st.secrets.get("DATABASE_URL", "")).strip()
        if sec_url:
            return sec_url
    except Exception:
        pass
    return ""


def is_postgres_enabled() -> bool:
    url = _get_database_url().lower()
    return url.startswith("postgres://") or url.startswith("postgresql://")


def get_storage_status() -> dict[str, Any]:
    if is_postgres_enabled():
        return {
            "engine": "PostgreSQL (Nuvem Permanente)",
            "persistent": True,
        }
    return {
        "engine": "SQLite Local (Temporário na Nuvem)",
        "persistent": False,
    }


class _DBWrapper:
    """Thin unified wrapper supporting both PostgreSQL (psycopg3) and SQLite3."""

    def __init__(self, conn: Any, is_pg: bool) -> None:
        self.conn = conn
        self.is_pg = is_pg

    def _sql(self, query: str) -> str:
        if self.is_pg:
            return query.replace("?", "%s")
        return query

    def execute(self, query: str, params: tuple[Any, ...] = ()) -> Any:
        q = self._sql(query)
        if self.is_pg:
            cur = self.conn.cursor()
            cur.execute(q, params)
            return cur
        return self.conn.execute(q, params)

    def fetchall(self, query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        cur = self.execute(query, params)
        rows = cur.fetchall()
        if self.is_pg:
            cols = [desc[0] for desc in cur.description]
            return [dict(zip(cols, r)) for r in rows]
        return [dict(r) for r in rows]

    def fetchone(self, query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        cur = self.execute(query, params)
        row = cur.fetchone()
        if row is None:
            return None
        if self.is_pg:
            cols = [desc[0] for desc in cur.description]
            return dict(zip(cols, row))
        return dict(row)

    def commit(self) -> None:
        self.conn.commit()


@contextmanager
def _connect() -> Iterator[_DBWrapper]:
    if is_postgres_enabled():
        import psycopg

        url = _get_database_url()
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://") :]
        conn = psycopg.connect(url)
        try:
            yield _DBWrapper(conn, is_pg=True)
        finally:
            conn.close()
    else:
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield _DBWrapper(conn, is_pg=False)
        finally:
            conn.close()


def init_db() -> None:
    with _connect() as db:
        if db.is_pg:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS portfolios (
                    id SERIAL PRIMARY KEY,
                    name TEXT NOT NULL,
                    owner_name TEXT NOT NULL,
                    is_primary INTEGER NOT NULL DEFAULT 0,
                    avatar_color TEXT NOT NULL DEFAULT 'emerald',
                    created_at TEXT NOT NULL
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS holdings (
                    id SERIAL PRIMARY KEY,
                    portfolio_id INTEGER NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    ticker TEXT NOT NULL,
                    quantity DOUBLE PRECISION NOT NULL,
                    avg_price DOUBLE PRECISION NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(portfolio_id, ticker)
                )
                """
            )
        else:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS portfolios (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    owner_name TEXT NOT NULL,
                    is_primary INTEGER NOT NULL DEFAULT 0,
                    avatar_color TEXT NOT NULL DEFAULT 'emerald',
                    created_at TEXT NOT NULL
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS holdings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portfolio_id INTEGER NOT NULL,
                    ticker TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    avg_price REAL NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(portfolio_id, ticker),
                    FOREIGN KEY(portfolio_id) REFERENCES portfolios(id) ON DELETE CASCADE
                )
                """
            )

        row_cnt = db.fetchone("SELECT COUNT(*) AS cnt FROM portfolios")
        count = int(row_cnt["cnt"]) if row_cnt else 0
        if count == 0:
            now = datetime.now(timezone.utc).isoformat()
            db.execute(
                "INSERT INTO portfolios (name, owner_name, is_primary, avatar_color, created_at) VALUES (?, ?, ?, ?, ?)",
                ("Minha Carteira", "Você", 1, "emerald", now),
            )
        db.commit()


def list_portfolios_basic() -> list[dict[str, Any]]:
    init_db()
    with _connect() as db:
        return db.fetchall(
            """
            SELECT p.id, p.name, p.owner_name, p.is_primary, p.avatar_color, p.created_at,
                   COUNT(h.id) AS holdings_count
            FROM portfolios p
            LEFT JOIN holdings h ON h.portfolio_id = p.id
            GROUP BY p.id, p.name, p.owner_name, p.is_primary, p.avatar_color, p.created_at
            ORDER BY p.is_primary DESC, p.id ASC
            """
        )


def create_portfolio(name: str, owner_name: str, is_primary: bool = False, avatar_color: str = "sky") -> dict[str, Any]:
    init_db()
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as db:
        if is_primary:
            db.execute("UPDATE portfolios SET is_primary = 0")
        if db.is_pg:
            row = db.fetchone(
                "INSERT INTO portfolios (name, owner_name, is_primary, avatar_color, created_at) VALUES (?, ?, ?, ?, ?) RETURNING *",
                (name.strip(), owner_name.strip(), 1 if is_primary else 0, avatar_color, now),
            )
            db.commit()
            return row or {}
        cur = db.execute(
            "INSERT INTO portfolios (name, owner_name, is_primary, avatar_color, created_at) VALUES (?, ?, ?, ?, ?)",
            (name.strip(), owner_name.strip(), 1 if is_primary else 0, avatar_color, now),
        )
        db.commit()
        pid = cur.lastrowid
        return db.fetchone("SELECT * FROM portfolios WHERE id = ?", (pid,)) or {}


def delete_portfolio(portfolio_id: int) -> bool:
    init_db()
    with _connect() as db:
        cur = db.execute("DELETE FROM portfolios WHERE id = ?", (portfolio_id,))
        db.commit()
        return (cur.rowcount or 0) > 0


def upsert_holding(portfolio_id: int, raw_ticker: str, quantity: float, avg_price: float, mode: str = "set") -> dict[str, Any]:
    init_db()
    if quantity <= 0 or avg_price <= 0:
        raise ValueError("Quantidade e preço médio devem ser maiores que zero.")

    ticker = normalize_ticker(raw_ticker)
    stock_data = analyze_stock(ticker, period="1mo", include_news=False, include_deep=False)
    canonical_ticker = stock_data["ticker"]

    now = datetime.now(timezone.utc).isoformat()
    with _connect() as db:
        existing = db.fetchone(
            "SELECT * FROM holdings WHERE portfolio_id = ? AND ticker = ?",
            (portfolio_id, canonical_ticker),
        )

        if existing and mode == "add":
            old_qty = float(existing["quantity"])
            old_avg = float(existing["avg_price"])
            new_qty = old_qty + quantity
            new_avg = ((old_qty * old_avg) + (quantity * avg_price)) / new_qty
            db.execute(
                "UPDATE holdings SET quantity = ?, avg_price = ? WHERE id = ?",
                (round(new_qty, 6), round(new_avg, 4), existing["id"]),
            )
        elif existing:
            db.execute(
                "UPDATE holdings SET quantity = ?, avg_price = ? WHERE id = ?",
                (round(quantity, 6), round(avg_price, 4), existing["id"]),
            )
        else:
            db.execute(
                "INSERT INTO holdings (portfolio_id, ticker, quantity, avg_price, created_at) VALUES (?, ?, ?, ?, ?)",
                (portfolio_id, canonical_ticker, round(quantity, 6), round(avg_price, 4), now),
            )
        db.commit()
    return get_enriched_portfolio(portfolio_id)


def delete_holding(portfolio_id: int, holding_id: int) -> dict[str, Any]:
    init_db()
    with _connect() as db:
        db.execute(
            "DELETE FROM holdings WHERE id = ? AND portfolio_id = ?",
            (holding_id, portfolio_id),
        )
        db.commit()
    return get_enriched_portfolio(portfolio_id)


def get_enriched_portfolio(portfolio_id: int) -> dict[str, Any]:
    init_db()
    with _connect() as db:
        p_row = db.fetchone("SELECT * FROM portfolios WHERE id = ?", (portfolio_id,))
        if not p_row:
            raise ValueError(f"Carteira {portfolio_id} não encontrada.")
        h_rows = db.fetchall(
            "SELECT * FROM holdings WHERE portfolio_id = ? ORDER BY id ASC",
            (portfolio_id,),
        )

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

        invested_brl = (qty * avg_p) * fx
        current_brl = (qty * curr_p) * fx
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
        "portfolio": p_row,
        "storage": get_storage_status(),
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

    board.sort(key=lambda x: (x["total_profit_pct"], x["quality_score"]), reverse=True)
    return board
