from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import yfinance as yf

from news_dissector import fetch_google_news_rss

_MACRO_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}
MACRO_TTL_SECONDS = 300

WORLD_BENCHMARKS = [
    ("USDBRL=X", "Dólar / Real", "R$"),
    ("^TNX", "Juros EUA 10Y", "%"),
    ("BZ=F", "Petróleo Brent", "US$"),
    ("GC=F", "Ouro Global", "US$"),
    ("^GSPC", "S&P 500 (EUA)", "pts"),
    ("^BVSP", "Ibovespa (BR)", "pts"),
    ("^VIX", "Índice VIX (Medo)", "pts"),
]


def _fetch_macro_quote(item: tuple[str, str, str]) -> dict[str, Any]:
    sym, label, unit = item
    try:
        h = yf.Ticker(sym).history(period="5d")
        if h is not None and not h.empty:
            closes = [float(c) for c in h["Close"].dropna().tolist()]
            if closes:
                curr = closes[-1]
                prev = closes[-2] if len(closes) >= 2 else curr
                chg = round(((curr - prev) / prev) * 100, 2) if prev != 0 else 0.0
                return {
                    "symbol": sym,
                    "label": label,
                    "unit": unit,
                    "value": round(curr, 2),
                    "change_pct": chg,
                }
    except Exception:
        pass
    return {"symbol": sym, "label": label, "unit": unit, "value": None, "change_pct": 0.0}


def _classify_macro_theme(title_lower: str) -> str:
    if any(k in title_lower for k in ["fed", "copom", "selic", "juros", "treasury", "inflação", "ipca", "cpi", "bce"]):
        return "Juros & Bancos Centrais"
    if any(k in title_lower for k in ["petróleo", "brent", "opep", "minério", "ouro", "commodity", "energia"]):
        return "Commodities & Energia"
    if any(k in title_lower for k in ["china", "pib", "recessão", "crescimento", "eua", "europa", "emprego", "payroll"]):
        return "Atividade Global & PIB"
    if any(k in title_lower for k in ["tarifa", "guerra", "geopol", "sanç", "comércio", "trump", "fiscal"]):
        return "Geopolítica & Fiscal"
    return "Mercados Globais & Câmbio"


def get_world_macro_snapshot() -> dict[str, Any]:
    now = time.time()
    if _MACRO_CACHE["data"] and (now - _MACRO_CACHE["ts"] < MACRO_TTL_SECONDS):
        return _MACRO_CACHE["data"]

    with ThreadPoolExecutor(max_workers=7) as pool:
        indicators = list(pool.map(_fetch_macro_quote, WORLD_BENCHMARKS))

    world_news_raw = fetch_google_news_rss(
        query="economia global Fed juros Selic petróleo China mercados bolsas",
        is_br=True,
        limit=8,
    )
    world_news: list[dict[str, Any]] = []
    for item in world_news_raw:
        world_news.append(
            {
                "title": item["title"],
                "publisher": item["publisher"],
                "published_at": item["published_at"],
                "link": item["link"],
                "theme": _classify_macro_theme(item["title"].lower()),
            }
        )

    ind_map = {i["symbol"]: i for i in indicators}
    vix_val = (ind_map.get("^VIX") or {}).get("value") or 18.0
    tnx_val = (ind_map.get("^TNX") or {}).get("value") or 4.2

    if vix_val >= 25:
        regime = "Aversão a Risco Global (Risk-Off / Alta Volatilidade)"
    elif vix_val <= 16 and tnx_val <= 4.4:
        regime = "Apetite a Risco Construtivo (Risk-On Global)"
    else:
        regime = "Seletividade Institucional (Juros & Qualidade em Foco)"

    snapshot = {
        "regime": regime,
        "indicators": indicators,
        "world_news": world_news,
    }
    _MACRO_CACHE["ts"] = now
    _MACRO_CACHE["data"] = snapshot
    return snapshot


def _fmt_bi(val: float | None, curr: str) -> str:
    if val is None:
        return "N/D"
    pref = "R$ " if curr == "BRL" else "US$ "
    a = abs(val)
    s = "-" if val < 0 else ""
    if a >= 1e9:
        return f"{s}{pref}{a/1e9:.2f} bi"
    if a >= 1e6:
        return f"{s}{pref}{a/1e6:.1f} mi"
    return f"{s}{pref}{a:,.0f}"


def explain_and_cross_analyze(stock_bundle: dict[str, Any]) -> dict[str, Any]:
    """
    1. Explains the Balance Sheet line-by-line (Liquidity, Cash Conversion, DuPont ROE, Capex Cycle)
    2. Crosses the company's Balance Sheet & Sector with Live World Macro Indicators & Global News
    """
    macro = get_world_macro_snapshot()
    ind_map = {i["symbol"]: i for i in macro["indicators"]}

    curr = stock_bundle.get("currency") or "BRL"
    asset_class = stock_bundle.get("asset_class") or "Ação"
    name = stock_bundle.get("company_name") or stock_bundle.get("display_ticker")
    sector = (stock_bundle.get("sector") or "").lower()
    industry = (stock_bundle.get("industry") or "").lower()
    f = stock_bundle.get("fundamentals") or {}
    st = stock_bundle.get("statements") or {}
    annuals = st.get("annual") or []
    quarters = st.get("quarterly") or []
    latest = quarters[-1] if quarters else (annuals[-1] if annuals else {})
    latest_a = annuals[-1] if annuals else latest

    # --- PART 1: DIDACTIC BALANCE SHEET EXPLANATION ---
    explainer_cards: list[dict[str, str]] = []

    # 1. Patrimonial Structure & Liquidity
    cash = latest.get("cash")
    debt = latest.get("total_debt")
    net_debt = latest.get("net_debt")
    cr = f.get("current_ratio")
    if cash is not None or debt is not None:
        if net_debt is not None and net_debt <= 0:
            pat_text = (
                f"O balanço mostra uma fortaleza financeira: {name} possui {_fmt_bi(cash, curr)} em caixa contra "
                f"{_fmt_bi(debt or 0, curr)} de dívida bruta — ou seja, opera com CAIXA LÍQUIDO de {_fmt_bi(abs(net_debt), curr)}. "
                + (f"A liquidez corrente de {cr:.2f}x confirma folga para honrar todas as obrigações dos próximos 12 meses." if cr else "")
            )
            pat_status = "Fortaleza / Caixa Líquido"
        else:
            pat_text = (
                f"No fechamento de {latest.get('label', 'referência')}, a empresa detinha {_fmt_bi(cash, curr)} em caixa imediato "
                f"frente a {_fmt_bi(debt, curr)} em dívida total, resultando em Dívida Líquida de {_fmt_bi(net_debt, curr)}. "
                + (
                    f"Com liquidez corrente de {cr:.2f}x, {'os ativos de curto prazo cobrem com segurança os passivos imediatos.' if cr >= 1.1 else 'o capital de giro de curto prazo exige gestão rigorosa de caixa.'}"
                    if cr
                    else ""
                )
            )
            pat_status = "Equilibrado" if (cr and cr >= 1.2) else "Monitorar Giro"
    elif asset_class in {"FII", "Fiagro", "FI-Infra"}:
        pb = f.get("pb_ratio")
        dy = f.get("dividend_yield_pct")
        pat_text = (
            f"Por ser um {asset_class}, a leitura patrimonial foca na relação entre preço de tela e valor patrimonial dos imóveis/CRIs "
            f"(P/VP atual de {pb:.2f}x) somada à geração recorrente de caixa distribuível (DY 12M de {dy or 0:.2f}%)."
            if pb
            else f"Estrutura fiduciária de {asset_class} voltada à distribuição isenta de rendimentos mensais (DY 12M de {dy or 0:.2f}%)."
        )
        pat_status = "Desconto Patrimonial" if (pb and pb < 1.0) else "Patrimônio Fiduciário"
    else:
        pat_text = "Ativo avaliado primordialmente por valor de mercado, liquidez e fluxo institucional."
        pat_status = "Estrutura de Mercado"

    explainer_cards.append(
        {
            "title": "1. Estrutura Patrimonial (Caixa vs Dívida & Curto Prazo)",
            "badge": pat_status,
            "explanation": pat_text,
        }
    )

    # 2. Quality of Earnings (DRE Profit vs Real Cash Flow DFC)
    ni = latest_a.get("net_income")
    ocf = latest_a.get("operating_cf")
    fcf = latest_a.get("free_cash_flow")
    if ni is not None and ocf is not None:
        ratio_ocf = (ocf / ni) * 100 if ni > 0 else 0
        q_text = (
            f"O lucro contábil na DRE foi de {_fmt_bi(ni, curr)}, enquanto o dinheiro efetivamente gerado pela operação (FCO) foi de {_fmt_bi(ocf, curr)}. "
            + (
                f"Isso significa que {ratio_ocf:.0f}% do lucro virou caixa operacional real — excelente qualidade contábil. "
                if ratio_ocf >= 90
                else "Parte do lucro ficou retida em contas a receber ou estoques (capital de giro). "
                if ni > 0
                else "Resultado contábil pressionado no exercício. "
            )
            + (f"Após descontar investimentos (Capex), sobraram {_fmt_bi(fcf, curr)} de Caixa Livre (FCF) limpo para dividendos, recompras ou redução de dívida." if fcf is not None else "")
        )
        q_badge = "Alta Conversão em Caixa" if (ni > 0 and ocf >= ni * 0.9) else "Atenção ao Giro"
    else:
        q_text = "Para fundos e ETFs, o fluxo de caixa é refletido diretamente nos proventos líquidos pagos mensal/trimestralmente aos cotistas."
        q_badge = "Fluxo Direto"

    explainer_cards.append(
        {
            "title": "2. Qualidade do Lucro (DRE Contábil vs Dinheiro Real na DFC)",
            "badge": q_badge,
            "explanation": q_text,
        }
    )

    # 3. DuPont ROE Decomposition
    roe = f.get("roe_pct")
    nm = f.get("profit_margin_pct")
    ta = latest_a.get("total_assets")
    rev_a = latest_a.get("revenue")
    eq_a = latest_a.get("equity")
    if roe is not None and nm is not None and ta and rev_a and eq_a and ta > 0 and eq_a > 0:
        turnover = rev_a / ta
        equity_mult = ta / eq_a
        driver = (
            "Margem Elevada (forte diferencial competitivo / poder de precificação)"
            if nm >= 16
            else "Giro Rápido de Ativos (eficiência comercial e escala)"
            if turnover >= 0.85
            else "Alavancagem Financeira (uso de capital de terceiros no balanço)"
        )
        dupont_text = (
            f"Pela Análise DuPont, o ROE de {roe:.1f}% é fruto de: Margem Líquida ({nm:.1f}%) × Giro do Ativo ({turnover:.2f}x) × "
            f"Multiplicador de Alavancagem ({equity_mult:.2f}x). O verdadeiro motor da rentabilidade desta empresa é: {driver}."
        )
        dupont_badge = f"ROE {roe:.1f}%"
    elif roe is not None:
        dupont_text = f"Retorno sobre Patrimônio Líquido (ROE) de {roe:.1f}%, medindo quanto lucro a companhia gera para cada R$ 100 de capital próprio dos acionistas."
        dupont_badge = f"ROE {roe:.1f}%"
    else:
        dupont_text = "Métrica de ROE corporativo substituída pelo Yield patrimonial e retorno total ajustado à volatilidade."
        dupont_badge = "Yield Patrimonial"

    explainer_cards.append(
        {
            "title": "3. Decomposição DuPont — De Onde Vem a Rentabilidade?",
            "badge": dupont_badge,
            "explanation": dupont_text,
        }
    )

    # 4. Capex vs Depreciation Cycle
    capex_v = abs(latest_a["capex"]) if latest_a.get("capex") is not None else None
    dep_v = abs(latest_a["depreciation"]) if latest_a.get("depreciation") is not None else None
    if capex_v and dep_v and dep_v > 0:
        cap_dep = capex_v / dep_v
        if cap_dep >= 1.3:
            cap_text = (
                f"A empresa investiu {_fmt_bi(capex_v, curr)} em Capex contra {_fmt_bi(dep_v, curr)} de depreciação ({cap_dep:.2f}x). "
                "Quando o Capex supera com folga a depreciação, a companhia está em CICLO DE EXPANSÃO de capacidade futura, e não apenas manutenção."
            )
            cap_badge = "Ciclo de Expansão"
        elif cap_dep >= 0.8:
            cap_text = (
                f"Capex ({_fmt_bi(capex_v, curr)}) caminha próximo à depreciação ({_fmt_bi(dep_v, curr)} • {cap_dep:.2f}x), "
                "indicando negócio maduro com baixa exigência de capital incremental e maior sobra para dividendos."
            )
            cap_badge = "Maturidade / Geradora de Caixa"
        else:
            cap_text = (
                f"Capex ({_fmt_bi(capex_v, curr)}) abaixo da depreciação ({_fmt_bi(dep_v, curr)} • {cap_dep:.2f}x), "
                "sinalizando contenção de investimentos e foco em preservação de caixa."
            )
            cap_badge = "Contenção de Capex"
        explainer_cards.append(
            {
                "title": "4. Ciclo de Investimentos (Capex vs Depreciação)",
                "badge": cap_badge,
                "explanation": cap_text,
            }
        )

    # --- PART 2: WORLD MACRO × COMPANY BALANCE SHEET CROSS-ANALYSIS ---
    usd = ind_map.get("USDBRL=X") or {}
    tnx = ind_map.get("^TNX") or {}
    brent = ind_map.get("BZ=F") or {}
    vix = ind_map.get("^VIX") or {}

    dte = f.get("debt_to_equity") or 0
    is_net_cash = net_debt is not None and net_debt <= 0

    cross_vectors: list[dict[str, str]] = []

    # Vector 1: Global Rates (^TNX) & Selic vs Debt in Balance Sheet
    tnx_v = tnx.get("value")
    if is_net_cash:
        rate_impact = "Positivo / Blindado"
        rate_desc = (
            f"Com Treasury 10Y global em {tnx_v or '—'}% e juros restritivos, empresas endividadas sofrem, "
            f"mas o CAIXA LÍQUIDO no balanço de {name} gera receita financeira líquida e cria vantagem competitiva contra rivais alavancados."
        )
    elif asset_class in {"FII", "Fiagro", "FI-Infra", "REIT (Internacional)"}:
        rate_impact = "Alta Sensibilidade"
        rate_desc = (
            f"Juros longos globais ({tnx_v or '—'}%) e curva Selic afetam diretamente a precificação da cota dos fundos imobiliários: "
            "fechamento da curva de juros destrava forte ganho de capital, enquanto alta de juros exige prêmio (spread) maior no Dividend Yield."
        )
    elif dte > 120:
        rate_impact = "Vento Contrário (Atenção)"
        rate_desc = (
            f"Com alavancagem Dívida/PL de {dte:.0f}% no balanço, juros globais em {tnx_v or '—'}% e custo de dívida elevado "
            "consomem parte relevante do EBIT em despesas financeiras e aumentam a taxa de desconto (WACC) no modelo de Buffett."
        )
    else:
        rate_impact = "Moderado / Controlado"
        rate_desc = (
            f"Alavancagem equilibrada (Dívida/PL {dte:.0f}%) protege o resultado líquido de choques severos na curva de juros global ({tnx_v or '—'}%)."
        )

    cross_vectors.append(
        {
            "vector": "Juros Mundiais (US 10Y / Selic) × Endividamento do Balanço",
            "impact": rate_impact,
            "analysis": rate_desc,
        }
    )

    # Vector 2: USD/BRL Currency Exposure
    usd_v = usd.get("value")
    usd_chg = usd.get("change_pct") or 0
    is_exporter_or_usd = (
        curr == "USD"
        or asset_class in {"BDR", "Ação Internacional", "REIT (Internacional)"}
        or any(k in sector + " " + industry for k in ["oil", "gas", "energy", "mining", "metals", "steel", "paper", "pulp", "industrial", "machinery", "aerospace", "agricultural"])
    )
    if is_exporter_or_usd:
        fx_impact = "Proteção Cambial / Dolarizado"
        fx_desc = (
            f"Com Dólar a R$ {usd_v or '—'} ({usd_chg:+.2f}% hoje), este ativo possui receitas ou patrimônio atrelados a moeda forte/exportação, "
            "funcionando como hedge natural contra desvalorizações do Real."
        )
    else:
        fx_impact = "Exposição Doméstica (BRL)"
        fx_desc = (
            f"Receitas concentradas na economia doméstica; repiques do Dólar (atual R$ {usd_v or '—'}) podem pressionar custos de insumos importados e inflação, exigindo repasse de preço para defender a margem bruta."
        )

    cross_vectors.append(
        {
            "vector": "Câmbio (US$/R$) × Estrutura de Receitas e Custos",
            "impact": fx_impact,
            "analysis": fx_desc,
        }
    )

    # Vector 3: Commodities & Global Cycle (Brent / Gold / China)
    brent_v = brent.get("value")
    brent_chg = brent.get("change_pct") or 0
    if any(k in sector + " " + industry for k in ["oil", "gas", "energy"]):
        comm_impact = "Correlação Direta c/ Brent"
        comm_desc = (
            f"Petróleo Brent negociado a US$ {brent_v or '—'}/barril ({brent_chg:+.2f}%). Cada US$ 5 de variação no Brent altera diretamente "
            "a geração de EBITDA, o fluxo de caixa livre e o potencial de dividendos extraordinários nos próximos trimestres."
        )
    elif any(k in sector + " " + industry for k in ["metals", "mining", "steel", "basic materials"]):
        comm_impact = "Ciclo Global & China"
        comm_desc = (
            "Altamente sensível à demanda industrial asiática/chinesa e preços internacionais de minério/metais. "
            "Margens no balanço dependem da disciplina de custo-caixa (C1) frente às oscilações da commodity."
        )
    elif any(k in sector + " " + industry for k in ["tech", "semiconductor", "software"]):
        comm_impact = "Ciclo Global de IA & Capex Tech"
        comm_desc = (
            "Resultados impulsionados pelo ciclo global de investimentos em Data Centers, Cloud e IA, "
            "com baixa dependência direta de petróleo, mas alta sensibilidade a múltiplos e juros americanos."
        )
    else:
        comm_impact = "Impacto Indireto (Inflação/Frete)"
        comm_desc = (
            f"Brent em US$ {brent_v or '—'} afeta indiretamente custos logísticos, energia e inflação ao consumidor, "
            "influenciando o poder de compra dos clientes e a margem operacional."
        )

    cross_vectors.append(
        {
            "vector": "Commodities & Ciclo Mundial × Margens Operacionais",
            "impact": comm_impact,
            "analysis": comm_desc,
        }
    )

    # Vector 4: World Volatility (VIX) & Combined News Flow
    vix_v = vix.get("value") or 18
    comp_news_score = (stock_bundle.get("news") or {}).get("overall_score") or 0
    beta = f.get("beta")
    cross_vectors.append(
        {
            "vector": "Sentimento Global (VIX & Notícias Mundiais) × Fluxo do Papel",
            "impact": f"Regime: {macro['regime'].split('(')[0].strip()}",
            "analysis": (
                f"Índice de medo VIX em {vix_v} pts"
                + (f" e Beta do ativo em {beta:.2f}x" if beta else "")
                + f", combinado ao sentimento das notícias específicas de {name} (índice {comp_news_score:+d}). "
                + (
                    "Ambiente favorece acumulação gradual em empresas geradoras de caixa comprovado no balanço."
                    if vix_v < 23
                    else "Volatilidade global elevada pede exigência rigorosa de margem de segurança (Graham/Buffett) antes de novos aportes."
                )
            ),
        }
    )

    strategic_synthesis = (
        f"Cruzando o balanço mais recente de {name} com o regime macro atual ({macro['regime']}), "
        f"observamos {pat_status.lower()} no balanço e {rate_impact.lower()} frente aos juros mundiais ({tnx_v or '—'}%). "
        f"{fx_desc}"
    )

    return {
        "macro_snapshot": macro,
        "balance_explainer": explainer_cards,
        "cross_vectors": cross_vectors,
        "strategic_synthesis": strategic_synthesis,
    }
