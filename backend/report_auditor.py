from __future__ import annotations

import io
import os
import re
from typing import Any

import httpx
from pypdf import PdfReader

POSITIVE_FORENSIC_PATTERNS: list[tuple[str, str, int]] = [
    (r"recorde de receita|receita recorde|record revenue", "Receita recorde reportada no período", 18),
    (r"expans[ãa]o de margem|ganho de margem|margin expansion", "Expansão de margens operacionais", 18),
    (r"redu[çc][ãa]o da alavancagem|desalavancagem|queda da d[íi]vida l[íi]quida|deleveraging", "Desalavancagem / queda da dívida líquida", 20),
    (r"forte gera[çc][ãa]o de caixa|fluxo de caixa livre positivo|strong free cash flow", "Forte geração de caixa livre (FCF)", 18),
    (r"queda (?:na|da) vac[âa]ncia|redu[çc][ãa]o (?:na|da) vac[âa]ncia|vac[âa]ncia zero", "Redução na taxa de vacância do portfólio", 18),
    (r"aumento (?:no|do) lucro|crescimento do lucro|lucro l[íi]quido cresceu|net income grew", "Crescimento confirmado no lucro líquido", 16),
    (r"ganho de market share|participa[çc][ãa]o de mercado", "Ganho de participação de mercado (market share)", 14),
    (r"revis[ãa]o positiva|elevou o guidance|raised guidance", "Revisão altista de projeções (Guidance)", 22),
    (r"inadimpl[êe]ncia zero|queda (?:na|da) inadimpl[êe]ncia", "Inadimplência controlada ou em queda", 15),
    (r"efici[êe]ncia operacional|dilui[çc][ãa]o de despesas|redu[çc][ãa]o de custos", "Diluição de custos e ganho de eficiência", 14),
]

NEGATIVE_FORENSIC_PATTERNS: list[tuple[str, str, int]] = [
    (r"preju[íi]zo l[íi]quido|net loss", "Registro de prejuízo líquido no exercício/trimestre", -24),
    (r"queima de caixa|consumo de caixa|cash burn|fluxo de caixa livre negativo", "Consumo / queima de caixa operacional ou livre", -20),
    (r"aumento da alavancagem|alta da d[íi]vida|aumento do endividamento", "Elevação do endividamento / alavancagem", -18),
    (r"compress[ãa]o de margem|queda de margem|press[ãa]o nas margens|margin compression", "Compressão de margens operacionais", -18),
    (r"impairment|baixa cont[áa]bil|write-off|write-down", "Baixa contábil (Impairment) de ativos", -22),
    (r"covenant|waiver|renegocia[çc][ãa]o de d[íi]vida|recupera[çc][ãa]o judicial", "Alerta crítico de crédito / Covenants / Dívida", -30),
    (r"aumento (?:na|da) vac[âa]ncia|alta na vac[âa]ncia", "Aumento na vacância física ou financeira", -18),
    (r"aumento (?:na|da) inadimpl[êe]ncia|atraso no pagamento|default", "Aumento de inadimplência na carteira", -22),
    (r"reduziu o guidance|corte de guidance|lowered guidance|revis[ãa]o negativa", "Corte ou revisão negativa de Guidance", -24),
    (r"efeitos? n[ãa]o[- ]recorrentes?|ajustes? extraordin[áa]rios?", "Presença relevante de itens não-recorrentes no resultado", -10),
]

KPI_EXTRACTORS: list[tuple[str, str]] = [
    ("Receita Líquida", r"(?:receita operacional l[íi]quida|receita l[íi]quida|net revenue)[^\n\r]{0,70}?(?:R\$|US\$|\$)?\s*[\d\.,]+\s*(?:milh[õo]es|bilh[õo]es|mi|bi|M|B)?"),
    ("EBITDA", r"(?:ebitda ajustado|ebitda|adjusted ebitda)[^\n\r]{0,70}?(?:R\$|US\$|\$)?\s*[\d\.,]+\s*(?:milh[õo]es|bilh[õo]es|mi|bi|M|B)?"),
    ("Margem EBITDA", r"(?:margem ebitda|ebitda margin)[^\n\r]{0,50}?[\d\.,]+\s*%"),
    ("Lucro / Prejuízo Líquido", r"(?:lucro l[íi]quido|preju[íi]zo l[íi]quido|net income)[^\n\r]{0,70}?(?:R\$|US\$|\$)?\s*[\d\.,]+\s*(?:milh[õo]es|bilh[õo]es|mi|bi|M|B)?"),
    ("Alavancagem (Dív. Líq/EBITDA)", r"(?:d[íi]vida l[íi]quida\s*/\s*ebitda|alavancagem|net debt\s*/\s*ebitda)[^\n\r]{0,50}?[\d\.,]+\s*x"),
    ("ROE / ROIC", r"(?:\broe\b|\broic\b)[^\n\r]{0,45}?[\d\.,]+\s*%"),
    ("Fluxo de Caixa Livre", r"(?:fluxo de caixa livre|gera[çc][ãa]o de caixa livre|free cash flow)[^\n\r]{0,70}?(?:R\$|US\$|\$)?\s*[\d\.,]+\s*(?:milh[õo]es|bilh[õo]es|mi|bi|M|B)?"),
    ("Vacância (FII)", r"(?:vac[âa]ncia f[íi]sica|vac[âa]ncia financeira|taxa de vac[âa]ncia)[^\n\r]{0,45}?[\d\.,]+\s*%"),
    ("Rendimento / Cota", r"(?:rendimento distribu[íi]do|dividendo por a[çc][ãa]o|provento de)[^\n\r]{0,55}?(?:R\$|US\$)\s*[\d\.,]+"),
]


def extract_text_from_upload(filename: str, content_bytes: bytes) -> tuple[str, int]:
    fname_lower = (filename or "").lower()
    if fname_lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content_bytes))
        pages_text: list[str] = []
        max_pages = min(len(reader.pages), 60)
        for i in range(max_pages):
            try:
                t = reader.pages[i].extract_text() or ""
                if t.strip():
                    pages_text.append(t)
            except Exception:
                continue
        return "\n\n".join(pages_text), len(reader.pages)

    # Plain text / Markdown / CSV / HTML
    for enc in ("utf-8", "latin-1", "cp1252"):
        try:
            decoded = content_bytes.decode(enc)
            return decoded, max(1, len(decoded) // 3000)
        except Exception:
            continue
    return content_bytes.decode("utf-8", errors="ignore"), 1


def _extract_verbatim_highlights(text: str, max_quotes: int = 6) -> list[str]:
    sentences = re.split(r"(?<=[\.\!\?])\s+|\n+", text)
    scored: list[tuple[int, str]] = []
    keywords = [
        "receita", "ebitda", "lucro", "margem", "caixa", "dívida", "alavancagem",
        "vacância", "guidance", "crescimento", "trimestre", "semestre", "rendimento",
        "revenue", "income", "margin", "cash flow", "debt",
    ]
    for s in sentences:
        clean = re.sub(r"\s+", " ", s).strip()
        if len(clean) < 45 or len(clean) > 320:
            continue
        has_num = bool(re.search(r"\d+[\.,]?\d*\s*(?:%|milh|bilh|bi|mi|x\b)", clean.lower()))
        if not has_num:
            continue
        kw_hits = sum(1 for kw in keywords if kw in clean.lower())
        if kw_hits >= 1:
            scored.append((kw_hits, clean))

    scored.sort(key=lambda x: x[0], reverse=True)
    unique_quotes: list[str] = []
    seen_prefixes: set[str] = set()
    for _, q in scored:
        pref = q[:40].lower()
        if pref not in seen_prefixes:
            seen_prefixes.add(pref)
            unique_quotes.append(q)
        if len(unique_quotes) >= max_quotes:
            break
    return unique_quotes


def _pct_delta(curr: float | None, prev: float | None) -> float | None:
    if curr is None or prev is None or prev == 0:
        return None
    return round(((curr - prev) / abs(prev)) * 100, 2)


def audit_company_evolution(
    stock_bundle: dict[str, Any],
    report_text: str = "",
    report_filename: str = "",
) -> dict[str, Any]:
    """
    Complex 6-Axis Evolution Auditor combining:
    1. Official quarterly/annual balance sheet trajectory (last report vs prior quarter & prior year)
    2. Uploaded PDF / Earnings Release / FII Managerial Report text & forensic NLP signals
    Affirms unequivocally if the company/fund is IMPROVING or DETERIORATING.
    """
    company_name = stock_bundle.get("company_name") or stock_bundle.get("display_ticker")
    asset_class = stock_bundle.get("asset_class") or "Ação"
    statements = stock_bundle.get("statements") or {}
    fundamentals = stock_bundle.get("fundamentals") or {}
    dividends = stock_bundle.get("dividends") or {}
    masters = stock_bundle.get("masters") or {}

    quarters = statements.get("quarterly") or []
    annuals = statements.get("annual") or []
    series = quarters if len(quarters) >= 2 else annuals

    latest = series[-1] if series else {}
    prev_p = series[-2] if len(series) >= 2 else {}
    yoy_p = quarters[-5] if len(quarters) >= 5 else (annuals[-2] if len(annuals) >= 2 else prev_p)

    # Parse uploaded report if provided
    has_custom_report = bool(report_text and len(report_text.strip()) > 40)
    text_lower = report_text.lower() if has_custom_report else ""

    catalysts_found: list[str] = []
    red_flags_found: list[str] = []
    forensic_score_raw = 0

    if has_custom_report:
        for pat, desc, weight in POSITIVE_FORENSIC_PATTERNS:
            if re.search(pat, text_lower):
                catalysts_found.append(desc)
                forensic_score_raw += weight
        for pat, desc, weight in NEGATIVE_FORENSIC_PATTERNS:
            if re.search(pat, text_lower):
                red_flags_found.append(desc)
                forensic_score_raw += weight

    extracted_kpis: list[dict[str, str]] = []
    if has_custom_report:
        for kpi_name, regex in KPI_EXTRACTORS:
            m = re.search(regex, report_text, flags=re.IGNORECASE)
            if m:
                snippet = re.sub(r"\s+", " ", m.group(0)).strip()
                extracted_kpis.append({"kpi": kpi_name, "excerpt": snippet[:110]})

    verbatim_quotes = _extract_verbatim_highlights(report_text) if has_custom_report else []

    # --- 6 ANALYTICAL AXES (-100 to +100 each) ---
    axes: list[dict[str, Any]] = []

    # Axis 1: Revenue / Top-Line / FII Dividend Traction
    rev_yoy = _pct_delta(latest.get("revenue"), yoy_p.get("revenue"))
    rev_qoq = _pct_delta(latest.get("revenue"), prev_p.get("revenue"))
    if rev_yoy is not None:
        ax1 = max(-100, min(100, int(rev_yoy * 3.5)))
        ax1_detail = f"Receita variou {rev_yoy:+.1f}% YoY" + (f" ({rev_qoq:+.1f}% QoQ)" if rev_qoq is not None else "")
    elif fundamentals.get("revenue_growth_pct") is not None:
        rg = fundamentals["revenue_growth_pct"]
        ax1 = max(-100, min(100, int(rg * 3.5)))
        ax1_detail = f"Crescimento de receita em 12M de {rg:+.1f}%"
    elif asset_class in {"FII", "Fiagro", "FI-Infra"}:
        dy = dividends.get("effective_dy_pct") or 0
        cnt = dividends.get("count_12m") or 0
        ax1 = 65 if (dy >= 9.5 and cnt >= 11) else 25 if dy >= 7 else -20
        ax1_detail = f"Distribuição 12M com DY de {dy:.2f}% em {cnt} pagamentos"
    else:
        ax1 = 0
        ax1_detail = "Sem base histórica comparável de receita"

    if has_custom_report and re.search(r"crescimento de receita|receita recorde|alta na receita", text_lower):
        ax1 = min(100, ax1 + 22)
    axes.append({"name": "1. Tração de Receita & Demanda", "score": ax1, "detail": ax1_detail})

    # Axis 2: Margin Expansion / Pricing Power
    nm_curr = latest.get("net_margin_pct")
    nm_yoy = yoy_p.get("net_margin_pct")
    em_curr = latest.get("ebitda_margin_pct")
    em_yoy = yoy_p.get("ebitda_margin_pct")
    if nm_curr is not None and nm_yoy is not None:
        diff_pp = round(nm_curr - nm_yoy, 2)
        ax2 = max(-100, min(100, int(diff_pp * 14 + (15 if nm_curr > 12 else -15 if nm_curr < 0 else 0))))
        ax2_detail = f"Margem Líquida em {nm_curr:.1f}% ({diff_pp:+.1f} p.p. vs período comparável)"
    elif fundamentals.get("profit_margin_pct") is not None:
        pm = fundamentals["profit_margin_pct"]
        ax2 = 55 if pm >= 15 else 20 if pm > 5 else -50 if pm < 0 else 0
        ax2_detail = f"Margem Líquida atual em {pm:.1f}%"
    else:
        ax2 = 15 if asset_class == "FII" else 0
        ax2_detail = "Margens operacionais estáveis / estrutura de fundo"

    if has_custom_report:
        if any("margem" in c.lower() for c in catalysts_found):
            ax2 = min(100, ax2 + 25)
        if any("margem" in r.lower() for r in red_flags_found):
            ax2 = max(-100, ax2 - 28)
    axes.append({"name": "2. Qualidade & Evolução de Margens", "score": ax2, "detail": ax2_detail})

    # Axis 3: Balance Sheet & Deleveraging Trajectory
    nd_curr = latest.get("net_debt")
    nd_prev = yoy_p.get("net_debt")
    dte = fundamentals.get("debt_to_equity")
    if nd_curr is not None:
        if nd_curr <= 0:
            ax3 = 85
            ax3_detail = "Posição de CAIXA LÍQUIDO (caixa supera toda a dívida bruta)"
        elif nd_prev is not None and nd_prev > 0:
            nd_chg = _pct_delta(nd_curr, nd_prev) or 0
            ax3 = max(-100, min(100, int(-nd_chg * 1.8)))
            ax3_detail = f"Dívida Líquida variou {nd_chg:+.1f}% na comparação histórica"
        else:
            ax3 = 20 if (dte and dte < 100) else -25
            ax3_detail = f"Dívida/Patrimônio em {dte:.0f}%" if dte is not None else "Alavancagem monitorada"
    elif dte is not None:
        ax3 = 60 if dte <= 55 else 20 if dte <= 120 else -50
        ax3_detail = f"Relação Dívida/PL em {dte:.0f}%"
    else:
        pb = fundamentals.get("pb_ratio")
        ax3 = 50 if (pb and pb <= 1.0) else 15
        ax3_detail = f"P/VP patrimonial em {pb:.2f}x" if pb else "Sem alavancagem corporativa reportada"

    if has_custom_report:
        if any("alavancagem" in c.lower() for c in catalysts_found):
            ax3 = min(100, ax3 + 25)
        if any("alavancagem" in r.lower() or "covenant" in r.lower() for r in red_flags_found):
            ax3 = max(-100, ax3 - 35)
    axes.append({"name": "3. Saúde Patrimonial & Endividamento", "score": ax3, "detail": ax3_detail})

    # Axis 4: Cash Flow Conversion (FCF & OCF vs Accounting Profit)
    fcf_curr = latest.get("free_cash_flow")
    ni_curr = latest.get("net_income")
    if fcf_curr is not None:
        if fcf_curr > 0 and ni_curr and ni_curr > 0:
            conv = (fcf_curr / ni_curr) * 100
            ax4 = 80 if conv >= 80 else 45
            ax4_detail = f"FCF positivo com conversão de {conv:.0f}% do lucro contábil em caixa livre"
        elif fcf_curr > 0:
            ax4 = 55
            ax4_detail = "Geração de Caixa Livre (FCF) positiva no último fechamento"
        else:
            ax4 = -45
            ax4_detail = "Fluxo de Caixa Livre negativo no período (pressão de Capex ou capital de giro)"
    elif fundamentals.get("free_cash_flow") is not None:
        fcf_i = fundamentals["free_cash_flow"]
        ax4 = 55 if fcf_i > 0 else -40
        ax4_detail = "FCF acumulado em 12M " + ("positivo" if fcf_i > 0 else "negativo")
    else:
        ax4 = 20 if (dividends.get("total_12m") or 0) > 0 else 0
        ax4_detail = "Fluxo avaliado via distribuição efetiva de caixa/proventos"
    axes.append({"name": "4. Conversão Real em Caixa (FCF)", "score": ax4, "detail": ax4_detail})

    # Axis 5: Capital Efficiency & Piotroski Accounting Evolution
    f_score = (masters.get("piotroski") or {}).get("score")
    roe = fundamentals.get("roe_pct")
    if f_score is not None:
        ax5 = int((f_score - 4.5) * 22)
        ax5_detail = f"Piotroski F-Score em {f_score}/9 pontos" + (f" • ROE {roe:.1f}%" if roe is not None else "")
    elif roe is not None:
        ax5 = 65 if roe >= 16 else 25 if roe >= 10 else -35
        ax5_detail = f"Retorno sobre Patrimônio (ROE) de {roe:.1f}%"
    else:
        ax5 = 25
        ax5_detail = "Eficiência medida pelo rendimento ajustado ao risco"
    axes.append({"name": "5. Eficiência Contábil & Retorno (ROIC/F-Score)", "score": max(-100, min(100, ax5)), "detail": ax5_detail})

    # Axis 6: Forensic Report Scan / Management Guidance & Catalysts
    if has_custom_report:
        ax6 = max(-100, min(100, forensic_score_raw))
        ax6_detail = f"Documento analisado: {len(catalysts_found)} sinais positivos vs {len(red_flags_found)} alertas forenses"
    else:
        news_s = (stock_bundle.get("news") or {}).get("overall_score") or 0
        ax6 = max(-100, min(100, int(news_s * 1.1)))
        ax6_detail = f"Baseado no radar recente de comunicados e notícias (índice {news_s:+d})"
    axes.append({"name": "6. Auditoria Forense do Relatório & Guidance", "score": ax6, "detail": ax6_detail})

    # Weighted Evolution Index (-100 to +100)
    weights = [0.20, 0.20, 0.18, 0.16, 0.12, 0.14]
    evolution_index = int(round(sum(ax["score"] * w for ax, w in zip(axes, weights))))

    if evolution_index >= 30:
        verdict = "SIM — A EMPRESA ESTÁ MELHORANDO CONSISTENTEMENTE"
        status_code = "improving_strong"
        badge_color = "emerald"
    elif evolution_index >= 10:
        verdict = "SIM — EMPRESA EM LEVE MELHORA OPERACIONAL"
        status_code = "improving_mild"
        badge_color = "green"
    elif evolution_index >= -9:
        verdict = "ESTÁVEL — EMPRESA EM TRANSIÇÃO / SINAIS MISTOS"
        status_code = "neutral"
        badge_color = "amber"
    elif evolution_index >= -29:
        verdict = "NÃO — EMPRESA APRESENTA SINAIS DE DETERIORAÇÃO"
        status_code = "deteriorating_mild"
        badge_color = "rose"
    else:
        verdict = "NÃO — DETERIORAÇÃO FORTE / ALERTA DE RISCO NOS RESULTADOS"
        status_code = "deteriorating_strong"
        badge_color = "rose"

    period_ref = latest.get("label") or "Último Exercício"
    strongest_axis = max(axes, key=lambda x: x["score"])
    weakest_axis = min(axes, key=lambda x: x["score"])

    source_desc = (
        f"cruzando o relatório enviado ('{report_filename or 'Texto colado'}') com os balanços oficiais até o {period_ref}"
        if has_custom_report
        else f"auditando a evolução sequencial e anual dos balanços oficiais até o {period_ref}"
    )

    executive_conclusion = (
        f"Após auditoria quantitativa e forense {source_desc}, o Índice de Evolução Operacional de {company_name} "
        f"fechou em {evolution_index:+d} (escala de -100 a +100). "
        f"O principal motor positivo é '{strongest_axis['name']}' ({strongest_axis['detail']}), "
        f"enquanto o principal ponto de vigilância reside em '{weakest_axis['name']}' ({weakest_axis['detail']})."
    )

    return {
        "has_custom_report": has_custom_report,
        "report_filename": report_filename or ("Relatório Colado" if has_custom_report else f"Balanço Oficial ({period_ref})"),
        "period_reference": period_ref,
        "evolution_index": evolution_index,
        "verdict_affirmation": verdict,
        "status_code": status_code,
        "badge_color": badge_color,
        "executive_conclusion": executive_conclusion,
        "axes": axes,
        "extracted_kpis": extracted_kpis,
        "catalysts_found": catalysts_found,
        "red_flags_found": red_flags_found,
        "verbatim_quotes": verbatim_quotes,
    }


def ask_financial_ai(
    question: str,
    stock_bundle: dict[str, Any],
    macro_cross: dict[str, Any] | None = None,
    last_report_audit: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Focused Financial AI Analyst:
    - Uses Gemini 2.5 Flash automatically if GEMINI_API_KEY is configured in environment
    - Otherwise uses a deterministic Quantitative Financial Reasoning Engine grounded in 100% real data
    """
    q = (question or "").strip()
    ticker = stock_bundle.get("display_ticker") or stock_bundle.get("ticker")
    name = stock_bundle.get("company_name") or ticker
    price = stock_bundle.get("price")
    curr = stock_bundle.get("currency") or "BRL"
    f = stock_bundle.get("fundamentals") or {}
    m = stock_bundle.get("masters") or {}
    st = stock_bundle.get("statements") or {}
    diag = st.get("latest_diagnosis") or {}
    audit = last_report_audit or audit_company_evolution(stock_bundle)

    # Optional Gemini LLM upgrade if user sets GEMINI_API_KEY env var
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if api_key:
        try:
            context_payload = (
                f"Ativo: {ticker} ({name}) | Classe: {stock_bundle.get('asset_class')} | Preço: {curr} {price}\n"
                f"P/L: {f.get('pe_ratio')} | P/VP: {f.get('pb_ratio')} | DY: {f.get('dividend_yield_pct')}% | ROE: {f.get('roe_pct')}% | Dív/PL: {f.get('debt_to_equity')}%\n"
                f"Graham: {f.get('graham_fair_price')} | Buffett DCF: {f.get('buffett_intrinsic_price')} | Bazin 6%: {f.get('bazin_ceiling_price')}\n"
                f"Diagnóstico último balanço: {diag.get('headline')} | Bullets: {diag.get('bullets')}\n"
                f"Auditoria Evolução ({audit.get('evolution_index')}): {audit.get('verdict_affirmation')} - {audit.get('executive_conclusion')}\n"
                f"Cruzamento Macro Mundial: {(macro_cross or {}).get('strategic_synthesis', '')}\n"
            )
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
            body = {
                "contents": [
                    {
                        "parts": [
                            {
                                "text": (
                                    "Você é um Analista CNPI / CFA sênior focado em leitura de balanços, valuation (Graham, Buffett, Bazin) e macroeconomia global. "
                                    "Responda em português claro, objetivo e profundo usando EXCLUSIVAMENTE os números reais abaixo:\n\n"
                                    + context_payload
                                    + f"\nPergunta do investidor: {q}"
                                )
                            }
                        ]
                    }
                ]
            }
            with httpx.Client(timeout=15.0) as client:
                r = client.post(url, json=body)
                if r.status_code == 200:
                    ans = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                    return {"engine": "Gemini 2.5 Flash (CNPI Prompt)", "answer": ans}
        except Exception:
            pass

    # Built-in Quantitative Specialist Reasoning Engine (zero-key, 100% grounded)
    ql = q.lower()
    sections: list[str] = []

    sections.append(
        f"**Parecer Analítico — {ticker} ({name}) | Cotação: {curr} {price}**"
    )

    if any(w in ql for w in ["melhorando", "piorando", "relatório", "relatorio", "evolução", "evolucao", "ultimo", "último", "trimestre", "balanço", "balanco"]):
        sections.append(
            f"• **Afirmação sobre o Último Resultado ({audit['period_reference']}):** **{audit['verdict_affirmation']}** "
            f"(Índice de Evolução: `{audit['evolution_index']:+d}/100`). {audit['executive_conclusion']}"
        )
        for ax in audit["axes"][:4]:
            sections.append(f"  - *{ax['name']}* (`{ax['score']:+d}`): {ax['detail']}.")

    if any(w in ql for w in ["buffett", "graham", "bazin", "barsi", "preço justo", "preco justo", "cara", "barata", "valuation", "vale a pena", "comprar"]):
        g_p = (m.get("graham") or {}).get("fair_price_classic")
        b_p = (m.get("buffett") or {}).get("intrinsic_value_dcf")
        bz_p = (m.get("bazin_barsi") or {}).get("ceiling_6pct_12m")
        b_pass = (m.get("buffett") or {}).get("passed_count")
        g_pass = (m.get("graham") or {}).get("passed_count")
        sections.append(
            f"• **Visão dos Grandes Mestres:** P/L atual de `{f.get('pe_ratio') or 'N/D'}x` e P/VP de `{f.get('pb_ratio') or 'N/D'}x`.\n"
            f"  - **Benjamin Graham:** Preço Justo `{curr} {g_p or 'N/A'}` ({g_pass}/7 critérios aprovados).\n"
            f"  - **Warren Buffett (DCF 10a Owner Earnings):** Valor Intrínseco `{curr} {b_p or 'N/A'}` ({b_pass}/7 critérios de Moat aprovados).\n"
            f"  - **Décio Bazin (Teto 6%):** `{curr} {bz_p or 'N/A'}` (DY 12M atual de `{f.get('dividend_yield_pct') or 0}%`)."
        )

    if any(w in ql for w in ["dívida", "divida", "juros", "selic", "macro", "mundo", "dólar", "dolar", "risco", "falir"]):
        dte = f.get("debt_to_equity")
        cr = f.get("current_ratio")
        synth = (macro_cross or {}).get("strategic_synthesis") or ""
        sections.append(
            f"• **Risco de Balanço & Cruzamento Macro Mundial:** Dívida/Patrimônio em `{dte if dte is not None else 'N/D'}%` e Liquidez Corrente de `{cr if cr is not None else 'N/D'}x`. {synth}"
        )

    if len(sections) == 1:
        # Comprehensive default institutional synthesis covering everything
        sections.append(
            f"1. **Evolução no Último Balanço ({audit['period_reference']}):** **{audit['verdict_affirmation']}** (Índice `{audit['evolution_index']:+d}`). {audit['executive_conclusion']}"
        )
        g_p = (m.get("graham") or {}).get("fair_price_classic")
        b_p = (m.get("buffett") or {}).get("intrinsic_value_dcf")
        bz_p = (m.get("bazin_barsi") or {}).get("ceiling_6pct_12m")
        sections.append(
            f"2. **Valuation (Graham, Buffett & Bazin):** Preço atual `{curr} {price}` vs Graham `{curr} {g_p or 'N/A'}`, Buffett DCF `{curr} {b_p or 'N/A'}` e Teto Bazin 6% `{curr} {bz_p or 'N/A'}`."
        )
        if macro_cross and macro_cross.get("strategic_synthesis"):
            sections.append(f"3. **Cruzamento com Notícias do Mundo & Macro:** {macro_cross['strategic_synthesis']}")
        sections.append(
            f"4. **Veredito Quantitativo Geral:** **{stock_bundle['scoring']['verdict']}** (Score `{stock_bundle['scoring']['overall_score']}/100`)."
        )

    return {
        "engine": "Motor Especialista CNPI Quantitativo (Pronto p/ LLM via GEMINI_API_KEY)",
        "answer": "\n\n".join(sections),
    }
