from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from analyzer import analyze_stock, get_market_ranking, search_assets
from background_updater import get_job_status, run_refresh_cycle, start_background_refresh_job
from catalog_and_screener import explore_market_catalog, load_b3_catalog
from portfolios_db import (
    create_portfolio,
    delete_holding,
    delete_portfolio,
    get_enriched_portfolio,
    get_friends_leaderboard,
    init_db,
    list_portfolios_basic,
    upsert_holding,
)
from report_auditor import ask_financial_ai, audit_company_evolution, extract_text_from_upload

app = FastAPI(
    title="InvestLens INSTITUTIONAL — Todos os Ativos, Leitor de Relatórios PDF, Macro Mundial & IA",
    version="4.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreatePortfolioPayload(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    owner_name: str = Field(..., min_length=1, max_length=60)
    is_primary: bool = False
    avatar_color: str = "sky"


class UpsertHoldingPayload(BaseModel):
    ticker: str = Field(..., min_length=1, max_length=20)
    quantity: float = Field(..., gt=0)
    avg_price: float = Field(..., gt=0)
    mode: str = Field(default="set", pattern="^(set|add)$")


class AIAskPayload(BaseModel):
    ticker: str = Field(..., min_length=1, max_length=24)
    question: str = Field(..., min_length=2, max_length=1000)
    report_text: str = ""


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    load_b3_catalog()
    start_background_refresh_job(interval_seconds=300)


@app.get("/api/health")
def health() -> dict[str, Any]:
    cat = load_b3_catalog()
    return {
        "status": "ok",
        "version": "4.0.0",
        "b3_catalog_assets": len(cat),
        "llm_configured": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
        "refresh_job": get_job_status(),
    }


@app.post("/api/job/refresh-now")
def trigger_refresh_job_now() -> dict[str, Any]:
    return run_refresh_cycle()


@app.get("/api/search")
def search_endpoint(
    q: str = Query(default="", min_length=1, max_length=60),
    limit: int = Query(default=16, ge=1, le=30),
) -> dict[str, Any]:
    items = search_assets(query=q, limit=limit)
    return {"query": q, "count": len(items), "items": items}


@app.get("/api/explorer")
def explorer_endpoint(
    category: str = Query(default="all", pattern="^(all|stocks|fiis|fiagros|bdrs|etfs)$"),
    search: str = Query(default="", max_length=60),
    sort: str = Query(default="volume", pattern="^(volume|change_desc|change_asc|market_cap)$"),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=36, ge=6, le=100),
) -> dict[str, Any]:
    return explore_market_catalog(
        category=category,
        search=search,
        sort_by=sort,
        page=page,
        page_size=page_size,
    )


@app.get("/api/analyze/{ticker}")
def analyze_endpoint(
    ticker: str,
    period: str = Query(default="1y", pattern="^(1mo|3mo|6mo|1y|2y|5y)$"),
    force_refresh: bool = Query(default=False),
) -> dict[str, Any]:
    try:
        return analyze_stock(
            raw_ticker=ticker,
            period=period,
            include_news=True,
            include_deep=True,
            force_refresh=force_refresh,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Erro ao analisar {ticker}: {exc}") from exc


@app.post("/api/reports/analyze")
async def analyze_uploaded_report_endpoint(
    ticker: str = Form(...),
    pasted_text: str = Form(default=""),
    file: UploadFile | None = File(default=None),
) -> dict[str, Any]:
    try:
        stock_bundle = analyze_stock(raw_ticker=ticker, period="1y", include_news=True, include_deep=True)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Erro ao carregar base de {ticker}: {exc}") from exc

    extracted_text = pasted_text or ""
    filename_label = ""
    pages_read = 0

    if file is not None and file.filename:
        raw_bytes = await file.read()
        if len(raw_bytes) > 25 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Arquivo excede o limite de 25 MB.")
        doc_text, pages_read = extract_text_from_upload(file.filename, raw_bytes)
        extracted_text = (doc_text + "\n" + extracted_text).strip()
        filename_label = file.filename

    audit_res = audit_company_evolution(
        stock_bundle=stock_bundle,
        report_text=extracted_text,
        report_filename=filename_label,
    )
    audit_res["pages_read"] = pages_read
    audit_res["characters_analyzed"] = len(extracted_text)
    audit_res["preview_text"] = extracted_text[:1500] if extracted_text else ""
    return audit_res


@app.post("/api/ai/ask")
def ask_ai_endpoint(payload: AIAskPayload) -> dict[str, Any]:
    try:
        stock_bundle = analyze_stock(raw_ticker=payload.ticker, period="1y", include_news=True, include_deep=True)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    custom_audit = (
        audit_company_evolution(stock_bundle, report_text=payload.report_text, report_filename="Relatório Ativo")
        if payload.report_text.strip()
        else stock_bundle.get("evolution_audit")
    )
    return ask_financial_ai(
        question=payload.question,
        stock_bundle=stock_bundle,
        macro_cross=stock_bundle.get("macro_and_explainer"),
        last_report_audit=custom_audit,
    )


@app.get("/api/ranking")
def ranking_endpoint(
    category: str = Query(default="all", pattern="^(all|b3|fiis|bdrs|global|etfs)$"),
) -> dict[str, Any]:
    items = get_market_ranking(category=category)
    return {"category": category, "count": len(items), "items": items}


@app.get("/api/compare")
def compare_endpoint(
    tickers: str = Query(default="PETR4,VALE3,ITUB4"),
) -> dict[str, Any]:
    raw_list = [t.strip() for t in tickers.split(",") if t.strip()][:4]
    if not raw_list:
        raise HTTPException(status_code=400, detail="Informe ao menos um ticker para comparar.")
    results: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for t in raw_list:
        try:
            results.append(analyze_stock(raw_ticker=t, period="6mo", include_news=False, include_deep=False))
        except Exception as exc:
            errors.append({"ticker": t, "error": str(exc)})
    return {"items": results, "errors": errors}


# --- Multi-Portfolio & Friends Endpoints ---
@app.get("/api/portfolios")
def get_portfolios_overview() -> dict[str, Any]:
    portfolios = list_portfolios_basic()
    leaderboard = get_friends_leaderboard()
    return {"portfolios": portfolios, "leaderboard": leaderboard}


@app.post("/api/portfolios")
def create_portfolio_endpoint(payload: CreatePortfolioPayload) -> dict[str, Any]:
    created = create_portfolio(
        name=payload.name,
        owner_name=payload.owner_name,
        is_primary=payload.is_primary,
        avatar_color=payload.avatar_color,
    )
    return {"portfolio": created}


@app.delete("/api/portfolios/{portfolio_id}")
def delete_portfolio_endpoint(portfolio_id: int) -> dict[str, Any]:
    deleted = delete_portfolio(portfolio_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Carteira não encontrada.")
    return {"deleted": True}


@app.get("/api/portfolios/{portfolio_id}")
def get_single_portfolio_endpoint(portfolio_id: int) -> dict[str, Any]:
    try:
        return get_enriched_portfolio(portfolio_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/portfolios/{portfolio_id}/holdings")
def upsert_holding_endpoint(portfolio_id: int, payload: UpsertHoldingPayload) -> dict[str, Any]:
    try:
        return upsert_holding(
            portfolio_id=portfolio_id,
            raw_ticker=payload.ticker,
            quantity=payload.quantity,
            avg_price=payload.avg_price,
            mode=payload.mode,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/portfolios/{portfolio_id}/holdings/{holding_id}")
def delete_holding_endpoint(portfolio_id: int, holding_id: int) -> dict[str, Any]:
    try:
        return delete_holding(portfolio_id=portfolio_id, holding_id=holding_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists() and os.environ.get("SERVE_STATIC", "1") == "1":
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
