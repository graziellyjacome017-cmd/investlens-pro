from __future__ import annotations

import html
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

POSITIVE_TERMS = {
    # Portuguese
    "lucro": 2.0,
    "alta": 1.5,
    "sobe": 1.5,
    "subiu": 1.5,
    "avança": 1.5,
    "dispara": 2.2,
    "recorde": 2.5,
    "dividendo": 2.2,
    "dividendos": 2.2,
    "jcp": 2.0,
    "proventos": 2.0,
    "compra": 2.0,
    "recomendação de compra": 2.8,
    "eleva": 1.8,
    "elevou": 1.8,
    "supera": 2.2,
    "superou": 2.2,
    "acima do esperado": 2.6,
    "crescimento": 1.8,
    "cresce": 1.8,
    "expansão": 1.8,
    "aprovação": 1.5,
    "aprovado": 1.5,
    "contrato": 1.6,
    "parceria": 1.5,
    "redução de dívida": 2.2,
    "desalavancagem": 2.2,
    "eficiência": 1.5,
    "recompra": 2.0,
    "otimismo": 1.6,
    "forte": 1.3,
    "sólido": 1.6,
    "valorização": 1.8,
    "upgrade": 2.4,
    "outperform": 2.2,
    # English
    "beat": 2.2,
    "beats": 2.2,
    "surge": 2.2,
    "surges": 2.2,
    "rally": 2.0,
    "rallies": 2.0,
    "gain": 1.5,
    "gains": 1.5,
    "profit": 1.8,
    "growth": 1.8,
    "record": 2.2,
    "dividend": 2.0,
    "buyback": 2.0,
    "buy": 1.8,
    "strong": 1.5,
    "bullish": 2.0,
    "raise": 1.6,
    "raises": 1.6,
    "raised": 1.6,
    "outperforms": 2.2,
    "breakthrough": 2.2,
    "guidance": 1.0,
    "boost": 1.8,
    "soars": 2.3,
}

NEGATIVE_TERMS = {
    # Portuguese
    "prejuízo": -2.5,
    "queda": -1.8,
    "cai": -1.6,
    "caiu": -1.6,
    "desaba": -2.5,
    "recua": -1.5,
    "tombo": -2.3,
    "abaixo do esperado": -2.6,
    "frustra": -2.2,
    "dívida": -1.2,
    "endividamento": -1.6,
    "processo": -1.8,
    "investigação": -2.2,
    "multa": -2.0,
    "risco": -1.3,
    "alerta": -1.4,
    "corte": -1.8,
    "reduz": -1.5,
    "reduziu": -1.5,
    "rebaixamento": -2.5,
    "rebaixa": -2.3,
    "venda": -1.8,
    "downgrade": -2.5,
    "underperform": -2.2,
    "crise": -2.2,
    "calote": -2.8,
    "recuperação judicial": -3.0,
    "demissão": -1.6,
    "greve": -1.7,
    "pressão": -1.3,
    "inflação": -1.2,
    "juros altos": -1.5,
    "selic": -0.6,
    "desvalorização": -1.8,
    "fraco": -1.7,
    # English
    "loss": -2.2,
    "losses": -2.2,
    "drop": -1.8,
    "drops": -1.8,
    "fall": -1.6,
    "falls": -1.6,
    "plunge": -2.5,
    "plunges": -2.5,
    "miss": -2.2,
    "misses": -2.2,
    "missed": -2.2,
    "cut": -1.8,
    "cuts": -1.8,
    "lawsuit": -2.2,
    "probe": -2.0,
    "investigation": -2.2,
    "fine": -1.8,
    "bearish": -2.0,
    "weak": -1.8,
    "slump": -2.2,
    "decline": -1.7,
    "warning": -1.8,
    "concern": -1.4,
    "concerns": -1.4,
    "sell": -1.8,
    "risk": -1.3,
    "tariff": -1.5,
    "layoff": -1.8,
    "layoffs": -1.8,
}

CATEGORY_RULES: list[tuple[str, list[str]]] = [
    (
        "Dividendos & Proventos",
        ["dividendo", "dividendos", "jcp", "proventos", "dividend", "yield", "payout", "recompra", "buyback"],
    ),
    (
        "Resultados & Balanço",
        [
            "lucro", "balanço", "trimestre", "1t", "2t", "3t", "4t", "receita", "ebitda",
            "margem", "earnings", "revenue", "quarter", "q1", "q2", "q3", "q4", "guidance", "prejuízo",
        ],
    ),
    (
        "Risco & Regulatório",
        [
            "cvm", "sec", "ibama", "aneel", "anatel", "cade", "multa", "processo", "investigação",
            "lawsuit", "probe", "regulation", "antitrust", "imposto", "tribut", "tarifa", "tariff",
        ],
    ),
    (
        "Expansão & M&A",
        [
            "aquisição", "compra", "fusão", "investimento", "capex", "fábrica", "projeto",
            "contrato", "parceria", "acquisition", "merger", "deal", "ai", "launch", "expansão",
        ],
    ),
    (
        "Macroeconomia & Juros",
        [
            "selic", "copom", "fed", "juros", "inflação", "ipca", "dólar", "cambio", "câmbio",
            "pib", "petróleo", "brent", "minério", "interest rate", "inflation", "oil", "iron ore",
        ],
    ),
]


def _clean_html(text: str) -> str:
    if not text:
        return ""
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _format_iso_date(dt: datetime | None) -> str:
    if not dt:
        return datetime.now(timezone.utc).isoformat()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def _detect_category(text_lower: str) -> str:
    for category, keywords in CATEGORY_RULES:
        if any(kw in text_lower for kw in keywords):
            return category
    return "Mercado & Cotação"


def _score_sentiment(text_lower: str) -> tuple[int, str, list[str]]:
    score_raw = 0.0
    matched_signals: list[str] = []

    for term, weight in POSITIVE_TERMS.items():
        if re.search(rf"\b{re.escape(term)}\b", text_lower):
            score_raw += weight
            matched_signals.append(f"+ {term}")

    for term, weight in NEGATIVE_TERMS.items():
        if re.search(rf"\b{re.escape(term)}\b", text_lower):
            score_raw += weight
            matched_signals.append(f"- {term}")

    # Normalize to -100 .. +100
    normalized = max(-100, min(100, int(round(score_raw * 18))))

    if normalized >= 18:
        label = "Positivo"
    elif normalized <= -18:
        label = "Negativo"
    else:
        label = "Neutro"

    return normalized, label, matched_signals[:6]


def _build_dissection(
    title: str,
    summary: str,
    category: str,
    sentiment_label: str,
    sentiment_score: int,
    company_name: str,
    ticker: str,
) -> dict[str, Any]:
    """Produces a structured Portuguese breakdown ('destrinchado') for each news item."""
    if category == "Dividendos & Proventos":
        horizon = "Curto e Médio Prazo"
        if sentiment_label == "Positivo":
            impact = (
                f"Sinaliza forte geração de caixa em {company_name} e reforça a tese de renda passiva. "
                "Distribuições consistentes costumam sustentar o preço da ação próximo à data-com."
            )
            watch = "Confirmar a data-com (data de corte), o valor por ação (DY implícito) e se o payout não compromete investimentos futuros."
        elif sentiment_label == "Negativo":
            impact = (
                f"Possível redução ou retenção de proventos em {ticker}, o que tende a frustrar investidores focados em dividendos no curto prazo."
            )
            watch = "Verificar se a retenção visa desalavancagem ou capex estratégico que gere retorno maior no longo prazo."
        else:
            impact = f"Atualização sobre política de proventos ou recompra de ações de {company_name}."
            watch = "Acompanhar o cronograma de pagamento e o impacto no Dividend Yield anualizado."

    elif category == "Resultados & Balanço":
        horizon = "Médio e Longo Prazo"
        if sentiment_label == "Positivo":
            impact = (
                f"Números operacionais positivos reforçam os fundamentos de {company_name}, "
                "podendo gerar revisões altistas de lucro-alvo pelos analistas e compressão do múltiplo P/L."
            )
            watch = "Checar se o crescimento veio de receita recorrente e expansão de margem (e não apenas de efeitos não-recorrentes)."
        elif sentiment_label == "Negativo":
            impact = (
                f"Pressão sobre lucros ou margens de {company_name} pode levar a revisões negativas de consenso e aumento de volatilidade."
            )
            watch = "Observar se a pressão é pontual (sazonal/câmbio) ou estrutural (perda de market share ou aumento de custos)."
        else:
            impact = f"Divulgação ou prévia de resultados financeiros de {company_name} com sinais mistos para o mercado."
            watch = "Comparar EBITDA, lucro líquido e geração de caixa livre frente ao consenso do mercado."

    elif category == "Risco & Regulatório":
        horizon = "Curto a Longo Prazo"
        impact = (
            f"Fatores regulatórios, jurídicos ou tributários adicionam prêmio de risco ao papel {ticker}. "
            "Mesmo sem efeito imediato no caixa, incertezas jurídicas costumam comprimir múltiplos (P/L e EV/EBITDA)."
        )
        watch = "Acompanhar o valor potencial de provisões/contingências e se há risco de recorrência operacional."

    elif category == "Expansão & M&A":
        horizon = "Longo Prazo"
        if sentiment_label == "Positivo":
            impact = (
                f"Movimento estratégico de crescimento ou parceria para {company_name}, com potencial de destravar novas receitas e sinergias."
            )
            watch = "Avaliar o múltiplo pago (ou ROI esperado do projeto) e o impacto na alavancagem (Dívida Líquida/EBITDA)."
        else:
            impact = (
                f"Movimentação de capital ou M&A em {company_name} exige atenção quanto à execução e retorno sobre o capital investido (ROIC)."
            )
            watch = "Monitorar o cronograma de integração e se haverá necessidade de nova dívida ou emissão de ações."

    elif category == "Macroeconomia & Juros":
        horizon = "Curto e Médio Prazo"
        impact = (
            f"Fatores macroeconômicos (juros, câmbio ou commodities) afetam diretamente o custo de capital, a taxa de desconto e as margens de {company_name}."
        )
        watch = "Relacionar o movimento da Selic/Fed, dólar ou commodity-chave com a estrutura de receita e dívida da empresa."

    else:
        horizon = "Curto Prazo"
        if sentiment_label == "Positivo":
            impact = f"Fluxo de notícias construtivo favorece o momentum de {ticker} no curto prazo."
        elif sentiment_label == "Negativo":
            impact = f"Tom cauteloso na manchete pode gerar realização de lucros ou pressão vendedora pontual em {ticker}."
        else:
            impact = f"Notícia informativa de acompanhamento de mercado para {company_name} sem catalisador claro imediato."
        watch = "Observar o volume de negociação e se o movimento reflete mudança real nos fundamentos."

    clean_summary = summary.strip()
    if not clean_summary or clean_summary.lower() == title.lower():
        what_happened = f"Manchete reporta: \"{title}\"."
    else:
        what_happened = clean_summary[:340] + ("..." if len(clean_summary) > 340 else "")

    return {
        "o_que_aconteceu": what_happened,
        "impacto_fundamentos": impact,
        "o_que_observar": watch,
        "horizonte": horizon,
    }


def fetch_google_news_rss(query: str, is_br: bool, limit: int = 8) -> list[dict[str, Any]]:
    encoded = urllib.parse.quote(query)
    if is_br:
        url = f"https://news.google.com/rss/search?q={encoded}&hl=pt-BR&gl=BR&ceid=BR:pt-419"
    else:
        url = f"https://news.google.com/rss/search?q={encoded}&hl=pt-BR&gl=BR&ceid=BR:pt-419"

    items: list[dict[str, Any]] = []
    try:
        with httpx.Client(timeout=6.0, follow_redirects=True) as client:
            resp = client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code != 200:
                return []
            root = ET.fromstring(resp.text)
            for item in root.findall("./channel/item")[:limit]:
                title = _clean_html(item.findtext("title") or "")
                link = (item.findtext("link") or "").strip()
                pub_date_raw = item.findtext("pubDate") or ""
                source_el = item.find("source")
                source = source_el.text.strip() if source_el is not None and source_el.text else "Google News"
                description = _clean_html(item.findtext("description") or "")

                # Google News titles often end with " - Source"
                if " - " in title and source:
                    parts = title.rsplit(" - ", 1)
                    if len(parts[1]) < 40:
                        title = parts[0].strip()

                dt = None
                if pub_date_raw:
                    try:
                        dt = parsedate_to_datetime(pub_date_raw)
                    except Exception:
                        dt = None

                items.append(
                    {
                        "title": title,
                        "summary": description,
                        "link": link,
                        "publisher": source,
                        "published_at": _format_iso_date(dt),
                    }
                )
    except Exception:
        return []
    return items


def parse_yfinance_news(raw_news: list[dict[str, Any]], limit: int = 8) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for entry in (raw_news or [])[:limit]:
        # yfinance >= 0.2.50 nests under "content"
        content = entry.get("content") if isinstance(entry.get("content"), dict) else entry
        title = _clean_html(content.get("title") or entry.get("title") or "")
        if not title:
            continue
        summary = _clean_html(content.get("summary") or content.get("description") or "")
        provider = content.get("provider") or {}
        publisher = (
            provider.get("displayName")
            if isinstance(provider, dict)
            else entry.get("publisher")
        ) or "Yahoo Finance"

        canonical = content.get("canonicalUrl") or content.get("clickThroughUrl") or {}
        link = (
            canonical.get("url")
            if isinstance(canonical, dict)
            else entry.get("link")
        ) or ""

        pub_str = content.get("pubDate") or content.get("displayTime")
        if not pub_str and entry.get("providerPublishTime"):
            try:
                pub_str = datetime.fromtimestamp(
                    int(entry["providerPublishTime"]), tz=timezone.utc
                ).isoformat()
            except Exception:
                pub_str = None

        items.append(
            {
                "title": title,
                "summary": summary,
                "link": link,
                "publisher": publisher,
                "published_at": pub_str or datetime.now(timezone.utc).isoformat(),
            }
        )
    return items


def dissect_news_for_ticker(
    ticker: str,
    company_name: str,
    yf_raw_news: list[dict[str, Any]],
) -> dict[str, Any]:
    is_br = ticker.upper().endswith(".SA")
    base_symbol = ticker.upper().replace(".SA", "")
    short_name = (company_name or base_symbol).split(" ")[0]
    query = f"{base_symbol} {short_name} ações" if is_br else f"{base_symbol} {short_name} stock"

    rss_items = fetch_google_news_rss(query=query, is_br=is_br, limit=8)
    yf_items = parse_yfinance_news(yf_raw_news, limit=8)

    # Combine & deduplicate by normalized title prefix
    combined: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for item in rss_items + yf_items:
        key = re.sub(r"[^a-z0-9]", "", item["title"].lower())[:42]
        if not key or key in seen_keys:
            continue
        seen_keys.add(key)
        combined.append(item)

    combined = combined[:12]

    dissected_articles: list[dict[str, Any]] = []
    pos_count = 0
    neg_count = 0
    neu_count = 0
    total_score = 0

    for idx, item in enumerate(combined):
        full_text = f"{item['title']} {item['summary']}".lower()
        category = _detect_category(full_text)
        sent_score, sent_label, signals = _score_sentiment(full_text)

        if sent_label == "Positivo":
            pos_count += 1
        elif sent_label == "Negativo":
            neg_count += 1
        else:
            neu_count += 1
        total_score += sent_score

        dissection = _build_dissection(
            title=item["title"],
            summary=item["summary"],
            category=category,
            sentiment_label=sent_label,
            sentiment_score=sent_score,
            company_name=company_name or base_symbol,
            ticker=base_symbol,
        )

        dissected_articles.append(
            {
                "id": f"news-{idx}",
                "title": item["title"],
                "publisher": item["publisher"],
                "published_at": item["published_at"],
                "link": item["link"],
                "category": category,
                "sentiment": sent_label,
                "sentiment_score": sent_score,
                "signals": signals,
                "destrinchado": dissection,
            }
        )

    avg_score = int(round(total_score / len(dissected_articles))) if dissected_articles else 0
    if avg_score >= 15:
        overall_sentiment = "Positivo"
    elif avg_score <= -15:
        overall_sentiment = "Negativo"
    else:
        overall_sentiment = "Neutro"

    # Build executive news summary
    if not dissected_articles:
        executive_summary = (
            f"Não encontramos notícias recentes indexadas para {base_symbol} no momento. "
            "A recomendação se baseia prioritariamente nos parâmetros fundamentalistas e técnicos."
        )
    else:
        executive_summary = (
            f"Foram analisadas e destrinchadas {len(dissected_articles)} notícias recentes sobre {company_name or base_symbol}: "
            f"{pos_count} positivas, {neu_count} neutras e {neg_count} negativas. "
            f"O fluxo de notícias atual apresenta viés {overall_sentiment.lower()} (índice {avg_score:+d})."
        )

    return {
        "overall_sentiment": overall_sentiment,
        "overall_score": avg_score,
        "counts": {
            "total": len(dissected_articles),
            "positive": pos_count,
            "neutral": neu_count,
            "negative": neg_count,
        },
        "executive_summary": executive_summary,
        "articles": dissected_articles,
    }
