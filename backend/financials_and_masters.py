from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone
from typing import Any

import pandas as pd
import yfinance as yf


def _sf(val: Any) -> float | None:
    if val is None:
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (TypeError, ValueError):
        return None


def _pick_row(df: pd.DataFrame | None, candidates: list[str], col: Any) -> float | None:
    if df is None or df.empty or col not in df.columns:
        return None
    for name in candidates:
        if name in df.index:
            val = _sf(df.loc[name, col])
            if val is not None:
                return val
    return None


def _quarter_label(dt: Any) -> str:
    try:
        q = (dt.month - 1) // 3 + 1
        return f"{q}T{str(dt.year)[2:]}"
    except Exception:
        return str(dt)[:10]


def _extract_period_snapshot(
    inc_df: pd.DataFrame | None,
    bs_df: pd.DataFrame | None,
    cf_df: pd.DataFrame | None,
    col: Any,
    label: str,
    date_str: str,
) -> dict[str, Any]:
    revenue = _pick_row(inc_df, ["Total Revenue", "Operating Revenue"], col)
    gross_profit = _pick_row(inc_df, ["Gross Profit"], col)
    ebitda = _pick_row(inc_df, ["EBITDA", "Normalized EBITDA"], col)
    ebit = _pick_row(inc_df, ["EBIT", "Operating Income"], col)
    net_income = _pick_row(
        inc_df,
        [
            "Net Income",
            "Net Income Common Stockholders",
            "Net Income From Continuing Operation Net Minority Interest",
        ],
        col,
    )
    depreciation = _pick_row(
        inc_df, ["Reconciled Depreciation"], col
    ) or _pick_row(cf_df, ["Depreciation And Amortization", "Depreciation"], col)

    total_assets = _pick_row(bs_df, ["Total Assets"], col)
    current_assets = _pick_row(bs_df, ["Current Assets"], col)
    current_liabilities = _pick_row(bs_df, ["Current Liabilities"], col)
    cash = _pick_row(
        bs_df,
        [
            "Cash Cash Equivalents And Short Term Investments",
            "Cash And Cash Equivalents",
            "Cash Financial",
        ],
        col,
    )
    total_debt = _pick_row(bs_df, ["Total Debt", "Long Term Debt"], col)
    equity = _pick_row(
        bs_df,
        ["Stockholders Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"],
        col,
    )
    invested_capital = _pick_row(bs_df, ["Invested Capital"], col)
    shares = _pick_row(bs_df, ["Ordinary Shares Number", "Share Issued"], col)

    op_cf = _pick_row(cf_df, ["Operating Cash Flow"], col)
    capex = _pick_row(cf_df, ["Capital Expenditure", "Purchase Of PPE"], col)
    fcf = _pick_row(cf_df, ["Free Cash Flow"], col)
    if fcf is None and op_cf is not None and capex is not None:
        fcf = op_cf + capex if capex < 0 else op_cf - capex
    dividends_paid = _pick_row(cf_df, ["Cash Dividends Paid", "Common Stock Dividend Paid"], col)

    net_debt = (
        (total_debt - (cash or 0.0))
        if total_debt is not None
        else (-(cash or 0.0) if cash is not None else None)
    )

    gross_margin = round((gross_profit / revenue) * 100, 2) if (gross_profit is not None and revenue and revenue > 0) else None
    ebitda_margin = round((ebitda / revenue) * 100, 2) if (ebitda is not None and revenue and revenue > 0) else None
    net_margin = round((net_income / revenue) * 100, 2) if (net_income is not None and revenue and revenue > 0) else None

    return {
        "label": label,
        "date": date_str,
        "revenue": revenue,
        "gross_profit": gross_profit,
        "ebitda": ebitda,
        "ebit": ebit,
        "net_income": net_income,
        "depreciation": depreciation,
        "total_assets": total_assets,
        "current_assets": current_assets,
        "current_liabilities": current_liabilities,
        "cash": cash,
        "total_debt": total_debt,
        "net_debt": net_debt,
        "equity": equity,
        "invested_capital": invested_capital,
        "shares": shares,
        "operating_cf": op_cf,
        "capex": capex,
        "free_cash_flow": fcf,
        "dividends_paid": abs(dividends_paid) if dividends_paid is not None else None,
        "gross_margin_pct": gross_margin,
        "ebitda_margin_pct": ebitda_margin,
        "net_margin_pct": net_margin,
    }


def _aggregate_semiannual(quarters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Groups quarterly snapshots into Semiannual (1S / 2S) reports."""
    buckets: dict[str, list[dict[str, Any]]] = {}
    for q in quarters:
        try:
            dt = datetime.strptime(q["date"], "%Y-%m-%d")
            sem = 1 if dt.month <= 6 else 2
            key = f"{sem}S{str(dt.year)[2:]}"
            buckets.setdefault(key, []).append(q)
        except Exception:
            continue

    semesters: list[dict[str, Any]] = []
    for key, items in buckets.items():
        # Sort chronologically inside semester so last item is end-of-semester balance sheet
        items_sorted = sorted(items, key=lambda x: x["date"])
        last_q = items_sorted[-1]

        def _sum_field(field: str) -> float | None:
            vals = [x[field] for x in items_sorted if x.get(field) is not None]
            return sum(vals) if vals else None

        rev = _sum_field("revenue")
        gp = _sum_field("gross_profit")
        ebitda = _sum_field("ebitda")
        ebit = _sum_field("ebit")
        ni = _sum_field("net_income")
        ocf = _sum_field("operating_cf")
        capex = _sum_field("capex")
        fcf = _sum_field("free_cash_flow")

        semesters.append(
            {
                "label": f"{key} ({len(items_sorted)} trim.)",
                "date": last_q["date"],
                "quarters_included": len(items_sorted),
                "revenue": rev,
                "gross_profit": gp,
                "ebitda": ebitda,
                "ebit": ebit,
                "net_income": ni,
                "cash": last_q.get("cash"),
                "total_debt": last_q.get("total_debt"),
                "net_debt": last_q.get("net_debt"),
                "equity": last_q.get("equity"),
                "operating_cf": ocf,
                "capex": capex,
                "free_cash_flow": fcf,
                "gross_margin_pct": round((gp / rev) * 100, 2) if (gp is not None and rev and rev > 0) else None,
                "ebitda_margin_pct": round((ebitda / rev) * 100, 2) if (ebitda is not None and rev and rev > 0) else None,
                "net_margin_pct": round((ni / rev) * 100, 2) if (ni is not None and rev and rev > 0) else None,
            }
        )

    semesters.sort(key=lambda x: x["date"])
    return semesters


def _pct_change(curr: float | None, prev: float | None) -> float | None:
    if curr is None or prev is None or prev == 0:
        return None
    return round(((curr - prev) / abs(prev)) * 100, 2)


def _build_latest_release_diagnosis(
    quarters_chron: list[dict[str, Any]],
    annual_chron: list[dict[str, Any]],
    company_name: str,
) -> dict[str, Any]:
    """Reads and dissects the latest quarterly or annual financial report."""
    if not quarters_chron and not annual_chron:
        return {
            "has_statements": False,
            "period_label": None,
            "headline": "Demonstrativos contábeis não aplicáveis para esta classe de ativo.",
            "bullets": [],
            "highlights": {},
        }

    series = quarters_chron if quarters_chron else annual_chron
    latest = series[-1]
    prev_q = series[-2] if len(series) >= 2 else None
    # Find YoY quarter (approx 4 quarters back, or matching quarter prior year)
    yoy_q = None
    if quarters_chron and len(quarters_chron) >= 5:
        yoy_q = quarters_chron[-5]
    elif quarters_chron:
        try:
            dt_l = datetime.strptime(latest["date"], "%Y-%m-%d")
            for cand in quarters_chron[:-1]:
                dt_c = datetime.strptime(cand["date"], "%Y-%m-%d")
                if dt_c.year == dt_l.year - 1 and abs(dt_c.month - dt_l.month) <= 1:
                    yoy_q = cand
                    break
        except Exception:
            pass

    rev_qoq = _pct_change(latest.get("revenue"), prev_q.get("revenue") if prev_q else None)
    rev_yoy = _pct_change(latest.get("revenue"), yoy_q.get("revenue") if yoy_q else None)
    ni_qoq = _pct_change(latest.get("net_income"), prev_q.get("net_income") if prev_q else None)
    ni_yoy = _pct_change(latest.get("net_income"), yoy_q.get("net_income") if yoy_q else None)
    ebitda_yoy = _pct_change(latest.get("ebitda"), yoy_q.get("ebitda") if yoy_q else None)

    bullets: list[dict[str, str]] = []

    # 1. Revenue analysis
    if rev_yoy is not None:
        tone = "positive" if rev_yoy >= 5 else "neutral" if rev_yoy >= 0 else "negative"
        bullets.append(
            {
                "topic": "Receita & Crescimento",
                "tone": tone,
                "text": (
                    f"No resultado do {latest['label']}, a receita apresentou variação de "
                    f"{rev_yoy:+.1f}% na comparação anual (YoY)"
                    + (f" e {rev_qoq:+.1f}% frente ao trimestre anterior (QoQ)." if rev_qoq is not None else ".")
                ),
            }
        )
    elif rev_qoq is not None:
        tone = "positive" if rev_qoq >= 2 else "neutral" if rev_qoq >= -2 else "negative"
        bullets.append(
            {
                "topic": "Receita Operacional",
                "tone": tone,
                "text": f"No {latest['label']}, a receita variou {rev_qoq:+.1f}% em relação ao período imediatamente anterior.",
            }
        )

    # 2. Profitability & Margins
    nm = latest.get("net_margin_pct")
    em = latest.get("ebitda_margin_pct")
    if latest.get("net_income") is not None:
        ni_pos = latest["net_income"] > 0
        tone = "positive" if (ni_pos and (ni_yoy is None or ni_yoy >= 0)) else ("neutral" if ni_pos else "negative")
        margin_txt = f" Margem líquida fechou em {nm:.1f}%" if nm is not None else ""
        ebitda_txt = f" e margem EBITDA em {em:.1f}%." if em is not None else "."
        yoy_txt = f" ({ni_yoy:+.1f}% YoY)" if ni_yoy is not None else (f" ({ni_qoq:+.1f}% QoQ)" if ni_qoq is not None else "")
        bullets.append(
            {
                "topic": "Lucratividade & Margens",
                "tone": tone,
                "text": (
                    f"{'Lucro líquido positivo' if ni_pos else 'Prejuízo contábil'} registrado no {latest['label']}{yoy_txt}."
                    f"{margin_txt}{ebitda_txt}"
                ),
            }
        )

    # 3. Balance Sheet & Net Debt
    nd = latest.get("net_debt")
    eq = latest.get("equity")
    if nd is not None:
        if nd <= 0:
            bullets.append(
                {
                    "topic": "Balanço & Caixa Líquido",
                    "tone": "positive",
                    "text": f"{company_name} encerrou o {latest['label']} em posição de CAIXA LÍQUIDO (mais caixa do que dívida bruta), fortaleza financeira rara.",
                }
            )
        elif eq and eq > 0:
            nd_eq = (nd / eq) * 100
            tone = "positive" if nd_eq <= 60 else "neutral" if nd_eq <= 130 else "negative"
            bullets.append(
                {
                    "topic": "Endividamento no Balanço",
                    "tone": tone,
                    "text": f"Dívida Líquida representa {nd_eq:.0f}% do Patrimônio Líquido no fechamento de {latest['date']}.",
                }
            )

    # 4. Cash Flow Conversion
    fcf = latest.get("free_cash_flow")
    ocf = latest.get("operating_cf")
    if fcf is not None:
        tone = "positive" if fcf > 0 else "negative"
        bullets.append(
            {
                "topic": "Geração de Caixa Livre (FCF)",
                "tone": tone,
                "text": (
                    f"Fluxo de Caixa Livre {'positivo' if fcf > 0 else 'negativo (consumo de caixa por Capex/giro)'} no {latest['label']}, "
                    + ("confirmando conversão real de lucro contábil em dinheiro." if fcf > 0 else "exigindo acompanhamento da maturação dos investimentos.")
                ),
            }
        )
    elif ocf is not None:
        bullets.append(
            {
                "topic": "Caixa Operacional (FCO)",
                "tone": "positive" if ocf > 0 else "negative",
                "text": f"Geração de caixa operacional {'positiva' if ocf > 0 else 'negativa'} no período.",
            }
        )

    pos_b = sum(1 for b in bullets if b["tone"] == "positive")
    neg_b = sum(1 for b in bullets if b["tone"] == "negative")
    if pos_b > neg_b:
        overall_tone = "Forte / Construtivo"
    elif neg_b > pos_b:
        overall_tone = "Pressionado / Atenção"
    else:
        overall_tone = "Misto / Em Linha"

    return {
        "has_statements": True,
        "period_label": latest["label"],
        "period_date": latest["date"],
        "overall_tone": overall_tone,
        "headline": f"Leitura Automática do Balanço {latest['label']} ({latest['date']}) — Resultado {overall_tone}",
        "highlights": {
            "revenue_qoq_pct": rev_qoq,
            "revenue_yoy_pct": rev_yoy,
            "net_income_qoq_pct": ni_qoq,
            "net_income_yoy_pct": ni_yoy,
            "ebitda_yoy_pct": ebitda_yoy,
            "net_margin_pct": nm,
            "ebitda_margin_pct": em,
        },
        "bullets": bullets,
    }


def _extract_earnings_calendar(yf_ticker: yf.Ticker) -> dict[str, Any]:
    cal_data: dict[str, Any] = {
        "next_earnings_date": None,
        "ex_dividend_date": None,
        "eps_estimate_avg": None,
        "eps_estimate_low": None,
        "eps_estimate_high": None,
        "revenue_estimate_avg": None,
    }
    try:
        cal = yf_ticker.calendar
        if isinstance(cal, dict):
            ed = cal.get("Earnings Date")
            if isinstance(ed, list) and ed:
                first_d = ed[0]
                cal_data["next_earnings_date"] = first_d.isoformat() if hasattr(first_d, "isoformat") else str(first_d)
            elif hasattr(ed, "isoformat"):
                cal_data["next_earnings_date"] = ed.isoformat()

            exd = cal.get("Ex-Dividend Date")
            if hasattr(exd, "isoformat"):
                cal_data["ex_dividend_date"] = exd.isoformat()

            cal_data["eps_estimate_avg"] = _sf(cal.get("Earnings Average"))
            cal_data["eps_estimate_low"] = _sf(cal.get("Earnings Low"))
            cal_data["eps_estimate_high"] = _sf(cal.get("Earnings High"))
            cal_data["revenue_estimate_avg"] = _sf(cal.get("Revenue Average"))
    except Exception:
        pass
    return cal_data


def _compute_piotroski_f_score(annual_chron: list[dict[str, Any]]) -> dict[str, Any]:
    """Computes real Piotroski F-Score (0 to 9) from the last 2 annual statements."""
    if len(annual_chron) < 2:
        return {"score": None, "max_score": 9, "label": "N/D", "criteria": []}

    curr = annual_chron[-1]
    prev = annual_chron[-2]
    criteria: list[dict[str, Any]] = []

    def add_test(name: str, passed: bool | None, detail: str) -> None:
        criteria.append({"name": name, "passed": bool(passed) if passed is not None else False, "available": passed is not None, "detail": detail})

    ta_curr = curr.get("total_assets")
    ta_prev = prev.get("total_assets")
    ni_curr = curr.get("net_income")
    ni_prev = prev.get("net_income")
    ocf_curr = curr.get("operating_cf")

    roa_curr = (ni_curr / ta_curr) if (ni_curr is not None and ta_curr and ta_curr > 0) else None
    roa_prev = (ni_prev / ta_prev) if (ni_prev is not None and ta_prev and ta_prev > 0) else None

    # 1. ROA > 0
    add_test("1. ROA Positivo", (roa_curr > 0) if roa_curr is not None else None, f"ROA: {roa_curr*100:.1f}%" if roa_curr is not None else "N/D")
    # 2. Operating Cash Flow > 0
    add_test("2. Caixa Operacional Positivo", (ocf_curr > 0) if ocf_curr is not None else None, "FCO > 0" if (ocf_curr and ocf_curr > 0) else "FCO <= 0")
    # 3. Delta ROA > 0
    add_test("3. Evolução do ROA (YoY)", (roa_curr > roa_prev) if (roa_curr is not None and roa_prev is not None) else None, "ROA subiu vs ano anterior" if (roa_curr and roa_prev and roa_curr > roa_prev) else "ROA estável/menor")
    # 4. Accruals (OCF > Net Income)
    add_test("4. Qualidade do Lucro (FCO > Lucro)", (ocf_curr > ni_curr) if (ocf_curr is not None and ni_curr is not None) else None, "Caixa supera lucro contábil" if (ocf_curr is not None and ni_curr is not None and ocf_curr > ni_curr) else "Lucro contábil > FCO")

    # 5. Lower Leverage (Debt/Assets)
    lev_curr = (curr["total_debt"] / ta_curr) if (curr.get("total_debt") is not None and ta_curr) else None
    lev_prev = (prev["total_debt"] / ta_prev) if (prev.get("total_debt") is not None and ta_prev) else None
    add_test("5. Redução de Alavancagem", (lev_curr <= lev_prev) if (lev_curr is not None and lev_prev is not None) else None, f"Dívida/Ativos: {lev_curr*100:.1f}%" if lev_curr is not None else "Sem dívida reportada")

    # 6. Higher Current Ratio
    cr_curr = (curr["current_assets"] / curr["current_liabilities"]) if (curr.get("current_assets") and curr.get("current_liabilities")) else None
    cr_prev = (prev["current_assets"] / prev["current_liabilities"]) if (prev.get("current_assets") and prev.get("current_liabilities")) else None
    add_test("6. Melhora na Liquidez Corrente", (cr_curr >= cr_prev) if (cr_curr is not None and cr_prev is not None) else None, f"Liquidez: {cr_curr:.2f}x" if cr_curr is not None else "N/D")

    # 7. No New Shares Dilution
    sh_curr = curr.get("shares")
    sh_prev = prev.get("shares")
    add_test("7. Sem Diluição Acionária", (sh_curr <= sh_prev * 1.01) if (sh_curr and sh_prev) else None, "Base acionária preservada" if (sh_curr and sh_prev and sh_curr <= sh_prev * 1.01) else "Emissão ou N/D")

    # 8. Higher Gross Margin
    gm_curr = curr.get("gross_margin_pct")
    gm_prev = prev.get("gross_margin_pct")
    add_test("8. Expansão de Margem Bruta", (gm_curr >= gm_prev) if (gm_curr is not None and gm_prev is not None) else None, f"Margem Bruta: {gm_curr:.1f}%" if gm_curr is not None else "N/D")

    # 9. Higher Asset Turnover
    at_curr = (curr["revenue"] / ta_curr) if (curr.get("revenue") and ta_curr) else None
    at_prev = (prev["revenue"] / ta_prev) if (prev.get("revenue") and ta_prev) else None
    add_test("9. Ganho de Giro do Ativo", (at_curr >= at_prev) if (at_curr is not None and at_prev is not None) else None, f"Giro: {at_curr:.2f}x" if at_curr is not None else "N/D")

    score = sum(1 for c in criteria if c["passed"])
    label = "Excelente (Forte)" if score >= 7 else "Saudável" if score >= 5 else "Frágil / Atenção"
    return {"score": score, "max_score": 9, "label": label, "criteria": criteria}


def build_financials_and_masters(
    yf_ticker: yf.Ticker,
    info: dict[str, Any],
    price: float | None,
    currency: str,
    asset_class: str,
    div_data: dict[str, Any],
    company_name: str,
) -> dict[str, Any]:
    # 1. Extract Annual & Quarterly Statements
    inc_a = bs_a = cf_a = None
    inc_q = bs_q = cf_q = None

    if asset_class not in {"ETF", "Cripto", "FII"}:
        try:
            inc_a = yf_ticker.income_stmt
            bs_a = yf_ticker.balance_sheet
            cf_a = yf_ticker.cashflow
        except Exception:
            pass
        try:
            inc_q = yf_ticker.quarterly_income_stmt
            bs_q = yf_ticker.quarterly_balance_sheet
            cf_q = yf_ticker.quarterly_cashflow
        except Exception:
            pass

    annual_chron: list[dict[str, Any]] = []
    if inc_a is not None and not inc_a.empty:
        cols = sorted(list(inc_a.columns))[-4:]
        for col in cols:
            yr_label = str(col.year) if hasattr(col, "year") else str(col)[:4]
            d_str = col.strftime("%Y-%m-%d") if hasattr(col, "strftime") else str(col)[:10]
            snap = _extract_period_snapshot(inc_a, bs_a, cf_a, col, yr_label, d_str)
            if snap["revenue"] is not None or snap["net_income"] is not None:
                annual_chron.append(snap)

    quarters_chron: list[dict[str, Any]] = []
    if inc_q is not None and not inc_q.empty:
        cols_q = sorted(list(inc_q.columns))[-6:]
        for col in cols_q:
            q_label = _quarter_label(col)
            d_str = col.strftime("%Y-%m-%d") if hasattr(col, "strftime") else str(col)[:10]
            snap = _extract_period_snapshot(inc_q, bs_q, cf_q, col, q_label, d_str)
            if snap["revenue"] is not None or snap["net_income"] is not None:
                quarters_chron.append(snap)

    semiannual_chron = _aggregate_semiannual(quarters_chron) if quarters_chron else []
    release_diagnosis = _build_latest_release_diagnosis(quarters_chron, annual_chron, company_name)
    earnings_calendar = _extract_earnings_calendar(yf_ticker)
    piotroski = _compute_piotroski_f_score(annual_chron)

    # 2. Compute Deep Ratios for Masters (ROIC, Owner Earnings, 3Y Avg Dividends, Growth)
    latest_a = annual_chron[-1] if annual_chron else {}
    shares = (
        _sf(info.get("sharesOutstanding"))
        or latest_a.get("shares")
    )
    eps = _sf(info.get("trailingEps"))
    if eps is None and latest_a.get("net_income") and shares and shares > 0:
        eps = latest_a["net_income"] / shares

    bvps = _sf(info.get("bookValue"))
    if bvps is None and latest_a.get("equity") and shares and shares > 0:
        bvps = latest_a["equity"] / shares

    pe = _sf(info.get("trailingPE")) or ((price / eps) if (price and eps and eps > 0) else None)
    pb = _sf(info.get("priceToBook")) or ((price / bvps) if (price and bvps and bvps > 0) else None)
    roe_pct = (_sf(info.get("returnOnEquity")) or 0) * 100 if _sf(info.get("returnOnEquity")) is not None else None
    gross_margin_pct = (_sf(info.get("grossMargins")) * 100) if _sf(info.get("grossMargins")) is not None else latest_a.get("gross_margin_pct")
    net_margin_pct = (_sf(info.get("profitMargins")) * 100) if _sf(info.get("profitMargins")) is not None else latest_a.get("net_margin_pct")
    current_ratio = _sf(info.get("currentRatio"))
    if current_ratio is None and latest_a.get("current_assets") and latest_a.get("current_liabilities"):
        current_ratio = latest_a["current_assets"] / latest_a["current_liabilities"]

    dte_pct = _sf(info.get("debtToEquity"))

    # ROIC = NOPAT / Invested Capital (assuming 25% effective tax rate when positive EBIT)
    ebit_val = latest_a.get("ebit") or _sf(info.get("ebitda"))
    inv_cap = latest_a.get("invested_capital")
    if inv_cap is None and latest_a.get("equity") is not None and latest_a.get("net_debt") is not None:
        inv_cap = latest_a["equity"] + max(0.0, latest_a["net_debt"])
    roic_pct = round(((ebit_val * 0.75) / inv_cap) * 100, 2) if (ebit_val and inv_cap and inv_cap > 0) else None

    # Owner Earnings (Buffett) = Net Income + D&A - |Capex|
    ni_val = latest_a.get("net_income") or _sf(info.get("netIncomeToCommon"))
    da_val = latest_a.get("depreciation") or 0.0
    capex_abs = abs(latest_a["capex"]) if latest_a.get("capex") is not None else None
    owner_earnings = None
    if ni_val is not None and capex_abs is not None:
        owner_earnings = ni_val + da_val - capex_abs
    elif _sf(info.get("freeCashflow")) is not None:
        owner_earnings = _sf(info.get("freeCashflow"))
    elif latest_a.get("free_cash_flow") is not None:
        owner_earnings = latest_a["free_cash_flow"]

    net_debt_val = latest_a.get("net_debt")
    if net_debt_val is None and _sf(info.get("totalDebt")) is not None:
        net_debt_val = _sf(info.get("totalDebt")) - (_sf(info.get("totalCash")) or 0.0)

    net_debt_to_earnings = (
        round(net_debt_val / ni_val, 2)
        if (net_debt_val is not None and ni_val and ni_val > 0)
        else None
    )
    capex_to_earnings_pct = (
        round((capex_abs / ni_val) * 100, 1)
        if (capex_abs is not None and ni_val and ni_val > 0)
        else None
    )

    # Multi-year Revenue / Earnings CAGR
    rev_cagr_pct = None
    if len(annual_chron) >= 2 and annual_chron[0].get("revenue") and annual_chron[-1].get("revenue"):
        r0 = annual_chron[0]["revenue"]
        r1 = annual_chron[-1]["revenue"]
        n_yrs = max(1, len(annual_chron) - 1)
        if r0 > 0 and r1 > 0:
            rev_cagr_pct = round(((r1 / r0) ** (1 / n_yrs) - 1) * 100, 2)

    growth_est_pct = rev_cagr_pct if rev_cagr_pct is not None else ((_sf(info.get("revenueGrowth")) or 0.05) * 100)
    growth_clamped = max(2.0, min(14.0, growth_est_pct))

    # --- MASTER 1: BENJAMIN GRAHAM ---
    graham_classic = (
        round(math.sqrt(22.5 * eps * bvps), 2)
        if (eps and bvps and eps > 0 and bvps > 0)
        else None
    )
    graham_growth = (
        round(eps * (8.5 + 2.0 * min(10.0, max(0.0, growth_est_pct))) * (4.4 / 5.5), 2)
        if (eps and eps > 0)
        else None
    )
    graham_number_mult = round(pe * pb, 2) if (pe and pb and pe > 0 and pb > 0) else None
    graham_upside_pct = (
        round(((graham_classic - price) / price) * 100, 1)
        if (graham_classic and price and price > 0)
        else None
    )

    graham_checks = [
        {
            "rule": "Liquidez Corrente ≥ 1,50x",
            "value": f"{current_ratio:.2f}x" if current_ratio is not None else "N/D",
            "passed": bool(current_ratio is not None and current_ratio >= 1.5),
        },
        {
            "rule": "Dívida / Patrimônio ≤ 100%",
            "value": f"{dte_pct:.0f}%" if dte_pct is not None else "N/D",
            "passed": bool(dte_pct is not None and dte_pct <= 100),
        },
        {
            "rule": "Lucro Líquido Positivo (LPA > 0)",
            "value": f"{eps:.2f}" if eps is not None else "N/D",
            "passed": bool(eps is not None and eps > 0),
        },
        {
            "rule": "Pagadora de Dividendos (12M)",
            "value": f"{div_data.get('effective_dy_pct') or 0:.2f}%",
            "passed": bool((div_data.get("effective_dy_pct") or 0) > 0),
        },
        {
            "rule": "Crescimento Plurianual Positivo",
            "value": f"{growth_est_pct:+.1f}%" if growth_est_pct is not None else "N/D",
            "passed": bool(growth_est_pct is not None and growth_est_pct > 0),
        },
        {
            "rule": "Múltiplo P/L ≤ 15,0x",
            "value": f"{pe:.1f}x" if pe is not None else "N/D",
            "passed": bool(pe is not None and 0 < pe <= 15.0),
        },
        {
            "rule": "P/L × P/VP ≤ 22,5 (Regra de Ouro)",
            "value": f"{graham_number_mult:.1f}" if graham_number_mult is not None else "N/D",
            "passed": bool(graham_number_mult is not None and graham_number_mult <= 22.5),
        },
    ]

    # --- MASTER 2: WARREN BUFFETT (DCF / Owner Earnings & Moat) ---
    buffett_intrinsic = None
    buffett_buy_ceiling = None
    buffett_upside_pct = None
    discount_rate = 0.115 if currency == "BRL" else 0.095
    terminal_g = 0.035

    if owner_earnings and owner_earnings > 0 and shares and shares > 0:
        oe_per_share = owner_earnings / shares
        g1 = growth_clamped / 100.0
        pv_sum = 0.0
        cf_t = oe_per_share
        for yr in range(1, 11):
            # Fade growth slightly in years 6..10 toward terminal
            g_yr = g1 if yr <= 5 else (g1 + terminal_g) / 2.0
            cf_t = cf_t * (1.0 + g_yr)
            pv_sum += cf_t / ((1.0 + discount_rate) ** yr)
        terminal_val = (cf_t * (1.0 + terminal_g)) / (discount_rate - terminal_g)
        pv_terminal = terminal_val / ((1.0 + discount_rate) ** 10)
        net_cash_per_share = (-(net_debt_val) / shares) if net_debt_val is not None else 0.0
        intrinsic_raw = pv_sum + pv_terminal + (net_cash_per_share * 0.5 if net_cash_per_share < 0 else net_cash_per_share)
        if intrinsic_raw > 0:
            buffett_intrinsic = round(intrinsic_raw, 2)
            buffett_buy_ceiling = round(intrinsic_raw * 0.75, 2)  # 25% Margin of Safety
            if price and price > 0:
                buffett_upside_pct = round(((buffett_intrinsic - price) / price) * 100, 1)

    buffett_checks = [
        {
            "rule": "ROE ≥ 15% (Eficiência Superior)",
            "value": f"{roe_pct:.1f}%" if roe_pct is not None else "N/D",
            "passed": bool(roe_pct is not None and roe_pct >= 15.0),
        },
        {
            "rule": "ROIC ≥ 12% (Alocação de Capital)",
            "value": f"{roic_pct:.1f}%" if roic_pct is not None else "N/D",
            "passed": bool(roic_pct is not None and roic_pct >= 12.0),
        },
        {
            "rule": "Margem Bruta ≥ 30% (Poder de Preço / Moat)",
            "value": f"{gross_margin_pct:.1f}%" if gross_margin_pct is not None else "N/D",
            "passed": bool(gross_margin_pct is not None and gross_margin_pct >= 30.0),
        },
        {
            "rule": "Margem Líquida ≥ 15%",
            "value": f"{net_margin_pct:.1f}%" if net_margin_pct is not None else "N/D",
            "passed": bool(net_margin_pct is not None and net_margin_pct >= 15.0),
        },
        {
            "rule": "Dívida Líquida ≤ 4x Lucro Anual",
            "value": ("Caixa Líquido" if (net_debt_val is not None and net_debt_val <= 0) else f"{net_debt_to_earnings:.1f}x")
            if net_debt_to_earnings is not None or (net_debt_val is not None and net_debt_val <= 0)
            else "N/D",
            "passed": bool(
                (net_debt_val is not None and net_debt_val <= 0)
                or (net_debt_to_earnings is not None and net_debt_to_earnings <= 4.0)
            ),
        },
        {
            "rule": "Capex ≤ 50% do Lucro Líquido",
            "value": f"{capex_to_earnings_pct:.0f}%" if capex_to_earnings_pct is not None else "N/D",
            "passed": bool(capex_to_earnings_pct is not None and capex_to_earnings_pct <= 50.0),
        },
        {
            "rule": "Owner Earnings (Lucro do Dono) Positivo",
            "value": "Positivo" if (owner_earnings and owner_earnings > 0) else "Negativo/N/D",
            "passed": bool(owner_earnings is not None and owner_earnings > 0),
        },
    ]

    # --- MASTER 3: DÉCIO BAZIN & LUIZ BARSI (3-Year Dividends & Ceiling Price) ---
    avg_div_3y = None
    years_with_divs = 0
    try:
        divs_series = yf_ticker.dividends
        if divs_series is not None and not divs_series.empty:
            now_utc = datetime.now(timezone.utc)
            cutoff_3y = now_utc - timedelta(days=365 * 3)
            total_3y = 0.0
            yrs_set: set[int] = set()
            for dt_idx, val in divs_series.items():
                dt_u = dt_idx.to_pydatetime()
                if dt_u.tzinfo is None:
                    dt_u = dt_u.replace(tzinfo=timezone.utc)
                if dt_u >= cutoff_3y and float(val) > 0:
                    total_3y += float(val)
                    yrs_set.add(dt_u.year)
            years_with_divs = len(yrs_set)
            if total_3y > 0:
                avg_div_3y = round(total_3y / 3.0, 4)
    except Exception:
        pass

    div_12m = div_data.get("total_12m") or 0.0
    bazin_6 = round(div_12m / 0.06, 2) if div_12m > 0 else None
    barsi_8 = round(div_12m / 0.08, 2) if div_12m > 0 else None
    bazin_3y_avg_6 = round(avg_div_3y / 0.06, 2) if (avg_div_3y and avg_div_3y > 0) else None
    payout_pct = (_sf(info.get("payoutRatio")) * 100) if _sf(info.get("payoutRatio")) is not None else None

    bazin_checks = [
        {
            "rule": "Dividend Yield 12M ≥ 6,0%",
            "value": f"{div_data.get('effective_dy_pct') or 0:.2f}%",
            "passed": bool((div_data.get("effective_dy_pct") or 0) >= 6.0),
        },
        {
            "rule": "Pagamentos Constantes (Últimos 3 Anos)",
            "value": f"{years_with_divs}/3 anos",
            "passed": years_with_divs >= 3,
        },
        {
            "rule": "Cotação Abaixo do Preço Teto 3 Anos (6%)",
            "value": f"{bazin_3y_avg_6:.2f}" if bazin_3y_avg_6 else "N/D",
            "passed": bool(bazin_3y_avg_6 and price and price <= bazin_3y_avg_6),
        },
        {
            "rule": "Endividamento Moderado (Dív/PL ≤ 120%)",
            "value": f"{dte_pct:.0f}%" if dte_pct is not None else ("FII / Isento" if asset_class == "FII" else "N/D"),
            "passed": True if asset_class == "FII" else bool(dte_pct is not None and dte_pct <= 120),
        },
    ]

    # --- MASTER 4: PETER LYNCH (PEGY) & JOEL GREENBLATT (Magic Formula) ---
    dy_val = div_data.get("effective_dy_pct") or 0.0
    denom_pegy = (growth_est_pct or 0.0) + dy_val
    pegy_ratio = round(pe / denom_pegy, 2) if (pe and pe > 0 and denom_pegy > 1.0) else None
    lynch_status = (
        "Barganha (< 1,0x)"
        if (pegy_ratio is not None and pegy_ratio < 1.0)
        else "Preço Justo (1,0x - 1,5x)"
        if (pegy_ratio is not None and pegy_ratio <= 1.5)
        else "Esticada (> 1,5x)"
        if pegy_ratio is not None
        else "N/D"
    )

    ev = _sf(info.get("enterpriseValue"))
    earnings_yield_pct = round((ebit_val / ev) * 100, 2) if (ebit_val and ev and ev > 0) else None

    return {
        "statements": {
            "quarterly": quarters_chron,
            "semiannual": semiannual_chron,
            "annual": annual_chron,
            "latest_diagnosis": release_diagnosis,
            "earnings_calendar": earnings_calendar,
        },
        "masters": {
            "graham": {
                "fair_price_classic": graham_classic,
                "fair_price_growth": graham_growth,
                "upside_pct": graham_upside_pct,
                "pe_x_pb": graham_number_mult,
                "passed_count": sum(1 for c in graham_checks if c["passed"]),
                "total_count": len(graham_checks),
                "checks": graham_checks,
            },
            "buffett": {
                "intrinsic_value_dcf": buffett_intrinsic,
                "buy_ceiling_25pct_mos": buffett_buy_ceiling,
                "upside_pct": buffett_upside_pct,
                "owner_earnings": owner_earnings,
                "roic_pct": roic_pct,
                "discount_rate_pct": round(discount_rate * 100, 1),
                "assumed_growth_pct": round(growth_clamped, 1),
                "passed_count": sum(1 for c in buffett_checks if c["passed"]),
                "total_count": len(buffett_checks),
                "checks": buffett_checks,
            },
            "bazin_barsi": {
                "ceiling_6pct_12m": bazin_6,
                "ceiling_8pct_barsi": barsi_8,
                "ceiling_6pct_3y_avg": bazin_3y_avg_6,
                "avg_annual_div_3y": avg_div_3y,
                "payout_pct": round(payout_pct, 1) if payout_pct is not None else None,
                "passed_count": sum(1 for c in bazin_checks if c["passed"]),
                "total_count": len(bazin_checks),
                "checks": bazin_checks,
            },
            "lynch_greenblatt": {
                "pegy_ratio": pegy_ratio,
                "lynch_verdict": lynch_status,
                "earnings_yield_pct": earnings_yield_pct,
                "roic_pct": roic_pct,
                "revenue_cagr_pct": rev_cagr_pct,
            },
            "piotroski": piotroski,
        },
    }
