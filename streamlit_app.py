from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# Add backend/ to Python path so all engines work identically on Streamlit Cloud or locally
BACKEND_DIR = Path(__file__).resolve().parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from analyzer import analyze_stock, get_market_ranking
from background_updater import get_job_status, run_refresh_cycle, start_background_refresh_job
from catalog_and_screener import explore_market_catalog, load_b3_catalog, universal_search
from portfolios_db import (
    create_portfolio,
    delete_holding,
    delete_portfolio,
    get_enriched_portfolio,
    get_friends_leaderboard,
    init_db,
    upsert_holding,
)
from report_auditor import ask_financial_ai, audit_company_evolution, extract_text_from_upload

st.set_page_config(
    page_title="InvestLens INSTITUTIONAL — Terminal de Investimentos & IA",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Institutional Dark Fintech CSS
st.markdown(
    """
    <style>
    .stApp { background-color: #020617; color: #f1f5f9; }
    section[data-testid="stSidebar"] { background-color: #0b1120; border-right: 1px solid #1e293b; }
    .il-card {
        background: rgba(15, 23, 42, 0.85);
        border: 1px solid rgba(51, 65, 85, 0.65);
        border-radius: 16px;
        padding: 18px 20px;
        margin-bottom: 14px;
    }
    .il-call-emerald {
        background: linear-gradient(135deg, rgba(16,185,129,0.18), rgba(15,23,42,0.95));
        border: 1px solid rgba(16,185,129,0.5);
        border-radius: 18px;
        padding: 20px 22px;
        margin-bottom: 18px;
    }
    .il-call-green {
        background: linear-gradient(135deg, rgba(34,197,94,0.16), rgba(15,23,42,0.95));
        border: 1px solid rgba(34,197,94,0.45);
        border-radius: 18px;
        padding: 20px 22px;
        margin-bottom: 18px;
    }
    .il-call-amber {
        background: linear-gradient(135deg, rgba(245,158,11,0.15), rgba(15,23,42,0.95));
        border: 1px solid rgba(245,158,11,0.45);
        border-radius: 18px;
        padding: 20px 22px;
        margin-bottom: 18px;
    }
    .il-call-rose {
        background: linear-gradient(135deg, rgba(244,63,94,0.18), rgba(15,23,42,0.95));
        border: 1px solid rgba(244,63,94,0.5);
        border-radius: 18px;
        padding: 20px 22px;
        margin-bottom: 18px;
    }
    .il-badge {
        display: inline-block;
        padding: 4px 10px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 800;
        letter-spacing: 0.04em;
        text-transform: uppercase;
    }
    .il-badge-emerald { background: #10b981; color: #020617; }
    .il-badge-green { background: #22c55e; color: #020617; }
    .il-badge-amber { background: #f59e0b; color: #020617; }
    .il-badge-rose { background: #f43f5e; color: #ffffff; }
    .il-badge-violet { background: rgba(139,92,246,0.2); color: #c4b5fd; border: 1px solid rgba(139,92,246,0.4); }
    .il-badge-sky { background: rgba(56,189,248,0.18); color: #7dd3fc; border: 1px solid rgba(56,189,248,0.35); }
    .il-muted { color: #94a3b8; font-size: 13px; }
    .stTabs [data-baseweb="tab-list"] { gap: 6px; flex-wrap: wrap; }
    .stTabs [data-baseweb="tab"] {
        background-color: #0f172a;
        border: 1px solid #1e293b;
        border-radius: 10px;
        padding: 8px 14px;
        color: #cbd5e1;
        font-weight: 600;
    }
    .stTabs [aria-selected="true"] {
        background-color: #10b981 !important;
        color: #020617 !important;
        border-color: #10b981 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def fmt_curr(val, currency="BRL"):
    if val is None:
        return "—"
    pref = "R$ " if currency == "BRL" else "US$ " if currency == "USD" else f"{currency} "
    return f"{pref}{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_compact(val, currency="BRL"):
    if val is None:
        return "—"
    pref = "R$ " if currency == "BRL" else "US$ " if currency == "USD" else ""
    a = abs(val)
    sign = "-" if val < 0 else ""
    if a >= 1e12:
        return f"{sign}{pref}{a/1e12:.2f} tri".replace(".", ",")
    if a >= 1e9:
        return f"{sign}{pref}{a/1e9:.2f} bi".replace(".", ",")
    if a >= 1e6:
        return f"{sign}{pref}{a/1e6:.1f} mi".replace(".", ",")
    return f"{sign}{pref}{a:,.0f}".replace(",", ".")


def fmt_pct(val, sign=False):
    if val is None:
        return "—"
    s = "+" if (sign and val > 0) else ""
    return f"{s}{val:.2f}%".replace(".", ",")


def fmt_mult(val):
    if val is None:
        return "—"
    return f"{val:.2f}x".replace(".", ",")


@st.cache_resource
def _boot_services():
    init_db()
    load_b3_catalog()
    return start_background_refresh_job(interval_seconds=300)


_boot_services()

if "active_ticker" not in st.session_state:
    st.session_state.active_ticker = "PETR4.SA"
if "period" not in st.session_state:
    st.session_state.period = "1y"
if "force_refresh" not in st.session_state:
    st.session_state.force_refresh = False
if "auto_live_60s" not in st.session_state:
    st.session_state.auto_live_60s = True
if "custom_audit" not in st.session_state:
    st.session_state.custom_audit = None
if "custom_report_text" not in st.session_state:
    st.session_state.custom_report_text = ""
if "ai_chat" not in st.session_state:
    st.session_state.ai_chat = []


def select_ticker(sym: str):
    st.session_state.active_ticker = sym
    st.session_state.custom_audit = None
    st.session_state.custom_report_text = ""
    st.session_state.ai_chat = []
    st.rerun()


# ================= SIDEBAR: UNIVERSAL SEARCH & QUICK NAV =================
with st.sidebar:
    st.markdown("## 🌐 InvestLens **INSTITUTIONAL**")
    st.caption("1.637+ Ativos B3 & Global • Graham & Buffett • PDF/IA • Carteiras")

    st.markdown("### 🔎 Buscar Qualquer Ativo")
    search_q = st.text_input(
        "Digite código, empresa, gestora ou fundo",
        placeholder="Ex: Petrobras, Kinea, MXRF11, NVDA, AAPL34...",
        label_visibility="collapsed",
    )

    if search_q.strip():
        matches = universal_search(search_q.strip(), limit=10)
        if matches:
            options = {
                f"{m['display_symbol']} [{m['asset_class']}] — {m['name'][:28]}": m["symbol"]
                for m in matches
            }
            chosen_lbl = st.selectbox("Resultados encontrados:", list(options.keys()))
            if st.button("Analisar Ativo Selecionado", use_container_width=True, type="primary"):
                select_ticker(options[chosen_lbl])
        else:
            if st.button(f"Buscar ticker direto: {search_q.upper()}", use_container_width=True):
                select_ticker(search_q.strip().upper())

    st.divider()
    st.markdown("### ⚡ Acesso Rápido por Classe")
    preset_group = st.radio(
        "Classe",
        ["Ações B3", "FIIs", "BDRs", "Internacional", "ETFs & Cripto"],
        horizontal=True,
        label_visibility="collapsed",
    )
    PRESETS = {
        "Ações B3": ["PETR4.SA", "WEGE3.SA", "VALE3.SA", "ITUB4.SA", "BBAS3.SA", "PRIO3.SA"],
        "FIIs": ["MXRF11.SA", "HGLG11.SA", "XPML11.SA", "KNRI11.SA", "BTLG11.SA", "VISC11.SA"],
        "BDRs": ["NVDC34.SA", "AAPL34.SA", "MSFT34.SA", "ROXO34.SA", "GOGL34.SA", "AMZO34.SA"],
        "Internacional": ["NVDA", "AAPL", "MSFT", "O", "MELI", "TSM"],
        "ETFs & Cripto": ["IVVB11.SA", "BOVA11.SA", "VOO", "QQQ", "SCHD", "BTC-USD"],
    }
    cols_p = st.columns(2)
    for idx, sym in enumerate(PRESETS[preset_group]):
        with cols_p[idx % 2]:
            if st.button(sym.replace(".SA", ""), key=f"quick_{sym}", use_container_width=True):
                select_ticker(sym)

    st.divider()
    st.session_state.period = st.select_slider(
        "Período do Gráfico",
        options=["1mo", "3mo", "6mo", "1y", "5y"],
        value=st.session_state.period,
    )
    st.session_state.auto_live_60s = st.toggle(
        "🟢 Ao Vivo (Auto-Atualização 60s)",
        value=st.session_state.auto_live_60s,
    )
    if st.button("🔄 Atualizar Dados ao Vivo Agora", use_container_width=True):
        st.session_state.force_refresh = True
        st.rerun()

    job_st = get_job_status()
    st.caption(
        f"⚙️ Job de Fundo: **{'Ativo' if job_st.get('running') else 'Parado'}** (ciclos: `{job_st.get('cycles_completed', 0)}` • último: `{job_st.get('last_run_br', 'Iniciando...')}`)"
    )


@st.fragment(run_every=60)
def _live_market_pulse_strip():
    if not st.session_state.auto_live_60s:
        return
    try:
        live_snap = analyze_stock(
            raw_ticker=st.session_state.active_ticker,
            period="1mo",
            include_news=False,
            include_deep=False,
            force_refresh=True,
        )
        j_st = get_job_status()
        p_str = fmt_curr(live_snap.get("price"), live_snap.get("currency", "BRL"))
        chg_str = fmt_pct(live_snap.get("change_pct"), sign=True)
        st.caption(
            f"🟢 **PULSO AO VIVO (60s)** • `{live_snap['display_ticker']}`: **{p_str}** ({chg_str}) • Job em 2º plano: {j_st.get('cycles_completed', 0)} ciclos (último às {j_st.get('last_run_br', '—')})"
        )
    except Exception:
        pass


_live_market_pulse_strip()


# ================= LOAD ACTIVE ASSET DATA =================
with st.spinner(f"Auditando balanços, valuation dos mestres e macro mundial de {st.session_state.active_ticker}..."):
    try:
        data = analyze_stock(
            raw_ticker=st.session_state.active_ticker,
            period=st.session_state.period,
            include_news=True,
            include_deep=True,
            force_refresh=st.session_state.force_refresh,
        )
        st.session_state.force_refresh = False
    except Exception as exc:
        st.error(f"Não foi possível carregar {st.session_state.active_ticker}: {exc}")
        st.stop()


# ================= ASSET HEADER =================
curr = data["currency"]
price = data["price"]
chg = data["change_pct"]
evo = data.get("evolution_audit") or {}
evo_idx = evo.get("evolution_index", 0)
call = data.get("decision_call") or {}

h_col1, h_col2 = st.columns([3, 1.3])
with h_col1:
    evo_badge_cls = (
        "il-badge-emerald" if evo_idx >= 10 else "il-badge-rose" if evo_idx <= -10 else "il-badge-amber"
    )
    evo_short = "MELHORANDO" if evo_idx >= 10 else "DETERIORANDO" if evo_idx <= -10 else "ESTÁVEL"
    st.markdown(
        f"""
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:4px;">
            <span class="il-badge il-badge-emerald">{data['display_ticker']}</span>
            <span class="il-badge il-badge-violet">{data['asset_class']}</span>
            <span class="il-badge il-badge-sky">{data['market']}</span>
            <span class="il-badge {evo_badge_cls}">Último Balanço: {evo_short} ({evo_idx:+d})</span>
        </div>
        <h2 style="margin:2px 0 4px 0;">{data['company_name']}</h2>
        <div class="il-muted">{data['sector']} • {data['industry']}</div>
        """,
        unsafe_allow_html=True,
    )

with h_col2:
    st.metric(
        label="Cotação Atual (Real)",
        value=fmt_curr(price, curr),
        delta=fmt_pct(chg, sign=True),
    )


# ================= 8 MAIN INSTITUTIONAL TABS =================
(
    tab_overview,
    tab_reports,
    tab_macro,
    tab_statements,
    tab_masters,
    tab_news,
    tab_portfolios,
    tab_explorer,
) = st.tabs(
    [
        "📊 Visão Geral & Chamada",
        "📄 Relatórios PDF & IA",
        "🌍 Balanço × Mundo",
        "📑 DRE / BP (1T/Sem./Anual)",
        "🏛️ Graham & Buffett",
        f"📰 Notícias ({data['news']['counts']['total']})",
        "💼 Carteiras & Amigos",
        "🧭 Todos Ativos & Comparador",
    ]
)


# -------------------- TAB 1: OVERVIEW & ASSERTIVE CALL --------------------
with tab_overview:
    if call:
        tone = call.get("action_tone", "amber")
        st.markdown(
            f"""
            <div class="il-call-{tone}">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:10px;">
                    <div>
                        <span style="font-size:11px;font-weight:800;letter-spacing:0.08em;color:#cbd5e1;text-transform:uppercase;">🔥 CHAMADA ASSERTIVA DA MESA</span><br/>
                        <span class="il-badge il-badge-{tone}" style="font-size:13px;margin-top:6px;">{call['action']}</span>
                    </div>
                    <div style="text-align:right;">
                        <div style="font-size:11px;color:#94a3b8;text-transform:uppercase;">Convicção da Mesa</div>
                        <div style="font-size:26px;font-weight:900;color:#ffffff;">{call['conviction_score']}% <span style="font-size:13px;color:#cbd5e1;">({call['conviction_label']})</span></div>
                    </div>
                </div>
                <p style="font-size:14px;line-height:1.6;color:#f1f5f9;margin-bottom:12px;">{call['assertive_rationale']}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        c1, c2, c3, c4 = st.columns(4)
        entry_txt = (
            f"{fmt_curr(call['entry_zone_low'], curr)} – {fmt_curr(call['entry_zone_high'], curr)}"
            if call.get("entry_zone_low")
            else "—"
        )
        c1.metric("🎯 Zona Ideal de Entrada", entry_txt)
        c2.metric("🚀 Alvo 12M (Preço Justo)", fmt_curr(call.get("target_12m"), curr), fmt_pct(call.get("upside_12m_pct"), sign=True))
        c3.metric("🛡️ Alerta de Risco / Suporte", fmt_curr(call.get("risk_stop_level"), curr))
        c4.metric("💼 Peso Máximo Sugerido", call.get("max_position_pct", "—"), call.get("horizon", ""))

        if call.get("anchors_used"):
            anchors_str = " • ".join(f"**{a['label']}**: {fmt_curr(a['value'], curr)}" for a in call["anchors_used"])
            st.caption(f"Âncoras do Preço Justo: {anchors_str}")

    st.divider()

    # Score Pillars + Interactive Price Chart
    sc = data["scoring"]
    col_chart, col_score = st.columns([2.2, 1.1])

    with col_chart:
        st.subheader("Histórico de Preço & Médias Móveis (SMA 20d / 50d)")
        chart_df = pd.DataFrame(data.get("chart") or [])
        if not chart_df.empty:
            fig = go.Figure()
            fig.add_trace(
                go.Scatter(
                    x=chart_df["date"],
                    y=chart_df["close"],
                    mode="lines",
                    name="Fechamento",
                    line=dict(color="#10b981", width=2.5),
                    fill="tozeroy",
                    fillcolor="rgba(16,185,129,0.12)",
                )
            )
            if "sma20" in chart_df and chart_df["sma20"].notna().any():
                fig.add_trace(
                    go.Scatter(
                        x=chart_df["date"],
                        y=chart_df["sma20"],
                        mode="lines",
                        name="SMA 20d",
                        line=dict(color="#38bdf8", width=1.5),
                    )
                )
            if "sma50" in chart_df and chart_df["sma50"].notna().any():
                fig.add_trace(
                    go.Scatter(
                        x=chart_df["date"],
                        y=chart_df["sma50"],
                        mode="lines",
                        name="SMA 50d",
                        line=dict(color="#f59e0b", width=1.5),
                    )
                )
            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="#0f172a",
                plot_bgcolor="#0f172a",
                height=340,
                margin=dict(l=10, r=10, t=10, b=10),
                legend=dict(orientation="h", yanchor="bottom", y=1.02),
            )
            st.plotly_chart(fig, use_container_width=True)

    with col_score:
        st.subheader(f"Score Geral: {sc['overall_score']}/100")
        st.caption(f"**{sc['verdict']}** — {sc['verdict_summary']}")
        for p in sc["pillars"]:
            st.write(f"**{p['name']}** ({p['weight']}) — `{p['score']}/100`")
            st.progress(p["score"] / 100.0)

        st.markdown("**✅ Pontos Fortes**")
        for pro in sc["pros"][:3]:
            st.markdown(f"- {pro}")
        st.markdown("**⚠️ Pontos de Atenção**")
        for con in sc["cons"][:3]:
            st.markdown(f"- {con}")

    # Real Fundamentals Grid
    st.subheader(f"Parâmetros Reais — {data['asset_class']}")
    f = data["fundamentals"]
    t = data["technicals"]
    d = data["dividends"]

    r1 = st.columns(4)
    r1[0].metric("P/L (Preço / Lucro)", fmt_mult(f.get("pe_ratio")))
    r1[1].metric("P/VP", fmt_mult(f.get("pb_ratio")))
    r1[2].metric("Dividend Yield (12M)", fmt_pct(f.get("dividend_yield_pct")))
    r1[3].metric("ROE", fmt_pct(f.get("roe_pct")))

    r2 = st.columns(4)
    r2[0].metric("Margem Líquida", fmt_pct(f.get("profit_margin_pct")))
    r2[1].metric("EV / EBITDA", fmt_mult(f.get("ev_ebitda")))
    r2[2].metric("Dívida / Patrimônio", fmt_pct(f.get("debt_to_equity")))
    r2[3].metric("Valor de Mercado", fmt_compact(f.get("market_cap"), curr))

    r3 = st.columns(4)
    r3[0].metric("Retorno 12M", fmt_pct(t.get("return_12m_pct"), sign=True))
    r3[1].metric("RSI (14 dias)", f"{t['rsi_14']:.1f}" if t.get("rsi_14") is not None else "—")
    r3[2].metric("Liquidez Diária Média", fmt_compact(t.get("avg_daily_volume_money"), curr))
    r3[3].metric("Volatilidade Anual", fmt_pct(t.get("volatility_annual_pct")))

    # Dividends 12M Chart if available
    div_hist = d.get("history_12m") or []
    if div_hist:
        st.subheader(f"Histórico de Proventos Pagos (12M) — Total: {fmt_curr(d.get('total_12m'), curr)}")
        div_df = pd.DataFrame(div_hist)
        fig_d = go.Figure(go.Bar(x=div_df["date"], y=div_df["amount"], marker_color="#10b981"))
        fig_d.update_layout(
            template="plotly_dark",
            paper_bgcolor="#0f172a",
            plot_bgcolor="#0f172a",
            height=240,
            margin=dict(l=10, r=10, t=10, b=10),
        )
        st.plotly_chart(fig_d, use_container_width=True)


# -------------------- TAB 2: PDF REPORT AUDITOR & AI ANALYST --------------------
with tab_reports:
    active_audit = st.session_state.custom_audit or evo
    if active_audit:
        a_idx = active_audit["evolution_index"]
        a_tone = "emerald" if a_idx >= 10 else "rose" if a_idx <= -10 else "amber"
        st.markdown(
            f"""
            <div class="il-call-{a_tone}">
                <div style="font-size:11px;color:#94a3b8;font-weight:700;">FONTE AUDITADA: {active_audit['report_filename']}</div>
                <h3 style="margin:6px 0;">{active_audit['verdict_affirmation']} (Índice: {a_idx:+d}/100)</h3>
                <p style="font-size:13px;color:#e2e8f0;margin:0;">{active_audit['executive_conclusion']}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        ax_cols = st.columns(3)
        for i, ax in enumerate(active_audit["axes"]):
            with ax_cols[i % 3]:
                st.metric(ax["name"], f"{ax['score']:+d} / 100")
                st.caption(ax["detail"])

    st.divider()
    col_up, col_ai = st.columns([1, 1])

    with col_up:
        st.subheader(f"📤 Enviar Qualquer Relatório de {data['display_ticker']} (PDF / Release / FII)")
        uploaded_file = st.file_uploader(
            "Suba PDF, TXT, CSV ou MD (ITR, DFP, Release Trimestral, Relatório Gerencial de FII)",
            type=["pdf", "txt", "md", "csv"],
        )
        pasted_txt = st.text_area(
            "Ou cole aqui o texto do Relatório / Fato Relevante / Guidance:",
            height=130,
            placeholder="Ex: Receita líquida recorde de R$ 11,2 bilhões (+15% a/a), expansão de margem EBITDA para 23% e desalavancagem...",
        )
        if st.button("🔍 Auditar Relatório & Afirmar Evolução", type="primary", use_container_width=True):
            full_text = pasted_txt or ""
            fname = ""
            pages = 0
            if uploaded_file is not None:
                doc_text, pages = extract_text_from_upload(uploaded_file.name, uploaded_file.read())
                full_text = (doc_text + "\n" + full_text).strip()
                fname = uploaded_file.name
            if len(full_text.strip()) < 30:
                st.warning("Envie um PDF ou cole um texto com pelo menos algumas linhas do relatório.")
            else:
                res_audit = audit_company_evolution(data, report_text=full_text, report_filename=fname)
                res_audit["pages_read"] = pages
                st.session_state.custom_audit = res_audit
                st.session_state.custom_report_text = full_text
                st.rerun()

        if active_audit and active_audit.get("has_custom_report"):
            if active_audit.get("extracted_kpis"):
                st.markdown("**📌 KPIs Extraídos do Documento:**")
                for k in active_audit["extracted_kpis"]:
                    st.markdown(f"- **{k['kpi']}**: `{k['excerpt']}`")
            c_cat, c_rf = st.columns(2)
            with c_cat:
                st.markdown("**✅ Sinais de Melhoria:**")
                for c in active_audit.get("catalysts_found") or ["Nenhum catalisador explícito"]:
                    st.markdown(f"- {c}")
            with c_rf:
                st.markdown("**🚨 Red Flags Contábeis:**")
                for r in active_audit.get("red_flags_found") or ["Nenhuma red flag grave detectada"]:
                    st.markdown(f"- {r}")

    with col_ai:
        st.subheader("🤖 IA Analista CNPI (Balanço + Macro + Relatório)")
        st.caption("Respostas 100% ancoradas nos dados reais da empresa (e Gemini 2.5 Flash automático se `GEMINI_API_KEY` estiver configurada).")
        quick_qs = [
            "A empresa está melhorando ou piorando conforme o último relatório?",
            "O lucro contábil está virando dinheiro real no caixa?",
            "A dívida preocupa com os juros globais atuais?",
            "Vale a pena investir hoje segundo Buffett, Graham e Bazin?",
        ]
        for q_btn in quick_qs:
            if st.button(q_btn, key=f"ai_q_{q_btn[:18]}", use_container_width=True):
                ans = ask_financial_ai(
                    question=q_btn,
                    stock_bundle=data,
                    macro_cross=data.get("macro_and_explainer"),
                    last_report_audit=active_audit,
                )
                st.session_state.ai_chat.append((q_btn, ans["answer"], ans["engine"]))

        user_q = st.text_input("Pergunte qualquer coisa sobre este ativo ou relatório:")
        if st.button("Enviar Pergunta para IA", use_container_width=True) and user_q.strip():
            ans = ask_financial_ai(
                question=user_q.strip(),
                stock_bundle=data,
                macro_cross=data.get("macro_and_explainer"),
                last_report_audit=active_audit,
            )
            st.session_state.ai_chat.append((user_q.strip(), ans["answer"], ans["engine"]))

        for q_txt, a_txt, eng in reversed(st.session_state.ai_chat[-4:]):
            with st.expander(f"💬 {q_txt}", expanded=True):
                st.caption(eng)
                st.markdown(a_txt)


# -------------------- TAB 3: BALANCE SHEET × WORLD MACRO --------------------
with tab_macro:
    mx = data.get("macro_and_explainer") or {}
    snap = mx.get("macro_snapshot") or {}
    st.subheader(f"🌍 Radar Macroeconômico Mundial — {snap.get('regime', '')}")

    inds = snap.get("indicators") or []
    if inds:
        m_cols = st.columns(len(inds))
        for col, ind in zip(m_cols, inds):
            val_str = (
                f"{ind['unit']} {ind['value']}"
                if ind["unit"] in {"R$", "US$"}
                else f"{ind['value']}{ind['unit'] if ind['unit'] == '%' else ''}"
            ) if ind["value"] is not None else "—"
            col.metric(ind["label"], val_str, fmt_pct(ind.get("change_pct"), sign=True))

    st.divider()
    st.subheader(f"📖 Balanço de {data['display_ticker']} Explicado (DuPont, Caixa Real & Capex)")
    exp_cards = mx.get("balance_explainer") or []
    ec1, ec2 = st.columns(2)
    for i, card in enumerate(exp_cards):
        with (ec1 if i % 2 == 0 else ec2):
            st.markdown(
                f"""
                <div class="il-card">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                        <strong style="color:#34d399;font-size:13px;">{card['title']}</strong>
                        <span class="il-badge il-badge-sky">{card['badge']}</span>
                    </div>
                    <p style="font-size:13px;color:#cbd5e1;margin:0;line-height:1.55;">{card['explanation']}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.subheader(f"🛰️ Cruzamento: Cenário Mundial × Balanço de {data['display_ticker']}")
    st.info(mx.get("strategic_synthesis", ""))
    v_cols = st.columns(2)
    for i, vec in enumerate(mx.get("cross_vectors") or []):
        with v_cols[i % 2]:
            st.markdown(
                f"""
                <div class="il-card">
                    <div style="font-weight:700;color:#ffffff;font-size:13px;margin-bottom:4px;">{vec['vector']}</div>
                    <span class="il-badge il-badge-violet" style="margin-bottom:8px;">{vec['impact']}</span>
                    <p style="font-size:13px;color:#cbd5e1;margin:6px 0 0 0;line-height:1.5;">{vec['analysis']}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with st.expander("🌐 Feed ao Vivo de Notícias do Mundo & Macroeconomia", expanded=False):
        for wn in snap.get("world_news") or []:
            st.markdown(f"- **[{wn['theme']}]** [{wn['title']}]({wn['link']}) — *{wn['publisher']}*")


# -------------------- TAB 4: FINANCIAL STATEMENTS (QUARTERLY / SEMIANNUAL / ANNUAL) --------------------
with tab_statements:
    stmts = data.get("statements") or {}
    if not stmts.get("quarterly") and not stmts.get("annual"):
        st.info(f"Demonstrativos DRE/Balanço corporativos não aplicáveis para {data['asset_class']}.")
    else:
        cal = stmts.get("earnings_calendar") or {}
        diag = stmts.get("latest_diagnosis") or {}

        c_cal, c_diag = st.columns([1, 2])
        with c_cal:
            st.markdown("### 📅 Agenda de Balanços")
            st.write(f"**Próximo Resultado:** `{cal.get('next_earnings_date') or 'A confirmar'}`")
            st.write(f"**LPA Esperado (Consenso):** `{fmt_curr(cal.get('eps_estimate_avg'), curr)}`")
            st.write(f"**Receita Esperada:** `{fmt_compact(cal.get('revenue_estimate_avg'), curr)}`")
            st.write(f"**Data-Ex Proventos:** `{cal.get('ex_dividend_date') or '—'}`")
        with c_diag:
            st.markdown(f"### ✨ {diag.get('headline', 'Leitura do Último Balanço')}")
            for b in diag.get("bullets") or []:
                icon = "✅" if b["tone"] == "positive" else "⚠️" if b["tone"] == "negative" else "ℹ️"
                st.markdown(f"{icon} **{b['topic']}:** {b['text']}")

        st.divider()
        freq_choice = st.radio(
            "Periodicidade do Relatório:",
            ["Trimestral (1T–4T)", "Semestral (1S–2S)", "Anual (Exercícios)"],
            horizontal=True,
        )
        key_map = {
            "Trimestral (1T–4T)": "quarterly",
            "Semestral (1S–2S)": "semiannual",
            "Anual (Exercícios)": "annual",
        }
        series = stmts.get(key_map[freq_choice]) or stmts.get("annual") or []
        if series:
            sdf = pd.DataFrame(series)
            fig_s = go.Figure()
            fig_s.add_trace(go.Bar(x=sdf["label"], y=sdf["revenue"], name="Receita Líquida", marker_color="#38bdf8"))
            if "ebitda" in sdf and sdf["ebitda"].notna().any():
                fig_s.add_trace(go.Bar(x=sdf["label"], y=sdf["ebitda"], name="EBITDA", marker_color="#8b5cf6"))
            fig_s.add_trace(go.Bar(x=sdf["label"], y=sdf["net_income"], name="Lucro Líquido", marker_color="#10b981"))
            fig_s.update_layout(
                barmode="group",
                template="plotly_dark",
                paper_bgcolor="#0f172a",
                plot_bgcolor="#0f172a",
                height=320,
                margin=dict(l=10, r=10, t=10, b=10),
            )
            st.plotly_chart(fig_s, use_container_width=True)

            # Build clean transposed accounting table
            rows_spec = [
                ("Receita Líquida", "revenue", "money"),
                ("Lucro Bruto", "gross_profit", "money"),
                ("Margem Bruta (%)", "gross_margin_pct", "pct"),
                ("EBITDA", "ebitda", "money"),
                ("Margem EBITDA (%)", "ebitda_margin_pct", "pct"),
                ("Lucro Líquido", "net_income", "money"),
                ("Margem Líquida (%)", "net_margin_pct", "pct"),
                ("Caixa & Equivalentes", "cash", "money"),
                ("Dívida Bruta", "total_debt", "money"),
                ("Dívida Líquida", "net_debt", "money"),
                ("Patrimônio Líquido", "equity", "money"),
                ("Caixa Operacional (FCO)", "operating_cf", "money"),
                ("Capex", "capex", "money"),
                ("Fluxo de Caixa Livre (FCF)", "free_cash_flow", "money"),
            ]
            tbl_rows = []
            for lbl, k_col, fmt_type in rows_spec:
                row_d = {"Linha Contábil": lbl}
                for item in series:
                    v = item.get(k_col)
                    row_d[item["label"]] = fmt_pct(v) if fmt_type == "pct" else fmt_compact(v, curr)
                tbl_rows.append(row_d)
            st.dataframe(pd.DataFrame(tbl_rows), use_container_width=True, hide_index=True)


# -------------------- TAB 5: MASTERS VALUATION (GRAHAM, BUFFETT, BAZIN, LYNCH, PIOTROSKI) --------------------
with tab_masters:
    m = data.get("masters") or {}
    if not m:
        st.info("Modelos dos Mestres não disponíveis para este ativo.")
    else:
        gr = m["graham"]
        bf = m["buffett"]
        bz = m["bazin_barsi"]
        lg = m["lynch_greenblatt"]
        pio = m["piotroski"]

        mc = st.columns(4)
        mc[0].metric("Benjamin Graham Clássico", fmt_curr(gr.get("fair_price_classic"), curr), fmt_pct(gr.get("upside_pct"), sign=True))
        mc[1].metric("Warren Buffett (DCF 10a)", fmt_curr(bf.get("intrinsic_value_dcf"), curr), fmt_pct(bf.get("upside_pct"), sign=True))
        mc[2].metric("Décio Bazin (Teto 6% 12M)", fmt_curr(bz.get("ceiling_6pct_12m"), curr))
        mc[3].metric("Luiz Barsi (Teto 8% 12M)", fmt_curr(bz.get("ceiling_8pct_barsi"), curr))

        mc2 = st.columns(4)
        mc2[0].metric("Graham Revisado (Cresc.)", fmt_curr(gr.get("fair_price_growth"), curr))
        mc2[1].metric("Teto Buffett (25% Margem Seg.)", fmt_curr(bf.get("buy_ceiling_25pct_mos"), curr))
        mc2[2].metric("Peter Lynch — PEGY Ratio", f"{lg['pegy_ratio']}x" if lg.get("pegy_ratio") else "N/A", lg.get("lynch_verdict", ""))
        mc2[3].metric("Greenblatt ROIC / EY", fmt_pct(lg.get("roic_pct")), f"EY: {fmt_pct(lg.get('earnings_yield_pct'))}")

        st.divider()
        ck1, ck2 = st.columns(2)
        with ck1:
            st.subheader(f"🏆 Checklist Warren Buffett — Moat ({bf['passed_count']}/{bf['total_count']})")
            for chk in bf["checks"]:
                st.markdown(f"{'✅' if chk['passed'] else '❌'} **{chk['rule']}** — `{chk['value']}`")

            st.subheader(f"💰 Checklist Décio Bazin & Barsi ({bz['passed_count']}/{bz['total_count']})")
            for chk in bz["checks"]:
                st.markdown(f"{'✅' if chk['passed'] else '❌'} **{chk['rule']}** — `{chk['value']}`")

        with ck2:
            st.subheader(f"📚 Checklist Benjamin Graham ({gr['passed_count']}/{gr['total_count']})")
            for chk in gr["checks"]:
                st.markdown(f"{'✅' if chk['passed'] else '❌'} **{chk['rule']}** — `{chk['value']}`")

            if pio and pio.get("score") is not None:
                st.subheader(f"🔬 Piotroski F-Score Contábil ({pio['score']}/9 — {pio['label']})")
                for crit in pio["criteria"]:
                    st.markdown(f"{'✅' if crit['passed'] else '⬜'} {crit['name']} — `{crit['detail']}`")


# -------------------- TAB 6: DISSECTED NEWS --------------------
with tab_news:
    nw = data["news"]
    st.info(nw.get("executive_summary", ""))
    sent_filter = st.radio("Filtrar Sentimento:", ["Todas", "Positivo", "Neutro", "Negativo"], horizontal=True)
    for art in nw.get("articles") or []:
        if sent_filter != "Todas" and art["sentiment"] != sent_filter:
            continue
        icon = "🟢" if art["sentiment"] == "Positivo" else "🔴" if art["sentiment"] == "Negativo" else "⚪"
        with st.expander(f"{icon} [{art['category']}] {art['title']} — {art['publisher']}", expanded=True):
            dest = art.get("destrinchado") or {}
            c_a, c_b, c_c = st.columns(3)
            c_a.markdown(f"**1. O que aconteceu**\n\n{dest.get('o_que_aconteceu', '')}")
            c_b.markdown(f"**2. Impacto nos fundamentos**\n\n{dest.get('impacto_fundamentos', '')}")
            c_c.markdown(f"**3. O que observar**\n\n{dest.get('o_que_observar', '')}")
            if art.get("link"):
                st.markdown(f"[🔗 Ler notícia original]({art['link']})")


# -------------------- TAB 7: PORTFOLIOS & FRIENDS ARENA --------------------
with tab_portfolios:
    st.subheader("🏆 Arena de Carteiras — Minha Carteira vs Amigos")
    with st.spinner("Atualizando cotações e Yield on Cost das carteiras..."):
        lb = get_friends_leaderboard()

    if lb:
        lb_df = pd.DataFrame(
            [
                {
                    "Pos.": f"{i+1}º",
                    "Carteira": p["name"],
                    "Investidor": p["owner_name"],
                    "Patrimônio (R$)": fmt_curr(p["total_current_brl"], "BRL"),
                    "Rentabilidade": fmt_pct(p["total_profit_pct"], sign=True),
                    "Yield on Cost": fmt_pct(p["portfolio_yoc_pct"]),
                    "Renda/Mês": fmt_curr(p["monthly_dividends_brl"], "BRL"),
                    "Qualidade": f"{p['quality_score']}/100",
                    "Melhor Ativo": p["best_asset"],
                }
                for i, p in enumerate(lb)
            ]
        )
        st.dataframe(lb_df, use_container_width=True, hide_index=True)

    with st.expander("➕ Criar Nova Carteira (Sua ou de um Amigo)"):
        with st.form("new_portfolio_form"):
            np_c1, np_c2, np_c3 = st.columns(3)
            p_name = np_c1.text_input("Nome da Carteira", placeholder="Ex: Carteira do Pedro")
            p_owner = np_c2.text_input("Dono", placeholder="Ex: Pedro")
            p_color = np_c3.selectbox("Cor", ["emerald", "sky", "violet", "amber", "rose"])
            if st.form_submit_button("Criar Carteira", type="primary") and p_name.strip() and p_owner.strip():
                create_portfolio(p_name.strip(), p_owner.strip(), is_primary=False, avatar_color=p_color)
                st.success(f"Carteira '{p_name}' criada!")
                st.rerun()

    if lb:
        p_map = {f"{p['name']} ({p['owner_name']})": p["id"] for p in lb}
        sel_p_label = st.selectbox("Selecionar Carteira para Gerenciar:", list(p_map.keys()))
        sel_pid = p_map[sel_p_label]
        enriched = get_enriched_portfolio(sel_pid)
        ps = enriched["summary"]

        pk = st.columns(4)
        pk[0].metric("Patrimônio Atual", fmt_curr(ps["total_current_brl"], "BRL"), f"Investido: {fmt_curr(ps['total_invested_brl'], 'BRL')}")
        pk[1].metric("Lucro / Rentabilidade", fmt_pct(ps["total_profit_pct"], sign=True), fmt_curr(ps["total_profit_brl"], "BRL"))
        pk[2].metric("Renda Mensal Projetada", fmt_curr(ps["monthly_dividends_brl"], "BRL"), f"YoC: {fmt_pct(ps['portfolio_yoc_pct'])}")
        pk[3].metric("Nota Fundamentalista", f"{ps['quality_score']}/100", f"US$/R$ {enriched['usd_brl_rate']:.2f}")

        pc1, pc2 = st.columns(2)
        with pc1:
            st.markdown("#### 🥧 Alocação por Classe de Ativo")
            alloc = enriched["allocation_by_class"]
            if alloc:
                fig_pie = go.Figure(
                    go.Pie(
                        labels=[a["name"] for a in alloc],
                        values=[a["value_brl"] for a in alloc],
                        hole=0.55,
                    )
                )
                fig_pie.update_layout(
                    template="plotly_dark",
                    paper_bgcolor="#0f172a",
                    height=280,
                    margin=dict(l=10, r=10, t=10, b=10),
                )
                st.plotly_chart(fig_pie, use_container_width=True)

        with pc2:
            st.markdown("#### 🧮 Onde Aportar Hoje? (Rebalanceamento)")
            aporte_val = st.number_input("Valor do novo aporte (R$):", min_value=100.0, value=2000.0, step=100.0)
            for sug in enriched.get("smart_aporte_plan") or []:
                alloc_brl = aporte_val * (sug["share_pct"] / 100.0)
                unit_brl = sug["current_price"] * sug["fx_applied"]
                est_qty = int(alloc_brl // unit_brl) if unit_brl > 0 else 0
                st.markdown(
                    f"- **{sug['display_ticker']}** (`{sug['share_pct']}%`): **{fmt_curr(alloc_brl, 'BRL')}** (~{est_qty} unid.) — *{sug['reason']}*"
                )

        # Add Holding Form
        with st.expander(f"➕ Adicionar / Atualizar Ativo em {enriched['portfolio']['name']}"):
            with st.form("upsert_holding_form"):
                hc1, hc2, hc3, hc4 = st.columns(4)
                h_tick = hc1.text_input("Ticker", placeholder="Ex: BBAS3, KNRI11, AAPL")
                h_qty = hc2.number_input("Quantidade", min_value=0.01, value=100.0, step=1.0)
                h_avg = hc3.number_input("Preço Médio Pago", min_value=0.01, value=25.0, step=0.5)
                h_mode = hc4.selectbox("Modo", ["add", "set"], format_func=lambda x: "Somar aporte (recalcula PM)" if x == "add" else "Definir posição exata")
                if st.form_submit_button("Salvar Ativo", type="primary") and h_tick.strip():
                    try:
                        upsert_holding(sel_pid, h_tick.strip(), float(h_qty), float(h_avg), mode=h_mode)
                        st.success(f"{h_tick.upper()} salvo com sucesso!")
                        st.rerun()
                    except Exception as err:
                        st.error(str(err))

        # Holdings table
        if enriched["holdings"]:
            h_df = pd.DataFrame(
                [
                    {
                        "Ativo": h["display_ticker"],
                        "Classe": h["asset_class"],
                        "Qtd": h["quantity"],
                        "PM Pago": fmt_curr(h["avg_price"], h["currency"]),
                        "Atual": fmt_curr(h["current_price"], h["currency"]),
                        "Patrimônio (R$)": fmt_curr(h["current_brl"], "BRL"),
                        "Lucro": fmt_pct(h["profit_pct"], sign=True),
                        "Peso": f"{h['weight_pct']:.1f}%",
                        "YoC": fmt_pct(h["yoc_pct"]),
                        "Score": f"{h['score']} ({h['verdict']})",
                    }
                    for h in enriched["holdings"]
                ]
            )
            st.dataframe(h_df, use_container_width=True, hide_index=True)

            rem_cols = st.columns([2, 1])
            with rem_cols[0]:
                rem_map = {f"{h['display_ticker']} (Qtd: {h['quantity']})": h["id"] for h in enriched["holdings"]}
                rem_sel = st.selectbox("Remover ativo da carteira:", list(rem_map.keys()))
            with rem_cols[1]:
                st.write("")
                st.write("")
                if st.button("🗑️ Remover Posição", use_container_width=True):
                    delete_holding(sel_pid, rem_map[rem_sel])
                    st.rerun()

        if len(lb) > 1:
            if st.button(f"🗑️ Excluir Carteira '{enriched['portfolio']['name']}'"):
                delete_portfolio(sel_pid)
                st.rerun()


# -------------------- TAB 8: ALL 1,637+ B3 ASSETS EXPLORER & COMPARATOR --------------------
with tab_explorer:
    st.subheader("🧭 Catálogo Completo da B3 (Todas as Ações, FIIs, Fiagros, BDRs & ETFs)")
    ec1, ec2, ec3 = st.columns([1.2, 1.5, 1])
    cat_sel = ec1.selectbox(
        "Categoria",
        ["all", "stocks", "fiis", "bdrs", "etfs"],
        format_func=lambda x: {
            "all": "Todos B3 (1.637+)",
            "stocks": "Ações B3",
            "fiis": "FIIs, Fiagros & FI-Infra",
            "bdrs": "BDRs Internacionais",
            "etfs": "ETFs",
        }[x],
    )
    exp_q = ec2.text_input("Filtrar por código, empresa ou setor", placeholder="Ex: Bancos, Kinea, Shopping, NVDC...")
    exp_sort = ec3.selectbox(
        "Ordenar por",
        ["volume", "change_desc", "change_asc", "market_cap"],
        format_func=lambda x: {
            "volume": "Mais Negociados",
            "change_desc": "Maiores Altas",
            "change_asc": "Maiores Baixas",
            "market_cap": "Maior Valor de Mercado",
        }[x],
    )

    exp_res = explore_market_catalog(category=cat_sel, search=exp_q, sort_by=exp_sort, page=1, page_size=50)
    st.caption(f"Mostrando top {len(exp_res['items'])} de **{exp_res['total']}** ativos encontrados.")
    if exp_res["items"]:
        exp_df = pd.DataFrame(
            [
                {
                    "Código": x["display_symbol"],
                    "Classe": x["asset_class"],
                    "Nome": x["name"],
                    "Setor": x.get("subsector") or x.get("sector") or "—",
                    "Cotação": fmt_curr(x.get("price"), "BRL"),
                    "Var. Dia": fmt_pct(x.get("change_pct"), sign=True),
                    "Volume": fmt_compact(x.get("volume"), ""),
                }
                for x in exp_res["items"]
            ]
        )
        st.dataframe(exp_df, use_container_width=True, hide_index=True)

        jump_opts = [x["symbol"] for x in exp_res["items"]]
        j1, j2 = st.columns([2, 1])
        j_sel = j1.selectbox("Abrir análise completa de:", jump_opts, format_func=lambda s: s.replace(".SA", ""))
        with j2:
            st.write("")
            st.write("")
            if st.button("🚀 Abrir Análise Completa", type="primary", use_container_width=True):
                select_ticker(j_sel)

    st.divider()
    st.subheader("⚖️ Comparador Lado a Lado (Até 4 Ativos de Qualquer Classe)")
    comp_in = st.text_input("Tickers separados por vírgula:", value="PETR4, VALE3, ITUB4, MXRF11")
    if st.button("Comparar Ativos Agora", type="primary"):
        t_list = [x.strip() for x in comp_in.split(",") if x.strip()][:4]
        rows_c = []
        with st.spinner("Comparando parâmetros reais..."):
            for tk in t_list:
                try:
                    d_c = analyze_stock(tk, period="3mo", include_news=False, include_deep=False)
                    rows_c.append(
                        {
                            "Ativo": d_c["display_ticker"],
                            "Classe": d_c["asset_class"],
                            "Cotação": fmt_curr(d_c["price"], d_c["currency"]),
                            "Score": f"{d_c['scoring']['overall_score']}/100",
                            "Veredito": d_c["scoring"]["verdict"],
                            "P/L": fmt_mult(d_c["fundamentals"]["pe_ratio"]),
                            "P/VP": fmt_mult(d_c["fundamentals"]["pb_ratio"]),
                            "DY 12M": fmt_pct(d_c["fundamentals"]["dividend_yield_pct"]),
                            "ROE": fmt_pct(d_c["fundamentals"]["roe_pct"]),
                            "Retorno 12M": fmt_pct(d_c["technicals"]["return_12m_pct"], sign=True),
                        }
                    )
                except Exception:
                    continue
        if rows_c:
            st.dataframe(pd.DataFrame(rows_c), use_container_width=True, hide_index=True)
