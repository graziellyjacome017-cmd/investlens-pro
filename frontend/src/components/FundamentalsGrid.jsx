import {
  formatCompactNumber,
  formatCurrency,
  formatMultiple,
  formatPct,
} from '../utils/formatters'

function getStatus(metricKey, value) {
  if (value === null || value === undefined) return { label: 'N/D', cls: 'text-slate-400 bg-slate-800/70' }
  switch (metricKey) {
    case 'pe':
      if (value <= 0) return { label: 'Prejuízo', cls: 'text-rose-300 bg-rose-500/15' }
      if (value <= 12) return { label: 'Barato', cls: 'text-emerald-300 bg-emerald-500/15' }
      if (value <= 22) return { label: 'Justo', cls: 'text-sky-300 bg-sky-500/15' }
      return { label: 'Esticado', cls: 'text-amber-300 bg-amber-500/15' }
    case 'pb':
      if (value <= 1.02) return { label: 'Descontado', cls: 'text-emerald-300 bg-emerald-500/15' }
      if (value <= 2.5) return { label: 'Equilibrado', cls: 'text-sky-300 bg-sky-500/15' }
      return { label: 'Prêmio', cls: 'text-amber-300 bg-amber-500/15' }
    case 'dy':
      if (value >= 7.5) return { label: 'Alto DY', cls: 'text-emerald-300 bg-emerald-500/15' }
      if (value >= 3.0) return { label: 'Moderado', cls: 'text-sky-300 bg-sky-500/15' }
      return { label: 'Baixo', cls: 'text-slate-300 bg-slate-800' }
    case 'roe':
      if (value >= 15) return { label: 'Excelente', cls: 'text-emerald-300 bg-emerald-500/15' }
      if (value >= 8) return { label: 'Bom', cls: 'text-sky-300 bg-sky-500/15' }
      return { label: 'Fraco', cls: 'text-rose-300 bg-rose-500/15' }
    case 'margin':
      if (value >= 15) return { label: 'Forte', cls: 'text-emerald-300 bg-emerald-500/15' }
      if (value > 0) return { label: 'Positiva', cls: 'text-sky-300 bg-sky-500/15' }
      return { label: 'Negativa', cls: 'text-rose-300 bg-rose-500/15' }
    case 'dte':
      if (value <= 60) return { label: 'Conservadora', cls: 'text-emerald-300 bg-emerald-500/15' }
      if (value <= 150) return { label: 'Controlada', cls: 'text-sky-300 bg-sky-500/15' }
      return { label: 'Alavancada', cls: 'text-rose-300 bg-rose-500/15' }
    case 'rsi':
      if (value < 32) return { label: 'Sobrevenda', cls: 'text-emerald-300 bg-emerald-500/15' }
      if (value <= 68) return { label: 'Neutro', cls: 'text-sky-300 bg-sky-500/15' }
      return { label: 'Sobrecompra', cls: 'text-amber-300 bg-amber-500/15' }
    case 'ret':
      if (value >= 10) return { label: 'Alta Forte', cls: 'text-emerald-300 bg-emerald-500/15' }
      if (value >= 0) return { label: 'Positivo', cls: 'text-sky-300 bg-sky-500/15' }
      return { label: 'Negativo', cls: 'text-rose-300 bg-rose-500/15' }
    default:
      return { label: 'Real', cls: 'text-slate-300 bg-slate-800' }
  }
}

export default function FundamentalsGrid({
  fundamentals,
  technicals,
  dividends,
  currency,
  price,
  assetClass,
}) {
  let cards = []

  if (assetClass === 'FII') {
    cards = [
      {
        title: 'Dividend Yield (12M)',
        value: formatPct(fundamentals.dividend_yield_pct),
        hint: 'Soma real dos rendimentos pagos nos últimos 12 meses / cota',
        status: getStatus('dy', fundamentals.dividend_yield_pct),
      },
      {
        title: 'Último Rendimento',
        value: formatCurrency(dividends?.last_dividend, currency),
        hint: 'Último provento distribuído por cota',
        status: { label: 'Mensal', cls: 'text-emerald-300 bg-emerald-500/15' },
      },
      {
        title: 'Média Mensal (12M)',
        value: formatCurrency(dividends?.monthly_avg_12m, currency),
        hint: `Baseado em ${dividends?.count_12m || 0} pagamentos em 12 meses`,
        status: { label: 'Recorrência', cls: 'text-sky-300 bg-sky-500/15' },
      },
      {
        title: 'P/VP (Preço / Valor Patrim.)',
        value: formatMultiple(fundamentals.pb_ratio),
        hint: 'Abaixo de 1,00x indica desconto frente ao patrimônio',
        status: getStatus('pb', fundamentals.pb_ratio),
      },
      {
        title: 'Liquidez Diária Média',
        value: formatCompactNumber(technicals.avg_daily_volume_money, currency),
        hint: 'Volume financeiro médio negociado nos últimos 30 dias',
        status:
          (technicals.avg_daily_volume_money || 0) >= 1_000_000
            ? { label: 'Alta', cls: 'text-emerald-300 bg-emerald-500/15' }
            : { label: 'Moderada', cls: 'text-amber-300 bg-amber-500/15' },
      },
      {
        title: 'Retorno Cota (12M)',
        value: formatPct(technicals.return_12m_pct, true),
        hint: 'Variação da cota ajustada nos últimos 12 meses',
        status: getStatus('ret', technicals.return_12m_pct),
      },
      {
        title: 'RSI (14 dias)',
        value: technicals.rsi_14 !== null ? technicals.rsi_14.toFixed(1) : '—',
        hint: 'Índice de Força Relativa (<32 sobrevenda)',
        status: getStatus('rsi', technicals.rsi_14),
      },
      {
        title: 'Volatilidade Anual',
        value: formatPct(technicals.volatility_annual_pct),
        hint: 'Oscilação anualizada da cota',
        status: { label: 'Risco', cls: 'text-slate-300 bg-slate-800' },
      },
    ]
  } else if (assetClass === 'ETF' || assetClass === 'Cripto') {
    cards = [
      {
        title: 'Retorno (12 Meses)',
        value: formatPct(technicals.return_12m_pct, true),
        hint: 'Rentabilidade acumulada ajustada em 12 meses',
        status: getStatus('ret', technicals.return_12m_pct),
      },
      {
        title: 'Volatilidade Anual',
        value: formatPct(technicals.volatility_annual_pct),
        hint: 'Medida de risco/oscilação anualizada',
        status: { label: 'Volatilidade', cls: 'text-slate-300 bg-slate-800' },
      },
      {
        title: 'Dividend Yield (12M)',
        value: formatPct(fundamentals.dividend_yield_pct),
        hint: 'Proventos distribuídos pelo fundo/ativo em 12M',
        status: getStatus('dy', fundamentals.dividend_yield_pct),
      },
      {
        title: 'Liquidez Diária Média',
        value: formatCompactNumber(technicals.avg_daily_volume_money, currency),
        hint: 'Volume financeiro médio negociado por dia',
        status: { label: 'Liquidez', cls: 'text-sky-300 bg-sky-500/15' },
      },
      {
        title: 'Média Móvel 50d',
        value: formatCurrency(technicals.sma_50, currency),
        hint: price && technicals.sma_50 ? (price >= technicals.sma_50 ? 'Preço acima da SMA 50d' : 'Preço abaixo da SMA 50d') : 'Tendência intermediária',
        status: { label: 'Técnico', cls: 'text-slate-300 bg-slate-800' },
      },
      {
        title: 'Média Móvel 200d',
        value: formatCurrency(technicals.sma_200, currency),
        hint: price && technicals.sma_200 ? (price >= technicals.sma_200 ? 'Tendência primária de alta' : 'Abaixo da tendência primária') : 'Tendência longa',
        status: { label: 'Longo Prazo', cls: 'text-slate-300 bg-slate-800' },
      },
      {
        title: 'RSI (14 dias)',
        value: technicals.rsi_14 !== null ? technicals.rsi_14.toFixed(1) : '—',
        hint: '<32 sobrevenda, >68 esticado',
        status: getStatus('rsi', technicals.rsi_14),
      },
      {
        title: 'Valor de Mercado',
        value: formatCompactNumber(fundamentals.market_cap, currency),
        hint: 'Capitalização ou patrimônio líquido reportado',
        status: { label: 'Porte', cls: 'text-slate-300 bg-slate-800' },
      },
    ]
  } else {
    cards = [
      {
        title: 'P/L (Preço / Lucro)',
        value: formatMultiple(fundamentals.pe_ratio),
        hint: 'Anos para reaver o valor via lucros atuais',
        status: getStatus('pe', fundamentals.pe_ratio),
      },
      {
        title: 'P/VP (Preço / Valor Patrim.)',
        value: formatMultiple(fundamentals.pb_ratio),
        hint: 'Relação entre valor de mercado e patrimônio',
        status: getStatus('pb', fundamentals.pb_ratio),
      },
      {
        title: 'Dividend Yield (12M)',
        value: formatPct(fundamentals.dividend_yield_pct),
        hint: 'Retorno anual em proventos sobre a cotação',
        status: getStatus('dy', fundamentals.dividend_yield_pct),
      },
      {
        title: 'ROE (Retorno s/ Patrimônio)',
        value: formatPct(fundamentals.roe_pct),
        hint: 'Eficiência da empresa em gerar lucro',
        status: getStatus('roe', fundamentals.roe_pct),
      },
      {
        title: 'Margem Líquida',
        value: formatPct(fundamentals.profit_margin_pct),
        hint: 'Percentual da receita convertido em lucro',
        status: getStatus('margin', fundamentals.profit_margin_pct),
      },
      {
        title: 'EV / EBITDA',
        value: formatMultiple(fundamentals.ev_ebitda),
        hint: 'Valor da firma sobre geração operacional de caixa',
        status: getStatus('pe', fundamentals.ev_ebitda),
      },
      {
        title: 'Dívida / Patrimônio',
        value:
          fundamentals.debt_to_equity !== null && fundamentals.debt_to_equity !== undefined
            ? formatPct(fundamentals.debt_to_equity)
            : '—',
        hint: 'Nível de alavancagem financeira total',
        status: getStatus('dte', fundamentals.debt_to_equity),
      },
      {
        title: 'Cresc. de Receita (YoY)',
        value: formatPct(fundamentals.revenue_growth_pct, true),
        hint: 'Expansão das vendas nos últimos 12 meses',
        status: getStatus('ret', fundamentals.revenue_growth_pct),
      },
      {
        title: 'Valor de Mercado',
        value: formatCompactNumber(fundamentals.market_cap, currency),
        hint: 'Capitalização total da companhia na bolsa',
        status: { label: 'Market Cap', cls: 'text-slate-300 bg-slate-800' },
      },
      {
        title: 'Liquidez Diária Média',
        value: formatCompactNumber(technicals.avg_daily_volume_money, currency),
        hint: 'Volume financeiro médio negociado por dia',
        status: { label: 'Liquidez', cls: 'text-sky-300 bg-sky-500/15' },
      },
      {
        title: 'RSI (14 dias)',
        value: technicals.rsi_14 !== null ? technicals.rsi_14.toFixed(1) : '—',
        hint: 'Índice de Força Relativa (<32 sobrevenda, >68 esticado)',
        status: getStatus('rsi', technicals.rsi_14),
      },
      {
        title: 'Retorno 12M / Volatilidade',
        value: `${formatPct(technicals.return_12m_pct, true)} / ${formatPct(technicals.volatility_annual_pct)}`,
        hint: fundamentals.beta ? `Beta: ${fundamentals.beta.toFixed(2)} vs índice` : 'Retorno 12M vs Risco anual',
        status: getStatus('ret', technicals.return_12m_pct),
      },
    ]
  }

  const low52 = fundamentals.fifty_two_week_low
  const high52 = fundamentals.fifty_two_week_high
  let rangePct = 50
  if (low52 !== null && high52 !== null && price !== null && high52 > low52) {
    rangePct = Math.max(0, Math.min(100, ((price - low52) / (high52 - low52)) * 100))
  }

  return (
    <div className="space-y-4">
      {low52 !== null && high52 !== null && (
        <div className="rounded-2xl border border-slate-800/80 bg-slate-900/70 p-4">
          <div className="mb-2 flex items-center justify-between text-xs">
            <span className="font-medium text-slate-400">
              Faixa de 52 Semanas (Mínima — Máxima)
            </span>
            <span className="font-mono text-slate-300">
              Atual em <strong className="text-white">{rangePct.toFixed(0)}%</strong> do intervalo
            </span>
          </div>
          <div className="flex items-center gap-3">
            <span className="font-mono text-xs text-rose-300">
              {formatCurrency(low52, currency)}
            </span>
            <div className="relative h-2 flex-1 rounded-full bg-slate-800">
              <div
                className="h-full rounded-full bg-gradient-to-r from-rose-500 via-amber-400 to-emerald-500"
                style={{ width: `${rangePct}%` }}
              />
              <div
                className="absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-slate-950 bg-white shadow"
                style={{ left: `${rangePct}%` }}
              />
            </div>
            <span className="font-mono text-xs text-emerald-300">
              {formatCurrency(high52, currency)}
            </span>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((c) => (
          <div
            key={c.title}
            className="flex flex-col justify-between rounded-2xl border border-slate-800/80 bg-slate-900/70 p-4 transition hover:border-slate-700"
          >
            <div className="flex items-start justify-between gap-2">
              <span className="text-xs font-medium text-slate-400">{c.title}</span>
              <span className={`shrink-0 rounded-md px-2 py-0.5 text-[10px] font-semibold ${c.status.cls}`}>
                {c.status.label}
              </span>
            </div>
            <div className="my-2 font-mono text-lg font-bold text-white">{c.value}</div>
            <p className="text-[11px] leading-snug text-slate-500">{c.hint}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
