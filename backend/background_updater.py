from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from typing import Any

from analyzer import analyze_stock
from catalog_and_screener import load_b3_catalog
from macro_and_explainer import get_world_macro_snapshot
from portfolios_db import list_portfolios_basic, _connect

_JOB_LOCK = threading.Lock()
_JOB_STARTED = False
_JOB_STATE: dict[str, Any] = {
    "running": False,
    "interval_seconds": 300,
    "cycles_completed": 0,
    "last_run_iso": None,
    "last_run_br": "Iniciando...",
    "last_error": None,
    "tracked_tickers": [],
}


def _collect_tracked_tickers() -> list[str]:
    tickers = {"PETR4.SA", "WEGE3.SA", "VALE3.SA", "MXRF11.SA", "NVDA", "AAPL"}
    try:
        with _connect() as conn:
            rows = conn.execute("SELECT DISTINCT ticker FROM holdings").fetchall()
            for r in rows:
                if r["ticker"]:
                    tickers.add(r["ticker"])
    except Exception:
        pass
    return sorted(tickers)[:16]


def run_refresh_cycle() -> dict[str, Any]:
    """Executes one full background refresh cycle of B3 catalog, macro radar, and tracked assets."""
    try:
        load_b3_catalog(force_refresh=True)
    except Exception:
        pass

    try:
        get_world_macro_snapshot()
    except Exception:
        pass

    tracked = _collect_tracked_tickers()
    for tk in tracked:
        try:
            analyze_stock(tk, period="1y", include_news=True, include_deep=True, force_refresh=True)
        except Exception:
            continue

    now_utc = datetime.now(timezone.utc)
    now_local = datetime.now().strftime("%H:%M:%S")
    _JOB_STATE["cycles_completed"] += 1
    _JOB_STATE["last_run_iso"] = now_utc.isoformat()
    _JOB_STATE["last_run_br"] = now_local
    _JOB_STATE["tracked_tickers"] = tracked
    _JOB_STATE["last_error"] = None
    return dict(_JOB_STATE)


def _worker_loop(interval_seconds: int) -> None:
    # Brief initial delay so app startup stays instantaneous
    time.sleep(8)
    while True:
        try:
            run_refresh_cycle()
        except Exception as exc:
            _JOB_STATE["last_error"] = str(exc)
        time.sleep(interval_seconds)


def start_background_refresh_job(interval_seconds: int = 300) -> dict[str, Any]:
    global _JOB_STARTED
    with _JOB_LOCK:
        if _JOB_STARTED:
            return dict(_JOB_STATE)
        _JOB_STARTED = True
        _JOB_STATE["running"] = True
        _JOB_STATE["interval_seconds"] = interval_seconds
        t = threading.Thread(
            target=_worker_loop,
            args=(interval_seconds,),
            daemon=True,
            name="investlens-market-refresh-job",
        )
        t.start()
    return dict(_JOB_STATE)


def get_job_status() -> dict[str, Any]:
    return dict(_JOB_STATE)
