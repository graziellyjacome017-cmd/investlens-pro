from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from catalog_and_screener import load_b3_catalog
from macro_and_explainer import get_world_macro_snapshot

_JOB_LOCK = threading.Lock()
_JOB_STARTED = False
_JOB_STATE: dict[str, Any] = {
    "running": False,
    "interval_seconds": 600,
    "cycles_completed": 0,
    "last_run_iso": None,
    "last_run_br": "Ativo",
    "last_error": None,
}


def run_refresh_cycle() -> dict[str, Any]:
    """
    Lightweight refresh cycle: updates B3 catalog (1,637+ assets) and World Macro snapshot
    without hammering Yahoo Finance rate limits on shared cloud IPs.
    Individual stock quotes & fundamentals refresh on-demand every 5 minutes (or via force_refresh).
    """
    try:
        load_b3_catalog(force_refresh=True)
    except Exception:
        pass

    try:
        get_world_macro_snapshot()
    except Exception:
        pass

    now_utc = datetime.now(timezone.utc)
    now_brt = (now_utc - timedelta(hours=3)).strftime("%H:%M:%S")
    _JOB_STATE["cycles_completed"] += 1
    _JOB_STATE["last_run_iso"] = now_utc.isoformat()
    _JOB_STATE["last_run_br"] = f"{now_brt} BRT"
    _JOB_STATE["last_error"] = None
    return dict(_JOB_STATE)


def _worker_loop(interval_seconds: int) -> None:
    time.sleep(20)
    while True:
        try:
            run_refresh_cycle()
        except Exception as exc:
            _JOB_STATE["last_error"] = str(exc)
        time.sleep(interval_seconds)


def start_background_refresh_job(interval_seconds: int = 600) -> dict[str, Any]:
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
