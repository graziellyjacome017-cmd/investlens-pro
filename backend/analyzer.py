from __future__ import annotations

import math
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any

import yfinance as yf

from catalog_and_screener import get_b3_catalog_metadata, universal_search
from decision_engine import build_institutional_call
from financials_and_masters import build_financials_and_masters
from macro_and_explainer import explain_and_cross_analyze
from news_dissector import dissect_news_for_ticker
from report_auditor import audit_company_evolution

_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_SEARCH_CACHE: dict[str, tuple[float, list[dict[str, Any]]]] = {}
_FX_CACHE: dict[str, tuple[float, float]] = {}
CACHE_TTL_SECONDS = 300


def get_usd_brl_rate() -> float:
    now = time.time()
    if "USDBRL" in _FX_CACHE:
        ts, rate = _FX_CACHE["USDBRL"]
        if now - ts < 900:
            return rate
    rate = 5.45
    try:
        h = yf.Ticker("USDBRL=X").history(period="5d")
        if h is not None and not h.empty:
            rate = round(float(h["Close"].dropna().iloc[-1]), 4)
    except Exception:
        pass
    _FX_CACHE["USDBRL"] = (now, rate)
    return rate

B3_PATTERN = re.compile(r"^[A-Z]{4}(3|4|5|6|11|31|32|33|34|35|39)$")
BDR_PATTERN = re.compile(r"^[A-Z]{4}(31|32|33|34|35|39)(\.SA)?$")
KNOWN_B3_UNITS = {
    "TAEE11.SA", "KLBN11.SA", "SANB11.SA", "BPAC11.SA", "ENGI11.SA",
    "SAPR11.SA", "ALUP11.SA", "IGTI11.SA", "RNEW11.SA", "SULA11.SA",
}
KNOWN_B3_ETFS = {
    "BOVA11.SA", "IVVB11.SA", "SMAL11.SA", "HASH11.SA", "DIVO11.SA",
    "GOLD11.SA", "NASD11.SA", "SPXI11.SA", "XFIX11.SA", "IMAB11.SA",
}

CATEGORY_WATCHLISTS: dict[str, list[str]] = {
    "b3": ["PETR4.SA", "VALE3.SA", "ITUB4.SA", "BBAS3.SA", "WEGE3.SA", "PRIO3.SA", "TAEE11.SA", "RENT3.SA"],
    "fiis": ["MXRF11.SA", "HGLG11.SA", "XPML11.SA", "KNRI11.SA", "BTLG11.SA", "VISC11.SA"],
    "bdrs": ["AAPL34.SA", "NVDC34.SA", "MSFT34.SA", "GOGL34.SA", "AMZO34.SA", "M1TA34.SA"],
    "global": ["NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "O", "MELI", "NU"],
    "etfs": ["IVVB11.SA", "BOVA11.SA", "VOO", "QQQ", "SCHD"],
}


def normalize_ticker(raw: str) -> str:
    t = (raw or "").strip().upper()
    if not t:
        return "PETR4.SA"
    if "." not in t and "-" not in t:
        if B3_PATTERN.match(t) or get_b3_catalog_metadata(t) is not None:
            return f"{t}.SA"
    return t


def classify_asset(ticker: str, info: dict[str, Any], div_count_12m: int = 0) -> str:
    t = ticker.upper()
    if t.endswith(".SA"):
        meta = get_b3_catalog_metadata(t)
        if meta and meta.get("asset_class"):
            return meta["asset_class"]
    qt = (info.get("quoteType") or "").upper()
    short_name = (info.get("shortName") or "").upper()
    long_name = (info.get("longName") or "").upper()
    industry = (info.get("industry") or "").upper()
    sector = (info.get("sector") or "").upper()

    if qt == "CRYPTOCURRENCY" or t.endswith("-USD"):
        return "Cripto"
    if t in KNOWN_B3_ETFS or qt == "ETF":
        return "ETF"
    if BDR_PATTERN.match(t) or " DRN" in short_name:
        return "BDR"
    if t.endswith(".SA") and t.replace(".SA", "").endswith("11") and t not in KNOWN_B3_UNITS:
        if "FII" in short_name or "FII" in long_name or "IMOB" in long_name or div_count_12m >= 6:
            return "FII"
    if "REIT" in industry or "REIT" in sector:
        return "REIT (Internacional)"
    if t.endswith(".SA"):
        return "Ação B3"
    return "Ação Internacional"


def search_assets(query: str, limit: int = 16) -> list[dict[str, Any]]:
    return universal_search(query=query, limit=limit)


def _safe_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (TypeError, ValueError):
        return None


def _normalize_pct(val: Any) -> float | None:
    f = _safe_float(val)
    if f is None:
        return None
    return round(f * 100, 2)


def _extract_dividends_12m(yf_ticker: yf.Ticker, price: float | None, info: dict[str, Any]) -> dict[str, Any]:
    history: list[dict[str, Any]] = []
    total_12m = 0.0
    last_div = None
    count_12m = 0

    try:
        divs = yf_ticker.dividends
        if divs is not None and not divs.empty:
            cutoff = datetime.now(timezone.utc) - timedelta(days=366)
            for dt, val in divs.items():
                dt_utc = dt.to_pydatetime()
                if dt_utc.tzinfo is None:
                    dt_utc = dt_utc.replace(tzinfo=timezone.utc)
                amount = float(val)
                if math.isnan(amount) or amount <= 0:
                    continue
                if dt_utc >= cutoff:
                    total_12m += amount
                    count_12m += 1
                    history.append({"date": dt_utc.strftime("%Y-%m-%d"), "amount": round(amount, 4)})
            if len(divs) > 0:
                last_val = float(divs.iloc[-1])
                if not math.isnan(last_val):
                    last_div = round(last_val, 4)
    except Exception:
        pass

    dy_from_divs = round((total_12m / price) * 100, 2) if (total_12m > 0 and price and price > 0) else None
    ty = _safe_float(info.get("trailingAnnualDividendYield"))
    dy_info = round(ty * 100, 2) if (ty is not None and 0 <= ty <= 0.6) else None
    if dy_info is None:
        raw_dy = _safe_float(info.get("dividendYield"))
        if raw_dy is not None:
            dy_info = round(raw_dy, 2) if raw_dy > 1.0 else round(raw_dy * 100, 2)

    effective_dy = dy_from_divs if dy_from_divs is not None else dy_info

    return {
        "total_12m": round(total_12m, 4) if total_12m > 0 else None,
        "monthly_avg_12m": round(total_12m / 12, 4) if total_12m > 0 else None,
        "last_dividend": last_div,
        "count_12m": count_12m,
        "effective_dy_pct": effective_dy,
        "history_12m": history[-12:],
    }


def _compute_rsi(closes: list[float], period: int = 14) -> float | None:
    if len(closes) < period + 1:
        return None
    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains = [max(d, 0.0) for d in deltas]
    losses = [abs(min(d, 0.0)) for d in deltas]
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(deltas)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 2)


def _clamp_score(val: float) -> int:
    return max(0, min(100, int(round(val))))


def _score_fii(
    fundamentals: dict[str, Any],
    technicals: dict[str, Any],
    div_data: dict[str, Any],
    news_sentiment_score: int,
    price: float | None,
) -> dict[str, Any]:
    pros: list[str] = []
    cons: list[str] = []

    dy = fundamentals.get("dividend_yield_pct")
    if dy is not None:
        if dy >= 10.5:
            dy_score = 94
            pros.append(f"Dividend Yield 12M elevado de {dy:.2f}% (acima de 10% a.a.).")
        elif dy >= 8.0:
            dy_score = 82
            pros.append(f"Bom rendimento em proventos: {dy:.2f}% nos últimos 12 meses.")
        elif dy >= 5.5:
            dy_score = 62
        else:
            dy_score = 35
            cons.append(f"Dividend Yield modesto ({dy:.2f}%) frente à Selic/CDI.")
    else:
        dy_score = 40

    count_12m = div_data.get("count_12m", 0)
    if count_12m >= 11:
        consist_score = 95
        pros.append(f"Pagador mensal recorrente ({count_12m} distribuições nos últimos 12 meses).")
    elif count_12m >= 6:
        consist_score = 72
    elif count_12m > 0:
        consist_score = 48
        cons.append(f"Distribuição irregular ({count_12m} pagamentos em 12 meses).")
    else:
        consist_score = 20
        cons.append("Sem histórico recente de distribuição de rendimentos.")

    # Valuation (P/VP or 52w position)
    pb = fundamentals.get("pb_ratio")
    val_points: list[float] = []
    if pb is not None:
        if pb <= 0.92:
            val_points.append(92)
            pros.append(f"Negociado com desconto patrimonial (P/VP de {pb:.2f}x).")
        elif pb <= 1.05:
            val_points.append(76)
            pros.append(f"P/VP justo ({pb:.2f}x), próximo ao valor patrimonial.")
        elif pb <= 1.20:
            val_points.append(55)
        else:
            val_points.append(30)
            cons.append(f"Ágio patrimonial elevado (P/VP de {pb:.2f}x).")
    low52 = fundamentals.get("fifty_two_week_low")
    high52 = fundamentals.get("fifty_two_week_high")
    if low52 and high52 and price and high52 > low52:
        pos = (price - low52) / (high52 - low52)
        if pos <= 0.35:
            val_points.append(85)
            pros.append("Cota próxima da mínima de 52 semanas (bom ponto de desconto).")
        elif pos <= 0.70:
            val_points.append(68)
        else:
            val_points.append(48)
    val_score = _clamp_score(sum(val_points) / len(val_points)) if val_points else 60

    # Liquidez Diária
    liq = technicals.get("avg_daily_volume_money")
    if liq is not None:
        if liq >= 2_000_000:
            liq_score = 92
            pros.append("Alta liquidez diária na B3 (> R$ 2 mi/dia).")
        elif liq >= 500_000:
            liq_score = 74
        else:
            liq_score = 42
            cons.append("Liquidez diária reduzida; atenção ao spread de compra/venda.")
    else:
        liq_score = 60

    # Momento & Notícias
    rsi = technicals.get("rsi_14")
    mom_points = [_clamp_score(50 + news_sentiment_score * 0.45)]
    if rsi is not None:
        mom_points.append(82 if rsi < 40 else 72 if rsi <= 65 else 42)
    mom_score = _clamp_score(sum(mom_points) / len(mom_points))

    overall = _clamp_score(
        dy_score * 0.32 + consist_score * 0.22 + val_score * 0.22 + liq_score * 0.12 + mom_score * 0.12
    )
    verdict, verdict_color, verdict_summary = _verdict_from_score(overall)

    return {
        "overall_score": overall,
        "verdict": verdict,
        "verdict_color": verdict_color,
        "verdict_summary": verdict_summary,
        "profiles": ["Renda Passiva (FII)", "Proventos Mensais"],
        "pillars": [
            {"name": "Dividend Yield 12M", "score": dy_score, "weight": "32%"},
            {"name": "Consistência Mensal", "score": consist_score, "weight": "22%"},
            {"name": "Desconto / P/VP", "score": val_score, "weight": "22%"},
            {"name": "Liquidez Diária", "score": liq_score, "weight": "12%"},
            {"name": "Momento & Notícias", "score": mom_score, "weight": "12%"},
        ],
        "pros": pros[:5] or ["Fundo listado com distribuição recorrente."],
        "cons": cons[:5] or ["Sensível à taxa Selic e vacância dos ativos."],
    }


def _score_etf_or_crypto(
    asset_class: str,
    fundamentals: dict[str, Any],
    technicals: dict[str, Any],
    news_sentiment_score: int,
    price: float | None,
) -> dict[str, Any]:
    pros: list[str] = []
    cons: list[str] = []

    ret_12m = technicals.get("return_12m_pct")
    ret_score = 55
    if ret_12m is not None:
        if ret_12m >= 20:
            ret_score = 90
            pros.append(f"Forte valorização acumulada em 12 meses (+{ret_12m:.1f}%).")
        elif ret_12m >= 5:
            ret_score = 72
            pros.append(f"Retorno positivo em 12 meses (+{ret_12m:.1f}%).")
        elif ret_12m >= -5:
            ret_score = 52
        else:
            ret_score = 32
            cons.append(f"Desempenho negativo nos últimos 12 meses ({ret_12m:.1f}%).")

    vol = technicals.get("volatility_annual_pct")
    risk_score = 60
    if vol is not None:
        if vol <= 18:
            risk_score = 88
            pros.append(f"Volatilidade controlada ({vol:.1f}% ao ano).")
        elif vol <= 32:
            risk_score = 68
        else:
            risk_score = 35
            cons.append(f"Volatilidade elevada ({vol:.1f}% ao ano), exige gestão de risco.")

    dy = fundamentals.get("dividend_yield_pct")
    div_score = 80 if (dy and dy >= 3.5) else 55 if (dy and dy > 0) else 40

    sma50 = technicals.get("sma_50")
    sma200 = technicals.get("sma_200")
    trend_pts = []
    if price and sma50:
        trend_pts.append(80 if price >= sma50 else 42)
    if price and sma200:
        trend_pts.append(85 if price >= sma200 else 38)
    trend_score = _clamp_score(sum(trend_pts) / len(trend_pts)) if trend_pts else 55
    if price and sma200 and price >= sma200:
        pros.append("Tendência primária de alta (preço acima da média de 200 dias).")
    elif price and sma200 and price < sma200:
        cons.append("Abaixo da média móvel de 200 dias (tendência pressionada).")

    news_score = _clamp_score(50 + news_sentiment_score * 0.45)
    overall = _clamp_score(
        ret_score * 0.28 + trend_score * 0.28 + risk_score * 0.20 + div_score * 0.10 + news_score * 0.14
    )
    verdict, verdict_color, verdict_summary = _verdict_from_score(overall)

    return {
        "overall_score": overall,
        "verdict": verdict,
        "verdict_color": verdict_color,
        "verdict_summary": verdict_summary,
        "profiles": [asset_class, "Diversificação" if asset_class == "ETF" else "Alta Volatilidade"],
        "pillars": [
            {"name": "Retorno 12M", "score": ret_score, "weight": "28%"},
            {"name": "Tendência Técnica", "score": trend_score, "weight": "28%"},
            {"name": "Controle de Risco", "score": risk_score, "weight": "20%"},
            {"name": "Proventos / Yield", "score": div_score, "weight": "10%"},
            {"name": "Sentimento Notícias", "score": news_score, "weight": "14%"},
        ],
        "pros": pros[:5] or ["Exposição diversificada com alta liquidez."],
        "cons": cons[:5] or ["Sujeito a ciclos macroeconômicos globais."],
    }


def _verdict_from_score(overall: int) -> tuple[str, str, str]:
    if overall >= 76:
        return (
            "Compra Forte",
            "emerald",
            "Combinação sólida de parâmetros reais, valuation atrativo e bom equilíbrio risco-retorno.",
        )
    if overall >= 62:
        return (
            "Compra",
            "green",
            "Bons parâmetros fundamentalistas/técnicos com relação risco-retorno favorável.",
        )
    if overall >= 46:
        return (
            "Manter / Neutro",
            "amber",
            "Ativo equilibrado ou próximo ao preço justo; aguardar gatilho ou melhor ponto de entrada.",
        )
    return (
        "Cautela / Venda",
        "rose",
        "Múltiplos pressionados, fundamentos frágeis ou risco elevado no momento.",
    )


def _score_equity(
    fundamentals: dict[str, Any],
    technicals: dict[str, Any],
    news_sentiment_score: int,
    price: float | None,
) -> dict[str, Any]:
    pros: list[str] = []
    cons: list[str] = []

    val_points: list[float] = []
    pe = fundamentals.get("pe_ratio")
    if pe is not None:
        if pe <= 0:
            val_points.append(20)
            cons.append("P/L negativo indica prejuízo recente.")
        elif pe <= 12:
            val_points.append(90)
            pros.append(f"Múltiplo P/L atrativo ({pe:.1f}x).")
        elif pe <= 22:
            val_points.append(72)
        elif pe <= 35:
            val_points.append(50)
        else:
            val_points.append(28)
            cons.append(f"P/L esticado ({pe:.1f}x), exige forte crescimento futuro.")

    pb = fundamentals.get("pb_ratio")
    if pb is not None:
        if pb <= 1.3:
            val_points.append(88)
            pros.append(f"P/VP baixo ({pb:.2f}x), próximo ao valor patrimonial.")
        elif pb <= 3.0:
            val_points.append(68)
        else:
            val_points.append(40)

    ev_ebitda = fundamentals.get("ev_ebitda")
    if ev_ebitda is not None and ev_ebitda > 0:
        val_points.append(90 if ev_ebitda <= 7 else 70 if ev_ebitda <= 13 else 40)

    upside = fundamentals.get("target_upside_pct")
    if upside is not None:
        if upside >= 18:
            val_points.append(90)
            pros.append(f"Potencial de +{upside:.1f}% até o preço-alvo médio dos analistas.")
        elif upside >= 5:
            val_points.append(70)
        elif upside < -5:
            val_points.append(28)
            cons.append(f"Cotação {abs(upside):.1f}% acima do preço-alvo médio.")

    valuation_score = _clamp_score(sum(val_points) / len(val_points)) if val_points else 52

    qual_points: list[float] = []
    roe = fundamentals.get("roe_pct")
    if roe is not None:
        if roe >= 18:
            qual_points.append(94)
            pros.append(f"ROE excelente de {roe:.1f}%.")
        elif roe >= 10:
            qual_points.append(74)
        else:
            qual_points.append(28)
            cons.append(f"ROE baixo ({roe:.1f}%).")

    margin = fundamentals.get("profit_margin_pct")
    if margin is not None:
        if margin >= 16:
            qual_points.append(90)
            pros.append(f"Margem líquida robusta ({margin:.1f}%).")
        elif margin > 0:
            qual_points.append(66)
        else:
            qual_points.append(20)
            cons.append(f"Margem líquida negativa ({margin:.1f}%).")

    rev_growth = fundamentals.get("revenue_growth_pct")
    if rev_growth is not None:
        if rev_growth >= 15:
            qual_points.append(90)
            pros.append(f"Forte crescimento de receita (+{rev_growth:.1f}% YoY).")
        elif rev_growth >= 3:
            qual_points.append(70)
        elif rev_growth < 0:
            qual_points.append(30)
            cons.append(f"Retração na receita ({rev_growth:.1f}% YoY).")

    quality_score = _clamp_score(sum(qual_points) / len(qual_points)) if qual_points else 54

    health_points: list[float] = []
    dte = fundamentals.get("debt_to_equity")
    if dte is not None:
        if dte <= 55:
            health_points.append(92)
            pros.append(f"Endividamento conservador (Dívida/PL {dte:.0f}%).")
        elif dte <= 130:
            health_points.append(70)
        else:
            health_points.append(25)
            cons.append(f"Alavancagem elevada (Dívida/PL {dte:.0f}%).")

    curr_ratio = fundamentals.get("current_ratio")
    if curr_ratio is not None:
        health_points.append(88 if curr_ratio >= 1.5 else 66 if curr_ratio >= 1.0 else 30)

    fcf = fundamentals.get("free_cash_flow")
    if fcf is not None:
        health_points.append(86 if fcf > 0 else 30)

    health_score = _clamp_score(sum(health_points) / len(health_points)) if health_points else 58

    dy = fundamentals.get("dividend_yield_pct")
    if dy is not None:
        if dy >= 7.0:
            div_score = 94
            pros.append(f"Dividend Yield expressivo de {dy:.2f}% a.a.")
        elif dy >= 3.5:
            div_score = 76
        elif dy > 0:
            div_score = 52
        else:
            div_score = 32
    else:
        div_score = 35

    tech_points: list[float] = []
    rsi = technicals.get("rsi_14")
    if rsi is not None:
        if 32 <= rsi <= 64:
            tech_points.append(78)
        elif rsi < 32:
            tech_points.append(84)
            pros.append(f"RSI em {rsi:.1f} sugere sobrevenda.")
        else:
            tech_points.append(38)
            cons.append(f"RSI esticado ({rsi:.1f}).")

    sma50 = technicals.get("sma_50")
    sma200 = technicals.get("sma_200")
    if price and sma50:
        tech_points.append(78 if price >= sma50 else 42)
    if price and sma200:
        tech_points.append(82 if price >= sma200 else 38)

    tech_points.append(_clamp_score(50 + news_sentiment_score * 0.45))
    momentum_score = _clamp_score(sum(tech_points) / len(tech_points)) if tech_points else 52

    overall = _clamp_score(
        valuation_score * 0.28
        + quality_score * 0.28
        + health_score * 0.18
        + div_score * 0.12
        + momentum_score * 0.14
    )
    verdict, verdict_color, verdict_summary = _verdict_from_score(overall)

    profiles: list[str] = []
    if dy is not None and dy >= 5.0:
        profiles.append("Dividendos / Renda")
    if valuation_score >= 72:
        profiles.append("Value Investing")
    if rev_growth is not None and rev_growth >= 12 and quality_score >= 68:
        profiles.append("Crescimento (Growth)")
    if quality_score >= 75 and health_score >= 70:
        profiles.append("Qualidade (Buy & Hold)")
    if not profiles:
        profiles.append("Acompanhamento Tático")

    return {
        "overall_score": overall,
        "verdict": verdict,
        "verdict_color": verdict_color,
        "verdict_summary": verdict_summary,
        "profiles": profiles,
        "pillars": [
            {"name": "Valuation", "score": valuation_score, "weight": "28%"},
            {"name": "Rentabilidade", "score": quality_score, "weight": "28%"},
            {"name": "Saúde Financeira", "score": health_score, "weight": "18%"},
            {"name": "Dividendos", "score": div_score, "weight": "12%"},
            {"name": "Momento & Notícias", "score": momentum_score, "weight": "14%"},
        ],
        "pros": pros[:5] or ["Liquidez de mercado e cobertura regular."],
        "cons": cons[:5] or ["Sujeito à volatilidade macroeconômica e setorial."],
    }


def analyze_stock(
    raw_ticker: str,
    period: str = "1y",
    include_news: bool = True,
    include_deep: bool = True,
    force_refresh: bool = False,
) -> dict[str, Any]:
    ticker = normalize_ticker(raw_ticker)
    cache_key = f"{ticker}:{period}:{include_news}:{include_deep}"
    now = time.time()
    if not force_refresh and cache_key in _CACHE:
        ts, cached = _CACHE[cache_key]
        if now - ts < CACHE_TTL_SECONDS:
            return cached

    yf_ticker = yf.Ticker(ticker)
    info: dict[str, Any] = {}
    try:
        info = yf_ticker.info or {}
    except Exception:
        info = {}

    hist_period = period if period in {"1mo", "3mo", "6mo", "1y", "2y", "5y"} else "1y"
    hist_1y = yf_ticker.history(period="1y", auto_adjust=True)
    if hist_1y is None or hist_1y.empty:
        hist_1y = yf_ticker.history(period="5d", auto_adjust=True)

    if (hist_1y is None or hist_1y.empty) and not info.get("regularMarketPrice") and not info.get("currentPrice"):
        raise ValueError(f"Ativo '{ticker}' não encontrado ou sem dados disponíveis.")

    closes_1y = [float(c) for c in hist_1y["Close"].dropna().tolist()] if hist_1y is not None and not hist_1y.empty else []
    vols_1y = [float(v) for v in hist_1y["Volume"].dropna().tolist()] if hist_1y is not None and not hist_1y.empty else []

    price = (
        _safe_float(info.get("currentPrice"))
        or _safe_float(info.get("regularMarketPrice"))
        or (closes_1y[-1] if closes_1y else None)
    )
    prev_close = (
        _safe_float(info.get("previousClose"))
        or _safe_float(info.get("regularMarketPreviousClose"))
        or (closes_1y[-2] if len(closes_1y) >= 2 else price)
    )
    change_abs = round(price - prev_close, 2) if (price is not None and prev_close is not None) else 0.0
    change_pct = round((change_abs / prev_close) * 100, 2) if (prev_close and prev_close != 0) else 0.0

    hist_chart = yf_ticker.history(period=hist_period, auto_adjust=True)
    chart_series: list[dict[str, Any]] = []
    if hist_chart is not None and not hist_chart.empty:
        sma20_series = hist_chart["Close"].rolling(20).mean().tolist()
        sma50_series = hist_chart["Close"].rolling(50).mean().tolist()
        for idx, (dt, row) in enumerate(hist_chart.iterrows()):
            chart_series.append(
                {
                    "date": dt.strftime("%Y-%m-%d"),
                    "close": round(float(row["Close"]), 2),
                    "volume": int(row["Volume"]) if not math.isnan(row["Volume"]) else 0,
                    "sma20": round(float(sma20_series[idx]), 2) if not math.isnan(sma20_series[idx]) else None,
                    "sma50": round(float(sma50_series[idx]), 2) if not math.isnan(sma50_series[idx]) else None,
                }
            )

    sma_20 = round(sum(closes_1y[-20:]) / 20, 2) if len(closes_1y) >= 20 else None
    sma_50 = round(sum(closes_1y[-50:]) / 50, 2) if len(closes_1y) >= 50 else None
    sma_200 = round(sum(closes_1y[-200:]) / 200, 2) if len(closes_1y) >= 200 else None
    rsi_14 = _compute_rsi(closes_1y, 14)

    return_12m_pct = (
        round(((closes_1y[-1] - closes_1y[0]) / closes_1y[0]) * 100, 2)
        if len(closes_1y) >= 2 and closes_1y[0] > 0
        else None
    )

    avg_vol_30 = sum(vols_1y[-30:]) / len(vols_1y[-30:]) if vols_1y else None
    avg_daily_volume_money = round(avg_vol_30 * price, 0) if (avg_vol_30 and price) else None

    volatility_pct = None
    if len(closes_1y) >= 20:
        returns = [(closes_1y[i] / closes_1y[i - 1]) - 1 for i in range(1, len(closes_1y)) if closes_1y[i - 1] > 0]
        if len(returns) > 2:
            mean_r = sum(returns) / len(returns)
            var = sum((r - mean_r) ** 2 for r in returns) / (len(returns) - 1)
            volatility_pct = round(math.sqrt(var) * math.sqrt(252) * 100, 2)

    div_data = _extract_dividends_12m(yf_ticker, price, info)
    asset_class = classify_asset(ticker, info, div_count_12m=div_data["count_12m"])

    target_price = _safe_float(info.get("targetMeanPrice"))
    target_upside = (
        round(((target_price - price) / price) * 100, 2)
        if (target_price and price and price > 0)
        else None
    )

    # Fair Price Models (Graham & Bazin)
    eps = _safe_float(info.get("trailingEps"))
    bvps = _safe_float(info.get("bookValue"))
    graham_fair_price = (
        round(math.sqrt(22.5 * eps * bvps), 2)
        if (eps and bvps and eps > 0 and bvps > 0)
        else None
    )
    bazin_ceiling_price = (
        round(div_data["total_12m"] / 0.06, 2)
        if div_data["total_12m"] and div_data["total_12m"] > 0
        else None
    )

    fundamentals = {
        "market_cap": _safe_float(info.get("marketCap")),
        "pe_ratio": _safe_float(info.get("trailingPE")) or _safe_float(info.get("forwardPE")),
        "forward_pe": _safe_float(info.get("forwardPE")),
        "pb_ratio": _safe_float(info.get("priceToBook")),
        "ev_ebitda": _safe_float(info.get("enterpriseToEbitda")),
        "dividend_yield_pct": div_data["effective_dy_pct"],
        "roe_pct": _normalize_pct(info.get("returnOnEquity")),
        "roa_pct": _normalize_pct(info.get("returnOnAssets")),
        "profit_margin_pct": _normalize_pct(info.get("profitMargins")),
        "operating_margin_pct": _normalize_pct(info.get("operatingMargins")),
        "revenue_growth_pct": _normalize_pct(info.get("revenueGrowth")),
        "earnings_growth_pct": _normalize_pct(info.get("earningsGrowth")),
        "debt_to_equity": _safe_float(info.get("debtToEquity")),
        "current_ratio": _safe_float(info.get("currentRatio")),
        "free_cash_flow": _safe_float(info.get("freeCashflow")),
        "beta": _safe_float(info.get("beta")),
        "fifty_two_week_low": _safe_float(info.get("fiftyTwoWeekLow")),
        "fifty_two_week_high": _safe_float(info.get("fiftyTwoWeekHigh")),
        "target_low_price": _safe_float(info.get("targetLowPrice")),
        "target_mean_price": target_price,
        "target_high_price": _safe_float(info.get("targetHighPrice")),
        "target_upside_pct": target_upside,
        "analyst_count": info.get("numberOfAnalystOpinions"),
        "analyst_recommendation": info.get("recommendationKey"),
        "graham_fair_price": graham_fair_price,
        "bazin_ceiling_price": bazin_ceiling_price,
    }

    technicals = {
        "sma_20": sma_20,
        "sma_50": sma_50,
        "sma_200": sma_200,
        "rsi_14": rsi_14,
        "volatility_annual_pct": volatility_pct,
        "return_12m_pct": return_12m_pct,
        "avg_daily_volume_money": avg_daily_volume_money,
    }

    b3_meta = get_b3_catalog_metadata(ticker) if ticker.endswith(".SA") else None
    company_name = info.get("longName") or info.get("shortName") or (b3_meta or {}).get("name") or ticker
    currency_code = info.get("currency") or ("BRL" if ticker.endswith(".SA") else "USD")

    # Fast-info fallback for cloud IPs when yf.Ticker.info is partially throttled
    fast_mc = fast_low = fast_high = fast_shares = None
    try:
        fi = yf_ticker.fast_info
        if fi is not None:
            fast_mc = _safe_float(getattr(fi, "market_cap", None))
            fast_low = _safe_float(getattr(fi, "year_low", None))
            fast_high = _safe_float(getattr(fi, "year_high", None))
            fast_shares = _safe_float(getattr(fi, "shares", None))
    except Exception:
        pass

    if fundamentals["market_cap"] is None:
        fundamentals["market_cap"] = fast_mc or _safe_float((b3_meta or {}).get("market_cap"))
    if fundamentals["fifty_two_week_low"] is None:
        fundamentals["fifty_two_week_low"] = fast_low or (min(closes_1y) if closes_1y else None)
    if fundamentals["fifty_two_week_high"] is None:
        fundamentals["fifty_two_week_high"] = fast_high or (max(closes_1y) if closes_1y else None)

    if include_deep:
        deep_bundle = build_financials_and_masters(
            yf_ticker=yf_ticker,
            info=info,
            price=price,
            currency=currency_code,
            asset_class=asset_class,
            div_data=div_data,
            company_name=company_name,
        )
        # Backfill missing fundamentals directly from real financial statements (cloud-safe!)
        ann_list = (deep_bundle.get("statements") or {}).get("annual") or []
        if ann_list:
            la = ann_list[-1]
            mc = fundamentals["market_cap"]
            ni = la.get("net_income")
            eq = la.get("equity")
            rev = la.get("revenue")
            ebitda_v = la.get("ebitda")
            debt_v = la.get("total_debt")
            nd_v = la.get("net_debt")
            ca_v = la.get("current_assets")
            cl_v = la.get("current_liabilities")
            fcf_v = la.get("free_cash_flow")
            sh_v = fast_shares or la.get("shares")

            if fundamentals["pe_ratio"] is None and mc and ni and ni > 0:
                fundamentals["pe_ratio"] = round(mc / ni, 2)
            if fundamentals["pb_ratio"] is None and mc and eq and eq > 0:
                fundamentals["pb_ratio"] = round(mc / eq, 2)
            if fundamentals["roe_pct"] is None and ni is not None and eq and eq > 0:
                fundamentals["roe_pct"] = round((ni / eq) * 100, 2)
            if fundamentals["profit_margin_pct"] is None and ni is not None and rev and rev > 0:
                fundamentals["profit_margin_pct"] = round((ni / rev) * 100, 2)
            if fundamentals["debt_to_equity"] is None and debt_v is not None and eq and eq > 0:
                fundamentals["debt_to_equity"] = round((debt_v / eq) * 100, 2)
            if fundamentals["current_ratio"] is None and ca_v and cl_v and cl_v > 0:
                fundamentals["current_ratio"] = round(ca_v / cl_v, 2)
            if fundamentals["free_cash_flow"] is None and fcf_v is not None:
                fundamentals["free_cash_flow"] = fcf_v
            if fundamentals["ev_ebitda"] is None and mc and ebitda_v and ebitda_v > 0:
                ev_est = mc + (nd_v or 0.0)
                if ev_est > 0:
                    fundamentals["ev_ebitda"] = round(ev_est / ebitda_v, 2)
            if fundamentals["graham_fair_price"] is None:
                fundamentals["graham_fair_price"] = deep_bundle["masters"]["graham"].get("fair_price_classic")
            if fundamentals["revenue_growth_pct"] is None and len(ann_list) >= 2:
                prev_rev = ann_list[-2].get("revenue")
                if rev and prev_rev and prev_rev > 0:
                    fundamentals["revenue_growth_pct"] = round(((rev - prev_rev) / prev_rev) * 100, 2)
            if not sh_v and mc and price and price > 0:
                pass

        buffett_dcf = deep_bundle["masters"]["buffett"].get("intrinsic_value_dcf")
        fundamentals["buffett_intrinsic_price"] = buffett_dcf
    else:
        deep_bundle = {"statements": None, "masters": None}
        fundamentals["buffett_intrinsic_price"] = None

    if include_news:
        try:
            raw_news = yf_ticker.news or []
        except Exception:
            raw_news = []
        news_analysis = dissect_news_for_ticker(ticker=ticker, company_name=company_name, yf_raw_news=raw_news)
    else:
        news_analysis = {
            "overall_sentiment": "Neutro",
            "overall_score": 0,
            "counts": {"total": 0, "positive": 0, "neutral": 0, "negative": 0},
            "executive_summary": "",
            "articles": [],
        }

    if asset_class in {"FII", "Fiagro", "FI-Infra"}:
        scoring = _score_fii(fundamentals, technicals, div_data, news_analysis["overall_score"], price)
    elif asset_class in {"ETF", "Cripto"}:
        scoring = _score_etf_or_crypto(asset_class, fundamentals, technicals, news_analysis["overall_score"], price)
    else:
        scoring = _score_equity(fundamentals, technicals, news_analysis["overall_score"], price)

    result = {
        "ticker": ticker,
        "display_ticker": ticker.replace(".SA", ""),
        "logo": (b3_meta or {}).get("logo") or "",
        "asset_class": asset_class,
        "market": "B3 (Brasil)" if ticker.endswith(".SA") else "Internacional / Global",
        "currency": currency_code,
        "company_name": company_name,
        "sector": info.get("sector") or (b3_meta or {}).get("sector") or asset_class,
        "industry": (b3_meta or {}).get("subsector") or info.get("industry") or info.get("category") or asset_class,
        "website": info.get("website"),
        "price": round(price, 2) if price is not None else None,
        "previous_close": round(prev_close, 2) if prev_close is not None else None,
        "change_abs": change_abs,
        "change_pct": change_pct,
        "fundamentals": fundamentals,
        "technicals": technicals,
        "dividends": div_data,
        "scoring": scoring,
        "news": news_analysis,
        "statements": deep_bundle["statements"],
        "masters": deep_bundle["masters"],
        "chart": chart_series,
    }

    if include_deep:
        result["evolution_audit"] = audit_company_evolution(result)
        result["macro_and_explainer"] = explain_and_cross_analyze(result)
        result["decision_call"] = build_institutional_call(result)
    else:
        result["evolution_audit"] = None
        result["macro_and_explainer"] = None
        result["decision_call"] = None

    _CACHE[cache_key] = (now, result)
    return result


def get_market_ranking(category: str = "all") -> list[dict[str, Any]]:
    if category in CATEGORY_WATCHLISTS:
        tickers = CATEGORY_WATCHLISTS[category]
    else:
        tickers = (
            CATEGORY_WATCHLISTS["b3"][:4]
            + CATEGORY_WATCHLISTS["fiis"][:3]
            + CATEGORY_WATCHLISTS["bdrs"][:2]
            + CATEGORY_WATCHLISTS["global"][:4]
            + CATEGORY_WATCHLISTS["etfs"][:2]
        )

    def _rank_one(t_sym: str) -> dict[str, Any] | None:
        try:
            data = analyze_stock(t_sym, period="3mo", include_news=False, include_deep=False)
            return {
                "ticker": data["ticker"],
                "display_ticker": data["display_ticker"],
                "asset_class": data["asset_class"],
                "company_name": data["company_name"],
                "market": data["market"],
                "currency": data["currency"],
                "sector": data["sector"],
                "price": data["price"],
                "change_pct": data["change_pct"],
                "pe_ratio": data["fundamentals"]["pe_ratio"],
                "pb_ratio": data["fundamentals"]["pb_ratio"],
                "dividend_yield_pct": data["fundamentals"]["dividend_yield_pct"],
                "roe_pct": data["fundamentals"]["roe_pct"],
                "return_12m_pct": data["technicals"]["return_12m_pct"],
                "overall_score": data["scoring"]["overall_score"],
                "verdict": data["scoring"]["verdict"],
                "verdict_color": data["scoring"]["verdict_color"],
            }
        except Exception:
            return None

    ranked: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for item in pool.map(_rank_one, tickers):
            if item is not None:
                ranked.append(item)

    ranked.sort(key=lambda x: x["overall_score"], reverse=True)
    return ranked
