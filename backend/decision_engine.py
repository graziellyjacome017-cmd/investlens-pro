from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def build_institutional_call(stock_bundle: dict[str, Any]) -> dict[str, Any]:
    price = stock_bundle.get("price")
    currency = stock_bundle.get("currency") or "BRL"
    asset_class = stock_bundle.get("asset_class") or "Ação B3"
    ticker = stock_bundle.get("display_ticker") or stock_bundle.get("ticker")
    name = stock_bundle.get("company_name") or ticker

    f = stock_bundle.get("fundamentals") or {}
    t = stock_bundle.get("technicals") or {}
    d = stock_bundle.get("dividends") or {}
    sc = stock_bundle.get("scoring") or {}
    masters = stock_bundle.get("masters") or {}
    evo = stock_bundle.get("evolution_audit") or {}
    news = stock_bundle.get("news") or {}

    overall_score = int(sc.get("overall_score") or 50)
    evo_index = int(evo.get("evolution_index") or 0)
    news_score = int(news.get("overall_score") or 0)
    vol = t.get("volatility_annual_pct") or 28.0
    dy = f.get("dividend_yield_pct") or 0.0

    # 1. Compute Composite Institutional Fair Price
    anchors: list[tuple[str, float, float]] = []  # (label, value, weight)

    if asset_class in {"FII", "Fiagro", "FI-Infra"}:
        div_12m = d.get("total_12m") or 0.0
        if div_12m > 0:
            # FII fair price at 9.5% yield target
            anchors.append(("Renda FII (9,5% a.a.)", div_12m / 0.095, 0.55))
        pb = f.get("pb_ratio")
        if pb and pb > 0 and price:
            vp_cota = price / pb
            anchors.append(("Valor Patrimonial (P/VP 1,0x)", vp_cota, 0.45))
    else:
        analyst_mean = f.get("target_mean_price")
        buffett_dcf = (masters.get("buffett") or {}).get("intrinsic_value_dcf")
        graham_cl = (masters.get("graham") or {}).get("fair_price_classic")
        graham_gr = (masters.get("graham") or {}).get("fair_price_growth")
        bazin_6 = (masters.get("bazin_barsi") or {}).get("ceiling_6pct_12m")

        def _is_sane(val: float | None) -> bool:
            if not val or val <= 0 or not price or price <= 0:
                return False
            ratio = val / price
            return 0.20 <= ratio <= 3.0

        if _is_sane(analyst_mean):
            anchors.append(("Consenso Institucional", float(analyst_mean), 0.38))
        if _is_sane(buffett_dcf):
            anchors.append(("DCF Buffett (Owner Earnings)", float(buffett_dcf), 0.28))
        if _is_sane(graham_gr):
            anchors.append(("Graham Crescimento", float(graham_gr), 0.14))
        elif _is_sane(graham_cl):
            anchors.append(("Graham Clássico", float(graham_cl), 0.14))
        if _is_sane(bazin_6) and dy >= 4.0:
            anchors.append(("Teto Bazin (6% DY)", float(bazin_6), 0.20))

    composite_fair_price = None
    if anchors:
        total_w = sum(w for _, _, w in anchors)
        composite_fair_price = round(sum(v * w for _, v, w in anchors) / total_w, 2)
    elif price:
        # Fallback for ETFs/Crypto using technical trend
        sma200 = t.get("sma_200") or price
        composite_fair_price = round(max(price * 1.06, sma200 * 1.08), 2)

    upside_pct = (
        round(((composite_fair_price - price) / price) * 100, 1)
        if (composite_fair_price and price and price > 0)
        else 0.0
    )

    # 2. Conviction & Assertive Action
    evo_norm = max(0, min(100, 50 + evo_index * 0.5))
    val_norm = max(0, min(100, 55 + upside_pct * 1.4))
    news_norm = max(0, min(100, 50 + news_score * 0.45))
    conviction_score = int(
        round(overall_score * 0.44 + evo_norm * 0.24 + val_norm * 0.22 + news_norm * 0.10)
    )

    if overall_score >= 68 and evo_index >= 5 and (upside_pct >= 8.0 or (asset_class in {"FII", "Fiagro", "FI-Infra"} and dy >= 9.5)):
        action = "COMPRAR AGORA (FORTE CONVICÇÃO)"
        action_tone = "emerald"
        conviction_label = "Alta"
    elif overall_score >= 58 and evo_index >= -10 and upside_pct >= -6.0:
        action = "ACUMULAR AOS POUCOS (COMPRAS FRACIONADAS)"
        action_tone = "green"
        conviction_label = "Moderada-Alta"
    elif overall_score >= 60 and upside_pct < -6.0:
        action = "NEGÓCIO BOM, MAS CARO — AGUARDAR CORREÇÃO"
        action_tone = "amber"
        conviction_label = "Aguardar Preço"
    elif overall_score >= 46 and evo_index > -20:
        action = "MANTER EM CARTEIRA / OBSERVAR GATILHO"
        action_tone = "amber"
        conviction_label = "Neutra"
    else:
        action = "NÃO ENTRAR / REALIZAR LUCRO (RISCO ELEVADO)"
        action_tone = "rose"
        conviction_label = "Defensiva / Venda"

    # 3. Concrete Execution Levels (Entry Zone, 12M Target, Stop Alert, Max Weight)
    sma50 = t.get("sma_50")
    sma200 = t.get("sma_200")
    low52 = f.get("fifty_two_week_low")

    if price and composite_fair_price:
        if action_tone in {"emerald", "green"}:
            entry_high = round(min(price * 1.02, composite_fair_price * 0.96), 2)
            entry_low = round(min(entry_high * 0.93, (sma50 or price * 0.94)), 2)
        else:
            # Wait for pullback toward fair price with margin of safety
            entry_high = round(composite_fair_price * 0.95, 2)
            entry_low = round(composite_fair_price * 0.85, 2)

        if entry_low > entry_high:
            entry_low, entry_high = round(entry_high * 0.92, 2), entry_high

        target_12m = round(max(composite_fair_price, price * 1.05 if action_tone == "emerald" else composite_fair_price), 2)
        stop_candidates = [x for x in [low52, (sma200 * 0.92 if sma200 else None), price * 0.84] if x and x > 0 and x < price]
        risk_stop = round(max(stop_candidates), 2) if stop_candidates else round(price * 0.85, 2)
    else:
        entry_low = entry_high = target_12m = risk_stop = None

    if action_tone == "rose":
        max_weight = "0% (Ficar de fora)"
    elif action_tone == "amber" and "CARO" in action:
        max_weight = "3% a 5% (só após recuo)"
    elif vol <= 24 and overall_score >= 72:
        max_weight = "8% a 12% da carteira"
    elif vol <= 38 and overall_score >= 60:
        max_weight = "5% a 8% da carteira"
    else:
        max_weight = "2% a 4% (posição tática)"

    horizon = (
        "Renda Mensal Contínua (Buy & Hold)"
        if asset_class in {"FII", "Fiagro", "FI-Infra"}
        else "Longo Prazo (2 a 5+ anos)"
        if overall_score >= 65
        else "Curto / Médio Prazo (Revisão a cada balanço)"
    )

    pref = "R$ " if currency == "BRL" else "US$ "
    evo_txt = (
        f"os balanços confirmam melhora operacional (índice {evo_index:+d})"
        if evo_index >= 10
        else f"os resultados mostram deterioração (índice {evo_index:+d})"
        if evo_index <= -10
        else f"os resultados seguem estáveis (índice {evo_index:+d})"
    )

    if action_tone == "emerald":
        rationale = (
            f"Veredito direto para {ticker}: HORA DE COMPRAR. A companhia combina qualidade fundamentalista ({overall_score}/100), "
            f"{evo_txt} e negocia com margem de segurança de {upside_pct:+.1f}% frente ao preço justo ponderado da mesa ({pref}{composite_fair_price:.2f}). "
            f"Alvo de 12 meses em {pref}{target_12m:.2f}, com alocação sugerida de até {max_weight}."
        )
    elif action_tone == "green":
        rationale = (
            f"Veredito direto para {ticker}: ACUMULAR FRACIONADO. Os fundamentos sustentam a tese ({overall_score}/100) e {evo_txt}. "
            f"Execute compras parciais dentro da zona de {pref}{entry_low:.2f} a {pref}{entry_high:.2f} buscando alvo de {pref}{target_12m:.2f} ({upside_pct:+.1f}%)."
        )
    elif "CARO" in action:
        rationale = (
            f"Veredito direto para {ticker}: EXCELENTE ATIVO, MAS SEM MARGEM DE SEGURANÇA HOJE. Apesar da qualidade ({overall_score}/100) e de {evo_txt}, "
            f"a cotação atual ({pref}{price:.2f}) está acima do preço justo ponderado ({pref}{composite_fair_price:.2f} • {upside_pct:+.1f}%). "
            f"Disciplina institucional: aguarde correção para a zona de {pref}{entry_low:.2f}–{pref}{entry_high:.2f} antes de aportar pesado."
        )
    elif action_tone == "amber":
        rationale = (
            f"Veredito direto para {ticker}: MANTER / AGUARDAR GATILHO. Relação risco-retorno equilibrada ({overall_score}/100) e {evo_txt}. "
            f"Não há assimetria forte o suficiente para compra agressiva agora; monitore o próximo balanço."
        )
    else:
        rationale = (
            f"Veredito direto para {ticker}: FICAR DE FORA / PROTEGER CAPITAL. Score frágil ({overall_score}/100) e {evo_txt}. "
            f"O risco operacional ou de valuation supera o retorno esperado; priorize ativos melhor ranqueados."
        )

    return {
        "action": action,
        "action_tone": action_tone,
        "conviction_score": conviction_score,
        "conviction_label": conviction_label,
        "composite_fair_price": composite_fair_price,
        "upside_12m_pct": upside_pct,
        "entry_zone_low": entry_low,
        "entry_zone_high": entry_high,
        "target_12m": target_12m,
        "risk_stop_level": risk_stop,
        "max_position_pct": max_weight,
        "horizon": horizon,
        "anchors_used": [{"label": lbl, "value": round(val, 2)} for lbl, val, _ in anchors],
        "assertive_rationale": rationale,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
