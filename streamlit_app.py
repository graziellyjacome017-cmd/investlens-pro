from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

BACKEND_DIR = Path(__file__).resolve().parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from analyzer import analyze_stock, normalize_ticker
from background_updater import get_job_status, start_background_refresh_job
from catalog_and_screener import explore_market_catalog, load_b3_catalog, universal_search
from portfolios_db import (
    create_portfolio,
    delete_holding,
    delete_portfolio,
    get_enriched_portfolio,
    get_friends_leaderboard,
    get_storage_status,
    init_db,
    upsert_holding,
)
from report_auditor import ask_financial_ai, audit_company_evolution, extract_text_from_upload

st.set_page_config(
    page_title="InvestLens INSTITUTIONAL — Terminal de Investimentos & IA",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Compact, Full-Width Institutional Dark CSS (fits 1366x768 & mobile cleanly)
st.markdown(
    """
    <style>
    .stApp { background-color: #020617; color: #f1f5f9; }
    .block-container {
        padding-top: 3.4rem !important;
        padding-bottom: 2.2rem !important;
        padding-left: 1.5rem !important;
        padding-right: 1.5rem !important;
        max-width: 1440px !important;
    }
    header[data-testid="stHeader"] { background: rgba(2, 6, 23, 0.85); height: 2.6rem; }
    section[data-testid="stSidebar"] { background-color: #0b1120; border-right: 1px solid #1e293b; }

    .il-header-bar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 12px;
        background: rgba(15, 23, 42, 0.88);
        border: 1px solid rgba(51, 65, 85, 0.7);
        border-radius: 14px;
        padding: 12px 18px;
        margin-bottom: 12px;
    }
    .il-call-box {
        border-radius: 14px;
        padding: 14px 18px;
        margin-bottom: 12px;
    }
    .il-call-emerald { background: linear-gradient(135deg, rgba(16,185,129,0.18), rgba(15,23,42,0.96)); border: 1px solid rgba(16,185,129,0.5); }
    .il-call-green   { background: linear-gradient(135deg, rgba(34,197,94,0.16), rgba(15,23,42,0.96)); border: 1px solid rgba(34,197,94,0.45); }
    .il-call-amber   { background: linear-gradient(135deg, rgba(245,158,11,0.14), rgba(15,23,42,0.96)); border: 1px solid rgba(245,158,11,0.45); }
    .il-call-rose    { background: linear-gradient(135deg, rgba(244,63,94,0.18), rgba(15,23,42,0.96)); border: 1px solid rgba(244,63,94,0.5); }

    .il-kpi-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
        gap: 10px;
        margin-bottom: 14px;
    }
    .il-kpi {
        background: rgba(15, 23, 42, 0.85);
        border: 1px solid rgba(51, 65, 85, 0.65);
        border-radius: 12px;
        padding: 10px 13px;
    }
    .il-kpi-label { font-size: 11px; color: #94a3b8; font-weight: 600; margin-bottom: 3px; }
    .il-kpi-val   { font-size: 17px; font-weight: 800; color: #ffffff; font-family: ui-monospace, SFMono-Regular, monospace; }
    .il-kpi-sub   { font-size: 11px; color: #64748b; margin-top: 2px; }

    .il-card {
        background: rgba(15, 23, 42, 0.85);
        border: 1px solid rgba(51, 65, 85, 0.65);
        border-radius: 14px;
        padding: 14px 16px;
        margin-bottom: 12px;
    }
    .il-badge {
        display: inline-block;
        padding: 3px 9px;
        border-radius: 999px;
        font-size: 10px;
        font-weight: 800;
        letter-spacing: 0.04em;
        text-transform: uppercase;
    }
    .il-badge-emerald { background: #10b981; color: #020617; }
    .il-badge-green   { background: #22c55e; color: #020617; }
    .il-badge-amber   { background: #f59e0b; color: #020617; }
    .il-badge-rose    { background: #f43f5e; color: #ffffff; }
    .il-badge-violet  { background: rgba(139,92,246,0.22); color: #c4b5fd; border: 1px solid rgba(139,92,246,0.4); }
    .il-badge-sky     { background: rgba(56,189,248,0.18); color: #7dd3fc; border: 1px solid rgba(56,189,248,0.35); }

    div[data-testid="stHorizontalBlock"] { gap: 0.65rem; }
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
    return start_background_refresh_job(interval_seconds=600)


_boot_services()

# Session defaults
for k, v in {
    "active_ticker": "PETR4.SA",
    "period": "1y",
    "force_refresh": False,
    "auto_live_60s": True,
    "active_nav": "📊 Visão Geral",
    "custom_audit": None,
    "custom_report_text": "",
    "ai_chat": [],
    "search_results": [],
}.items():
    if k not in st.session_state:
        st.session_state[k] = v


def select_ticker(sym: str, go_overview: bool = True):
    st.session_state.active_ticker = normalize_ticker(sym)
    st.session_state.custom_audit = None
    st.session_state.custom_report_text = ""
    st.session_state.ai_chat = []
    st.session_state.search_results = []
    if go_overview and st.session_state.active_nav in {"💼 Carteiras & Amigos", "🧭 Todos Ativos"}:
        st.session_state.active_nav = "📊 Visão Geral"
    st.rerun()


# ================= COMPACT TOP COMMAND BAR (100% WIDTH, DIRECT YFINANCE SEARCH) =================
top_c1, top_c2, top_c3, top_c4 = st.columns([1.4, 2.8, 0.8, 0.9])

with top_c1:
    st.markdown(
        """
        <div style="padding-top:4px;">
            <span style="font-size:16px;font-weight:900;color:#ffffff;">🌐 InvestLens</span>
            <span class="il-badge il-badge-emerald" style="margin-left:5px;">PRO</span>
            <div style="font-size:11px;color:#94a3b8;">B3 Completo • FIIs • BDRs • Global (yfinance)</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with top_c2:
    with st.form("top_universal_search", clear_on_submit=False, border=False):
        sc_in, sc_btn = st.columns([3.3, 1.4])
        q_typed = sc_in.text_input(
            "Buscar qualquer ativo",
            placeholder="Digite QUALQUER código (GARE11, PETR4, NVDA, BTC-USD) ou nome (Kinea, Apple)...",
            label_visibility="collapsed",
        )
        submitted = sc_btn.form_submit_button("🔎 Buscar", type="primary", use_container_width=True)

        if submitted and q_typed.strip():
            raw_q = q_typed.strip()
            q_up = raw_q.upper()
            # If user typed an exact ticker code (e.g. GARE11, MXRF11, PETR4, NVDA, AAPL34, BTC-USD), open IMMEDIATELY!
            if re.match(r"^[A-Z]{4}\d{1,2}(\.SA)?$", q_up) or re.match(r"^[A-Z]{1,5}(\-[A-Z]{3})?$", q_up):
                # Check if it's a pure common Portuguese word like "VALE" or "KINEA" vs exact ticker
                matches = universal_search(raw_q, limit=10)
                exact_match = next(
                    (m for m in matches if m["display_symbol"] == q_up.replace(".SA", "") or m["symbol"] == q_up),
                    None,
                )
                if exact_match:
                    select_ticker(exact_match["symbol"])
                elif re.match(r"^[A-Z]{4}\d{1,2}(\.SA)?$", q_up):
                    # Direct B3/FII/BDR yfinance load even if unlisted in catalog!
                    select_ticker(q_up if q_up.endswith(".SA") else f"{q_up}.SA")
                else:
                    st.session_state.search_results = matches
            else:
                st.session_state.search_results = universal_search(raw_q, limit=12)

with top_c3:
    period_choice = st.selectbox(
        "Período",
        ["1mo", "3mo", "6mo", "1y", "5y"],
        index=["1mo", "3mo", "6mo", "1y", "5y"].index(st.session_state.period),
        label_visibility="collapsed",
    )
    if period_choice != st.session_state.period:
        st.session_state.period = period_choice
        st.rerun()

with top_c4:
    if st.button("🔄 Atualizar", use_container_width=True, help="Forçar busca ao vivo no Yahoo Finance"):
        st.session_state.force_refresh = True
        st.rerun()

# Show instant clickable search results right below top bar when searching by name (e.g. "Kinea", "Shopping", "Nvidia")
if st.session_state.search_results:
    st.caption(f"Resultados encontrados ({len(st.session_state.search_results)}) — clique para abrir:")
    sr_cols = st.columns(4)
    for idx, item in enumerate(st.session_state.search_results[:8]):
        with sr_cols[idx % 4]:
            btn_lbl = f"{item['display_symbol']} [{item['asset_class']}] • {item['name'][:18]}"
            if st.button(btn_lbl, key=f"sr_{item['symbol']}_{idx}", use_container_width=True):
                select_ticker(item["symbol"])

# ================= ALWAYS-VISIBLE WRAPPED NAVIGATION BAR (ZERO HIDDEN TABS!) =================
NAV_ITEMS = [
    "📊 Visão Geral",
    "📄 PDF & IA",
    "🌍 Balanço × Mundo",
    "📑 DRE / BP",
    "🏛️ Graham & Buffett",
    "📰 Notícias",
    "💼 Carteiras & Amigos",
    "🧭 Todos Ativos",
]
selected_nav = st.segmented_control(
    "Navegação",
    options=NAV_ITEMS,
    default=st.session_state.active_nav,
    label_visibility="collapsed",
)
if selected_nav and selected_nav != st.session_state.active_nav:
    st.session_state.active_nav = selected_nav
    st.rerun()

# Quick Asset Strip in Sidebar (optional, collapsed by default so screen stays 100% clean)
with st.sidebar:
    st.markdown("### ⚡ Atalhos Rápidos")
    st.session_state.auto_live_60s = st.toggle("🟢 Pulso Ao Vivo (60s)", value=st.session_state.auto_live_60s)
    job_st = get_job_status()
    st.caption(f"⚙️ Job Catálogo/Macro: {'Ativo' if job_st.get('running') else 'Off'} • Último: {job_st.get('last_run_br', '—')}")
    for grp, tks in [
        ("Ações B3", ["PETR4.SA", "WEGE3.SA", "VALE3.SA", "ITUB4.SA", "BBAS3.SA", "PRIO3.SA"]),
        ("FIIs & Fiagros", ["MXRF11.SA", "HGLG11.SA", "XPML11.SA", "KNRI11.SA", "GARE11.SA", "TRXF11.SA"]),
        ("BDRs", ["NVDC34.SA", "AAPL34.SA", "MSFT34.SA", "ROXO34.SA"]),
        ("Internacional & Cripto", ["NVDA", "AAPL", "MSFT", "O", "MELI", "VOO", "BTC-USD"]),
    ]:
        st.markdown(f"**{grp}**")
        gcols = st.columns(2)
        for i, sym in enumerate(tks):
            if gcols[i % 2].button(sym.replace(".SA", ""), key=f"sb_{sym}", use_container_width=True):
                select_ticker(sym)


# Live 60s lightweight pulse strip
@st.fragment(run_every=60)
def _live_pulse():
    if not st.session_state.auto_live_60s:
        return
    try:
        snap = analyze_stock(
            raw_ticker=st.session_state.active_ticker,
            period="1mo",
            include_news=False,
            include_deep=False,
            force_refresh=True,
        )
        p_s = fmt_curr(snap.get("price"), snap.get("currency", "BRL"))
        c_s = fmt_pct(snap.get("change_pct"), sign=True)
        st.caption(f"🟢 **AO VIVO (60s)** • `{snap['display_ticker']}`: **{p_s}** ({c_s}) • Fonte direta: Yahoo Finance (`yfinance`)")
    except Exception:
        pass


is_global_section = st.session_state.active_nav in {"💼 Carteiras & Amigos", "🧭 Todos Ativos"}

# Load active asset only when on asset-specific tabs (fast!)
data = None
if not is_global_section:
    _live_pulse()
    with st.spinner(f"Carregando dados reais via yfinance para {st.session_state.active_ticker}..."):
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
            st.error(f"Não foi possível carregar '{st.session_state.active_ticker}' no Yahoo Finance: {exc}")
            st.info("Dica: Para ações/FIIs da B3 use o código como PETR4, MXRF11, GARE11. Para EUA use NVDA, AAPL, O, VOO.")
            st.stop()

    curr = data["currency"]
    price = data["price"]
    chg = data["change_pct"]
    evo = data.get("evolution_audit") or {}
    evo_idx = evo.get("evolution_index", 0)
    call = data.get("decision_call") or {}

    evo_b = "il-badge-emerald" if evo_idx >= 10 else "il-badge-rose" if evo_idx <= -10 else "il-badge-amber"
    evo_lbl = "MELHORANDO" if evo_idx >= 10 else "DETERIORANDO" if evo_idx <= -10 else "ESTÁVEL"
    chg_color = "#34d399" if (chg or 0) >= 0 else "#fb7185"

    # Compact Single-Row Asset Header
    st.markdown(
        f"""
        <div class="il-header-bar">
            <div>
                <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">
                    <span class="il-badge il-badge-emerald">{data['display_ticker']}</span>
                    <span class="il-badge il-badge-violet">{data['asset_class']}</span>
                    <span class="il-badge il-badge-sky">{data['market']}</span>
                    <span class="il-badge {evo_b}">Balanço: {evo_lbl} ({evo_idx:+d})</span>
                </div>
                <div style="font-size:19px;font-weight:800;color:#ffffff;line-height:1.2;">{data['company_name']}</div>
                <div style="font-size:12px;color:#94a3b8;">{data['sector']} • {data['industry']}</div>
            </div>
            <div style="text-align:right;">
                <div style="font-size:26px;font-weight:900;color:#ffffff;font-family:ui-monospace,monospace;line-height:1.1;">{fmt_curr(price, curr)}</div>
                <div style="font-size:13px;font-weight:700;color:{chg_color};font-family:ui-monospace,monospace;">{fmt_pct(chg, sign=True)} hoje</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ==================== SECTION 1: VISÃO GERAL & CHAMADA ASSERTIVA ====================
if st.session_state.active_nav == "📊 Visão Geral" and data:
    if call:
        tone = call.get("action_tone", "amber")
        entry_txt = (
            f"{fmt_curr(call['entry_zone_low'], curr)} – {fmt_curr(call['entry_zone_high'], curr)}"
            if call.get("entry_zone_low")
            else "—"
        )
        anchors_html = " • ".join(
            f"<b>{a['label']}:</b> {fmt_curr(a['value'], curr)}" for a in (call.get("anchors_used") or [])
        )
        st.markdown(
            f"""
            <div class="il-call-box il-call-{tone}">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
                    <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
                        <span style="font-size:11px;font-weight:800;letter-spacing:0.06em;color:#cbd5e1;">🔥 CHAMADA DA MESA</span>
                        <span class="il-badge il-badge-{tone}" style="font-size:12px;">{call['action']}</span>
                    </div>
                    <div style="font-family:ui-monospace,monospace;font-size:18px;font-weight:900;color:#fff;">
                        Convicção: {call['conviction_score']}% <span style="font-size:12px;color:#cbd5e1;font-weight:600;">({call['conviction_label']})</span>
                    </div>
                </div>
                <p style="font-size:13px;line-height:1.5;color:#f1f5f9;margin:0 0 8px 0;">{call['assertive_rationale']}</p>
                <div style="font-size:11px;color:#94a3b8;">Âncoras do Preço Justo: {anchors_html or 'Tendência Técnica'}</div>
            </div>

            <div class="il-kpi-grid">
                <div class="il-kpi">
                    <div class="il-kpi-label">🎯 Zona Ideal de Entrada</div>
                    <div class="il-kpi-val">{entry_txt}</div>
                    <div class="il-kpi-sub">Margem de segurança</div>
                </div>
                <div class="il-kpi">
                    <div class="il-kpi-label">🚀 Alvo 12M (Preço Justo)</div>
                    <div class="il-kpi-val">{fmt_curr(call.get('target_12m'), curr)}</div>
                    <div class="il-kpi-sub" style="color:{'#34d399' if (call.get('upside_12m_pct') or 0) >= 0 else '#fbbf24'};font-weight:700;">Potencial: {fmt_pct(call.get('upside_12m_pct'), sign=True)}</div>
                </div>
                <div class="il-kpi">
                    <div class="il-kpi-label">🛡️ Alerta de Risco / Suporte</div>
                    <div class="il-kpi-val" style="color:#fda4af;">{fmt_curr(call.get('risk_stop_level'), curr)}</div>
                    <div class="il-kpi-sub">Revisar tese abaixo</div>
                </div>
                <div class="il-kpi">
                    <div class="il-kpi-label">💼 Peso Máximo Sugerido</div>
                    <div class="il-kpi-val" style="color:#c4b5fd;font-size:15px;">{call.get('max_position_pct', '—')}</div>
                    <div class="il-kpi-sub">{call.get('horizon', '')}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Chart + Score side-by-side
    sc = data["scoring"]
    col_chart, col_score = st.columns([2.2, 1.1])
    with col_chart:
        chart_df = pd.DataFrame(data.get("chart") or [])
        if not chart_df.empty:
            fig = go.Figure()
            fig.add_trace(
                go.Scatter(
                    x=chart_df["date"],
                    y=chart_df["close"],
                    mode="lines",
                    name="Preço",
                    line=dict(color="#10b981", width=2.2),
                    fill="tozeroy",
                    fillcolor="rgba(16,185,129,0.12)",
                )
            )
            if "sma20" in chart_df and chart_df["sma20"].notna().any():
                fig.add_trace(go.Scatter(x=chart_df["date"], y=chart_df["sma20"], mode="lines", name="SMA 20d", line=dict(color="#38bdf8", width=1.4)))
            if "sma50" in chart_df and chart_df["sma50"].notna().any():
                fig.add_trace(go.Scatter(x=chart_df["date"], y=chart_df["sma50"], mode="lines", name="SMA 50d", line=dict(color="#f59e0b", width=1.4)))
            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="#0f172a",
                plot_bgcolor="#0f172a",
                height=310,
                margin=dict(l=8, r=8, t=24, b=8),
                title=dict(text=f"Histórico de Preço ({st.session_state.period.upper()}) & Médias Móveis", font=dict(size=13)),
                legend=dict(orientation="h", yanchor="bottom", y=1.01, x=1, xanchor="right"),
            )
            st.plotly_chart(fig, use_container_width=True)

    with col_score:
        st.markdown(f"#### Score Geral: `{sc['overall_score']}/100` — {sc['verdict']}")
        for p in sc["pillars"]:
            st.markdown(f"<div style='font-size:12px;display:flex;justify-content:space-between;'><span>{p['name']} ({p['weight']})</span><b>{p['score']}/100</b></div>", unsafe_allow_html=True)
            st.progress(p["score"] / 100.0)
        st.markdown("**✅ Prós:** " + " • ".join(sc["pros"][:2]))
        st.markdown("**⚠️ Riscos:** " + " • ".join(sc["cons"][:2]))

    # Compact Responsive Grid of All Real Fundamentals (never clips!)
    f = data["fundamentals"]
    t = data["technicals"]
    d = data["dividends"]
    st.markdown(f"#### Parâmetros Reais — {data['asset_class']}")
    metrics_cards = [
        ("P/L (Preço/Lucro)", fmt_mult(f.get("pe_ratio")), "Múltiplo de lucros"),
        ("P/VP", fmt_mult(f.get("pb_ratio")), "Preço vs Patrimônio"),
        ("Dividend Yield 12M", fmt_pct(f.get("dividend_yield_pct")), f"Total: {fmt_curr(d.get('total_12m'), curr)}"),
        ("ROE", fmt_pct(f.get("roe_pct")), "Retorno s/ Patrimônio"),
        ("Margem Líquida", fmt_pct(f.get("profit_margin_pct")), "Lucro / Receita"),
        ("EV / EBITDA", fmt_mult(f.get("ev_ebitda")), "Valor Firma / Caixa Op."),
        ("Dívida / PL", fmt_pct(f.get("debt_to_equity")), "Alavancagem"),
        ("Valor de Mercado", fmt_compact(f.get("market_cap"), curr), "Market Cap"),
        ("Retorno 12M", fmt_pct(t.get("return_12m_pct"), sign=True), "Valorização ajustada"),
        ("RSI (14 dias)", f"{t['rsi_14']:.1f}" if t.get("rsi_14") is not None else "—", "<32 sobrevenda"),
        ("Liquidez Diária", fmt_compact(t.get("avg_daily_volume_money"), curr), "Média 30 dias"),
        ("Volatilidade Anual", fmt_pct(t.get("volatility_annual_pct")), "Oscilação anualizada"),
    ]
    cards_html = "".join(
        f"<div class='il-kpi'><div class='il-kpi-label'>{lbl}</div><div class='il-kpi-val'>{val}</div><div class='il-kpi-sub'>{sub}</div></div>"
        for lbl, val, sub in metrics_cards
    )
    st.markdown(f"<div class='il-kpi-grid'>{cards_html}</div>", unsafe_allow_html=True)

    div_hist = d.get("history_12m") or []
    if div_hist:
        div_df = pd.DataFrame(div_hist)
        fig_d = go.Figure(go.Bar(x=div_df["date"], y=div_df["amount"], marker_color="#10b981"))
        fig_d.update_layout(
            template="plotly_dark",
            paper_bgcolor="#0f172a",
            plot_bgcolor="#0f172a",
            height=210,
            margin=dict(l=8, r=8, t=26, b=8),
            title=dict(text=f"Proventos Pagos (12M) — Média Mensal: {fmt_curr(d.get('monthly_avg_12m'), curr)} | Total: {fmt_curr(d.get('total_12m'), curr)}", font=dict(size=12)),
        )
        st.plotly_chart(fig_d, use_container_width=True)


# ==================== SECTION 2: PDF REPORT AUDITOR & AI ANALYST ====================
elif st.session_state.active_nav == "📄 PDF & IA" and data:
    active_audit = st.session_state.custom_audit or evo
    if active_audit:
        a_idx = active_audit["evolution_index"]
        a_tone = "emerald" if a_idx >= 10 else "rose" if a_idx <= -10 else "amber"
        st.markdown(
            f"""
            <div class="il-call-box il-call-{a_tone}">
                <div style="font-size:11px;color:#94a3b8;font-weight:700;">FONTE AUDITADA: {active_audit['report_filename']}</div>
                <div style="font-size:18px;font-weight:900;color:#fff;margin:4px 0;">{active_audit['verdict_affirmation']} (Índice: {a_idx:+d}/100)</div>
                <p style="font-size:13px;color:#e2e8f0;margin:0;">{active_audit['executive_conclusion']}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        ax_html = "".join(
            f"<div class='il-kpi'><div class='il-kpi-label'>{ax['name']}</div><div class='il-kpi-val' style='color:{'#34d399' if ax['score']>=10 else '#fb7185' if ax['score']<=-10 else '#fbbf24'};'>{ax['score']:+d}/100</div><div class='il-kpi-sub'>{ax['detail']}</div></div>"
            for ax in active_audit["axes"]
        )
        st.markdown(f"<div class='il-kpi-grid'>{ax_html}</div>", unsafe_allow_html=True)

    col_up, col_ai = st.columns([1, 1])
    with col_up:
        st.markdown(f"#### 📤 Enviar Relatório de {data['display_ticker']} (PDF / ITR / FII)")
        uploaded_file = st.file_uploader("Selecione PDF, TXT, CSV ou MD", type=["pdf", "txt", "md", "csv"])
        pasted_txt = st.text_area("Ou cole o texto do Release / Fato Relevante:", height=110)
        if st.button("🔍 Auditar Relatório & Afirmar Evolução", type="primary", use_container_width=True):
            full_text = pasted_txt or ""
            fname = ""
            if uploaded_file is not None:
                doc_text, _ = extract_text_from_upload(uploaded_file.name, uploaded_file.read())
                full_text = (doc_text + "\n" + full_text).strip()
                fname = uploaded_file.name
            if len(full_text.strip()) < 30:
                st.warning("Envie um PDF ou cole ao menos algumas linhas do relatório.")
            else:
                st.session_state.custom_audit = audit_company_evolution(data, report_text=full_text, report_filename=fname)
                st.session_state.custom_report_text = full_text
                st.rerun()

        if active_audit and active_audit.get("has_custom_report"):
            for k in active_audit.get("extracted_kpis") or []:
                st.markdown(f"- **{k['kpi']}:** `{k['excerpt']}`")
            st.markdown("**✅ Sinais Positivos:** " + (", ".join(active_audit.get("catalysts_found") or ["Nenhum"])))
            st.markdown("**🚨 Red Flags:** " + (", ".join(active_audit.get("red_flags_found") or ["Nenhuma"])))

    with col_ai:
        st.markdown("#### 🤖 IA Analista CNPI (Balanço + Macro + Relatório)")
        for q_btn in [
            "A empresa está melhorando ou piorando conforme o último relatório?",
            "O lucro contábil está virando dinheiro real no caixa?",
            "Vale a pena investir hoje segundo Buffett, Graham e Bazin?",
        ]:
            if st.button(q_btn, key=f"ai_{q_btn[:16]}", use_container_width=True):
                ans = ask_financial_ai(q_btn, data, data.get("macro_and_explainer"), active_audit)
                st.session_state.ai_chat.append((q_btn, ans["answer"], ans["engine"]))

        user_q = st.text_input("Pergunte sobre este ativo ou relatório:")
        if st.button("Enviar Pergunta", use_container_width=True) and user_q.strip():
            ans = ask_financial_ai(user_q.strip(), data, data.get("macro_and_explainer"), active_audit)
            st.session_state.ai_chat.append((user_q.strip(), ans["answer"], ans["engine"]))

        for q_txt, a_txt, eng in reversed(st.session_state.ai_chat[-3:]):
            with st.expander(f"💬 {q_txt}", expanded=True):
                st.caption(eng)
                st.markdown(a_txt)


# ==================== SECTION 3: BALANÇO × MUNDO ====================
elif st.session_state.active_nav == "🌍 Balanço × Mundo" and data:
    mx = data.get("macro_and_explainer") or {}
    snap = mx.get("macro_snapshot") or {}
    st.markdown(f"#### 🌍 Radar Macro Mundial — `{snap.get('regime', '')}`")
    inds = snap.get("indicators") or []
    ind_html = "".join(
        f"<div class='il-kpi'><div class='il-kpi-label'>{i['label']}</div><div class='il-kpi-val'>{(i['unit'] + ' ' + str(i['value'])) if i['unit'] in {'R$', 'US$'} else (str(i['value']) + (i['unit'] if i['unit']=='%' else '')) if i['value'] is not None else '—'}</div><div class='il-kpi-sub' style='color:{'#34d399' if (i.get('change_pct') or 0)>=0 else '#fb7185'};font-weight:700;'>{fmt_pct(i.get('change_pct'), sign=True)}</div></div>"
        for i in inds
    )
    st.markdown(f"<div class='il-kpi-grid'>{ind_html}</div>", unsafe_allow_html=True)

    st.markdown(f"#### 📖 Balanço de {data['display_ticker']} Explicado (DuPont, Caixa Real & Capex)")
    c1, c2 = st.columns(2)
    for idx, card in enumerate(mx.get("balance_explainer") or []):
        with (c1 if idx % 2 == 0 else c2):
            st.markdown(f"<div class='il-card'><div style='display:flex;justify-content:space-between;margin-bottom:6px;'><b style='color:#34d399;font-size:13px;'>{card['title']}</b><span class='il-badge il-badge-sky'>{card['badge']}</span></div><p style='font-size:13px;color:#cbd5e1;margin:0;'>{card['explanation']}</p></div>", unsafe_allow_html=True)

    st.markdown(f"#### 🛰️ Cruzamento Mundial × {data['display_ticker']}")
    st.info(mx.get("strategic_synthesis", ""))
    v1, v2 = st.columns(2)
    for idx, vec in enumerate(mx.get("cross_vectors") or []):
        with (v1 if idx % 2 == 0 else v2):
            st.markdown(f"<div class='il-card'><b style='color:#fff;font-size:13px;'>{vec['vector']}</b><div style='margin:5px 0;'><span class='il-badge il-badge-violet'>{vec['impact']}</span></div><p style='font-size:13px;color:#cbd5e1;margin:0;'>{vec['analysis']}</p></div>", unsafe_allow_html=True)

    with st.expander("🌐 Notícias Mundiais & Macroeconomia ao Vivo"):
        for wn in snap.get("world_news") or []:
            st.markdown(f"- **[{wn['theme']}]** [{wn['title']}]({wn['link']}) — *{wn['publisher']}*")


# ==================== SECTION 4: DRE / BP ====================
elif st.session_state.active_nav == "📑 DRE / BP" and data:
    stmts = data.get("statements") or {}
    if not stmts.get("quarterly") and not stmts.get("annual"):
        st.info(f"Demonstrativos DRE/Balanço corporativos não aplicáveis para {data['asset_class']}.")
    else:
        cal = stmts.get("earnings_calendar") or {}
        diag = stmts.get("latest_diagnosis") or {}
        c_cal, c_diag = st.columns([1, 2])
        with c_cal:
            st.markdown("#### 📅 Agenda de Resultados")
            st.write(f"**Próximo Balanço:** `{cal.get('next_earnings_date') or 'A confirmar'}`")
            st.write(f"**LPA Consenso:** `{fmt_curr(cal.get('eps_estimate_avg'), curr)}`")
            st.write(f"**Receita Consenso:** `{fmt_compact(cal.get('revenue_estimate_avg'), curr)}`")
        with c_diag:
            st.markdown(f"#### ✨ {diag.get('headline', 'Leitura do Último Balanço')}")
            for b in diag.get("bullets") or []:
                st.markdown(f"{'✅' if b['tone']=='positive' else '⚠️' if b['tone']=='negative' else 'ℹ️'} **{b['topic']}:** {b['text']}")

        freq = st.radio("Periodicidade:", ["Trimestral (1T–4T)", "Semestral (1S–2S)", "Anual"], horizontal=True)
        k_map = {"Trimestral (1T–4T)": "quarterly", "Semestral (1S–2S)": "semiannual", "Anual": "annual"}
        series = stmts.get(k_map[freq]) or stmts.get("annual") or []
        if series:
            sdf = pd.DataFrame(series)
            fig_s = go.Figure()
            fig_s.add_trace(go.Bar(x=sdf["label"], y=sdf["revenue"], name="Receita", marker_color="#38bdf8"))
            if "ebitda" in sdf and sdf["ebitda"].notna().any():
                fig_s.add_trace(go.Bar(x=sdf["label"], y=sdf["ebitda"], name="EBITDA", marker_color="#8b5cf6"))
            fig_s.add_trace(go.Bar(x=sdf["label"], y=sdf["net_income"], name="Lucro Líquido", marker_color="#10b981"))
            fig_s.update_layout(barmode="group", template="plotly_dark", paper_bgcolor="#0f172a", plot_bgcolor="#0f172a", height=290, margin=dict(l=8, r=8, t=10, b=8))
            st.plotly_chart(fig_s, use_container_width=True)

            rows_spec = [
                ("Receita Líquida", "revenue", "money"), ("Lucro Bruto", "gross_profit", "money"),
                ("Margem Bruta (%)", "gross_margin_pct", "pct"), ("EBITDA", "ebitda", "money"),
                ("Margem EBITDA (%)", "ebitda_margin_pct", "pct"), ("Lucro Líquido", "net_income", "money"),
                ("Margem Líquida (%)", "net_margin_pct", "pct"), ("Caixa & Aplicações", "cash", "money"),
                ("Dívida Bruta", "total_debt", "money"), ("Dívida Líquida", "net_debt", "money"),
                ("Patrimônio Líquido", "equity", "money"), ("Caixa Operacional (FCO)", "operating_cf", "money"),
                ("Capex", "capex", "money"), ("Fluxo de Caixa Livre (FCF)", "free_cash_flow", "money"),
            ]
            tbl = []
            for lbl, kc, ft in rows_spec:
                r_d = {"Linha Contábil": lbl}
                for it in series:
                    v = it.get(kc)
                    r_d[it["label"]] = fmt_pct(v) if ft == "pct" else fmt_compact(v, curr)
                tbl.append(r_d)
            st.dataframe(pd.DataFrame(tbl), use_container_width=True, hide_index=True)


# ==================== SECTION 5: GRAHAM & BUFFETT ====================
elif st.session_state.active_nav == "🏛️ Graham & Buffett" and data:
    m = data.get("masters") or {}
    if not m:
        st.info("Modelos dos Mestres não disponíveis para este ativo.")
    else:
        gr, bf, bz, lg, pio = m["graham"], m["buffett"], m["bazin_barsi"], m["lynch_greenblatt"], m["piotroski"]
        masters_cards = [
            ("Benjamin Graham Clássico", fmt_curr(gr.get("fair_price_classic"), curr), f"Margem: {fmt_pct(gr.get('upside_pct'), sign=True)}"),
            ("Graham Revisado (Cresc.)", fmt_curr(gr.get("fair_price_growth"), curr), f"P/L×P/VP: {gr.get('pe_x_pb') or '—'}"),
            ("Warren Buffett (DCF 10a)", fmt_curr(bf.get("intrinsic_value_dcf"), curr), f"Teto 25% MoS: {fmt_curr(bf.get('buy_ceiling_25pct_mos'), curr)}"),
            ("Décio Bazin (6% 12M)", fmt_curr(bz.get("ceiling_6pct_12m"), curr), f"Média 3a: {fmt_curr(bz.get('ceiling_6pct_3y_avg'), curr)}"),
            ("Luiz Barsi (Teto 8%)", fmt_curr(bz.get("ceiling_8pct_barsi"), curr), f"Payout: {fmt_pct(bz.get('payout_pct'))}"),
            ("Peter Lynch (PEGY)", f"{lg['pegy_ratio']}x" if lg.get("pegy_ratio") else "N/A", lg.get("lynch_verdict", "")),
            ("Greenblatt ROIC", fmt_pct(lg.get("roic_pct")), f"EY (EBIT/EV): {fmt_pct(lg.get('earnings_yield_pct'))}"),
            ("Piotroski F-Score", f"{pio['score']}/9" if pio.get("score") is not None else "N/D", pio.get("label", "")),
        ]
        m_html = "".join(f"<div class='il-kpi'><div class='il-kpi-label'>{a}</div><div class='il-kpi-val'>{b}</div><div class='il-kpi-sub'>{c}</div></div>" for a, b, c in masters_cards)
        st.markdown(f"<div class='il-kpi-grid'>{m_html}</div>", unsafe_allow_html=True)

        ck1, ck2 = st.columns(2)
        with ck1:
            st.markdown(f"#### 🏆 Checklist Warren Buffett ({bf['passed_count']}/{bf['total_count']})")
            for chk in bf["checks"]:
                st.markdown(f"{'✅' if chk['passed'] else '❌'} **{chk['rule']}** — `{chk['value']}`")
            st.markdown(f"#### 💰 Checklist Bazin & Barsi ({bz['passed_count']}/{bz['total_count']})")
            for chk in bz["checks"]:
                st.markdown(f"{'✅' if chk['passed'] else '❌'} **{chk['rule']}** — `{chk['value']}`")
        with ck2:
            st.markdown(f"#### 📚 Checklist Benjamin Graham ({gr['passed_count']}/{gr['total_count']})")
            for chk in gr["checks"]:
                st.markdown(f"{'✅' if chk['passed'] else '❌'} **{chk['rule']}** — `{chk['value']}`")
            if pio and pio.get("score") is not None:
                st.markdown(f"#### 🔬 Piotroski F-Score ({pio['score']}/9)")
                for crit in pio["criteria"]:
                    st.markdown(f"{'✅' if crit['passed'] else '⬜'} {crit['name']} — `{crit['detail']}`")


# ==================== SECTION 6: NOTÍCIAS DESTRINCHADAS ====================
elif st.session_state.active_nav == "📰 Notícias" and data:
    nw = data["news"]
    st.info(nw.get("executive_summary", ""))
    sf = st.radio("Sentimento:", ["Todas", "Positivo", "Neutro", "Negativo"], horizontal=True)
    for art in nw.get("articles") or []:
        if sf != "Todas" and art["sentiment"] != sf:
            continue
        ic = "🟢" if art["sentiment"] == "Positivo" else "🔴" if art["sentiment"] == "Negativo" else "⚪"
        with st.expander(f"{ic} [{art['category']}] {art['title']} — {art['publisher']}", expanded=True):
            dest = art.get("destrinchado") or {}
            c_a, c_b, c_c = st.columns(3)
            c_a.markdown(f"**1. O que aconteceu**\n\n{dest.get('o_que_aconteceu', '')}")
            c_b.markdown(f"**2. Impacto nos fundamentos**\n\n{dest.get('impacto_fundamentos', '')}")
            c_c.markdown(f"**3. O que observar**\n\n{dest.get('o_que_observar', '')}")
            if art.get("link"):
                st.markdown(f"[🔗 Ler original]({art['link']})")


# ==================== SECTION 7: CARTEIRAS & AMIGOS ====================
elif st.session_state.active_nav == "💼 Carteiras & Amigos":
    db_st = get_storage_status()
    if db_st["persistent"]:
        st.success(f"🟢 Banco Permanente Conectado: **{db_st['engine']}** — suas carteiras ficam salvas na nuvem para sempre.")
    else:
        st.info(
            "🟡 Usando **SQLite Local**. Para salvar suas carteiras permanentemente no Streamlit Cloud, adicione `DATABASE_URL` (Neon ou Supabase PostgreSQL gratuito) em **Settings → Secrets** no painel do Streamlit."
        )
    st.markdown("#### 🏆 Arena de Carteiras — Minha Carteira vs Amigos")
    with st.spinner("Calculando rentabilidade e Yield on Cost das carteiras..."):
        lb = get_friends_leaderboard()

    if lb:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Pos.": f"{i+1}º", "Carteira": p["name"], "Investidor": p["owner_name"],
                        "Patrimônio (R$)": fmt_curr(p["total_current_brl"], "BRL"),
                        "Rentab.": fmt_pct(p["total_profit_pct"], sign=True),
                        "YoC": fmt_pct(p["portfolio_yoc_pct"]),
                        "Renda/Mês": fmt_curr(p["monthly_dividends_brl"], "BRL"),
                        "Score": f"{p['quality_score']}/100", "Destaque": p["best_asset"],
                    }
                    for i, p in enumerate(lb)
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )

    with st.expander("➕ Criar Nova Carteira (Sua ou de um Amigo)"):
        with st.form("new_p_form"):
            c1, c2, c3 = st.columns(3)
            pn = c1.text_input("Nome da Carteira", placeholder="Ex: Carteira do Pedro")
            po = c2.text_input("Dono", placeholder="Ex: Pedro")
            pc = c3.selectbox("Cor", ["emerald", "sky", "violet", "amber", "rose"])
            if st.form_submit_button("Criar Carteira", type="primary") and pn.strip() and po.strip():
                create_portfolio(pn.strip(), po.strip(), False, pc)
                st.rerun()

    if lb:
        p_map = {f"{p['name']} ({p['owner_name']})": p["id"] for p in lb}
        sel_pid = p_map[st.selectbox("Gerenciar Carteira:", list(p_map.keys()))]
        enr = get_enriched_portfolio(sel_pid)
        ps = enr["summary"]

        p_html = "".join(
            f"<div class='il-kpi'><div class='il-kpi-label'>{a}</div><div class='il-kpi-val'>{b}</div><div class='il-kpi-sub'>{c}</div></div>"
            for a, b, c in [
                ("Patrimônio Atual", fmt_curr(ps["total_current_brl"], "BRL"), f"Investido: {fmt_curr(ps['total_invested_brl'], 'BRL')}"),
                ("Lucro / Rentabilidade", fmt_pct(ps["total_profit_pct"], sign=True), fmt_curr(ps["total_profit_brl"], "BRL")),
                ("Renda Mensal & YoC", fmt_curr(ps["monthly_dividends_brl"], "BRL"), f"YoC: {fmt_pct(ps['portfolio_yoc_pct'])}"),
                ("Qualidade da Carteira", f"{ps['quality_score']}/100", f"US$/R$ {enr['usd_brl_rate']:.2f}"),
            ]
        )
        st.markdown(f"<div class='il-kpi-grid'>{p_html}</div>", unsafe_allow_html=True)

        pc1, pc2 = st.columns(2)
        with pc1:
            alloc = enr["allocation_by_class"]
            if alloc:
                fig_p = go.Figure(go.Pie(labels=[a["name"] for a in alloc], values=[a["value_brl"] for a in alloc], hole=0.55))
                fig_p.update_layout(template="plotly_dark", paper_bgcolor="#0f172a", height=250, margin=dict(l=6, r=6, t=24, b=6), title=dict(text="Alocação por Classe", font=dict(size=12)))
                st.plotly_chart(fig_p, use_container_width=True)
        with pc2:
            st.markdown("**🧮 Onde Aportar Hoje?**")
            ap_val = st.number_input("Novo aporte (R$):", min_value=100.0, value=2000.0, step=100.0)
            for sug in enr.get("smart_aporte_plan") or []:
                abrl = ap_val * (sug["share_pct"] / 100.0)
                ubrl = sug["current_price"] * sug["fx_applied"]
                eqty = int(abrl // ubrl) if ubrl > 0 else 0
                st.markdown(f"- **{sug['display_ticker']}** (`{sug['share_pct']}%`): **{fmt_curr(abrl, 'BRL')}** (~{eqty} unid.) — *{sug['reason']}*")

        with st.expander(f"➕ Adicionar / Atualizar Ativo em {enr['portfolio']['name']}", expanded=(len(enr["holdings"]) == 0)):
            with st.form("add_h_form"):
                h1, h2, h3, h4 = st.columns(4)
                ht = h1.text_input("Ticker", placeholder="Ex: GARE11, PETR4, MXRF11, NVDA")
                hq = h2.number_input("Quantidade", min_value=0.01, value=100.0)
                ha = h3.number_input("Preço Médio Pago", min_value=0.01, value=10.0)
                hm = h4.selectbox("Modo", ["add", "set"], format_func=lambda x: "Somar aporte (PM)" if x == "add" else "Posição exata")
                if st.form_submit_button("Salvar Ativo", type="primary") and ht.strip():
                    try:
                        upsert_holding(sel_pid, ht.strip(), float(hq), float(ha), mode=hm)
                        st.rerun()
                    except Exception as err:
                        st.error(str(err))

        if enr["holdings"]:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Ativo": h["display_ticker"], "Classe": h["asset_class"], "Qtd": h["quantity"],
                            "PM": fmt_curr(h["avg_price"], h["currency"]), "Atual": fmt_curr(h["current_price"], h["currency"]),
                            "Patrimônio": fmt_curr(h["current_brl"], "BRL"), "Lucro": fmt_pct(h["profit_pct"], sign=True),
                            "Peso": f"{h['weight_pct']:.1f}%", "YoC": fmt_pct(h["yoc_pct"]), "Score": f"{h['score']} ({h['verdict']})",
                        }
                        for h in enr["holdings"]
                    ]
                ),
                use_container_width=True,
                hide_index=True,
            )
            rc1, rc2 = st.columns([2, 1])
            rmap = {f"{h['display_ticker']} (Qtd {h['quantity']})": h["id"] for h in enr["holdings"]}
            rsel = rc1.selectbox("Remover ativo:", list(rmap.keys()))
            if rc2.button("🗑️ Remover", use_container_width=True):
                delete_holding(sel_pid, rmap[rsel])
                st.rerun()


# ==================== SECTION 8: TODOS OS ATIVOS & COMPARADOR ====================
elif st.session_state.active_nav == "🧭 Todos Ativos":
    st.markdown("#### 🧭 Catálogo Completo da B3 + Busca Direta Yahoo Finance (`yfinance`)")
    ec1, ec2, ec3 = st.columns([1.2, 1.5, 1])
    cat_sel = ec1.selectbox("Classe", ["all", "stocks", "fiis", "bdrs", "etfs"], format_func=lambda x: {"all": "Todos B3 (1.637+)", "stocks": "Ações B3", "fiis": "FIIs, Fiagros & FI-Infra", "bdrs": "BDRs", "etfs": "ETFs"}[x])
    exp_q = ec2.text_input("Filtrar lista:", placeholder="Ex: Kinea, Bancos, Shopping, GARE, NVDC...")
    exp_sort = ec3.selectbox("Ordenar:", ["volume", "change_desc", "change_asc", "market_cap"], format_func=lambda x: {"volume": "Mais Negociados", "change_desc": "Maiores Altas", "change_asc": "Maiores Baixas", "market_cap": "Maior Market Cap"}[x])

    exp_res = explore_market_catalog(category=cat_sel, search=exp_q, sort_by=exp_sort, page=1, page_size=60)
    st.caption(f"Mostrando {len(exp_res['items'])} de **{exp_res['total']}** ativos B3. *Se o código não estiver na lista (ex.: FII novo ou ação internacional), basta digitar na barra superior e apertar Enter — o `yfinance` busca direto na bolsa!*")

    if exp_res["items"]:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Código": x["display_symbol"], "Classe": x["asset_class"], "Nome": x["name"],
                        "Setor": x.get("subsector") or x.get("sector") or "—",
                        "Cotação": fmt_curr(x.get("price"), "BRL"),
                        "Var. Dia": fmt_pct(x.get("change_pct"), sign=True),
                        "Volume": fmt_compact(x.get("volume"), ""),
                    }
                    for x in exp_res["items"]
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )
        j1, j2 = st.columns([2, 1])
        j_sel = j1.selectbox("Abrir análise completa:", [x["symbol"] for x in exp_res["items"]], format_func=lambda s: s.replace(".SA", ""))
        if j2.button("🚀 Abrir Análise", type="primary", use_container_width=True):
            select_ticker(j_sel)

    st.divider()
    st.markdown("#### ⚖️ Comparador Lado a Lado (Qualquer Ativo do `yfinance`)")
    comp_in = st.text_input("Tickers separados por vírgula:", value="PETR4, VALE3, ITUB4, MXRF11")
    if st.button("Comparar Agora", type="primary"):
        rows_c = []
        with st.spinner("Consultando yfinance..."):
            for tk in [x.strip() for x in comp_in.split(",") if x.strip()][:4]:
                try:
                    dc = analyze_stock(tk, period="3mo", include_news=False, include_deep=False)
                    rows_c.append(
                        {
                            "Ativo": dc["display_ticker"], "Classe": dc["asset_class"],
                            "Cotação": fmt_curr(dc["price"], dc["currency"]),
                            "Score": f"{dc['scoring']['overall_score']}/100", "Veredito": dc["scoring"]["verdict"],
                            "P/L": fmt_mult(dc["fundamentals"]["pe_ratio"]), "P/VP": fmt_mult(dc["fundamentals"]["pb_ratio"]),
                            "DY 12M": fmt_pct(dc["fundamentals"]["dividend_yield_pct"]), "ROE": fmt_pct(dc["fundamentals"]["roe_pct"]),
                        }
                    )
                except Exception:
                    continue
        if rows_c:
            st.dataframe(pd.DataFrame(rows_c), use_container_width=True, hide_index=True)
