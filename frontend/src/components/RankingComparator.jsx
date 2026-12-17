import { useEffect, useState } from 'react'
import { ArrowUpRight, BarChart3, Loader2, Scale, Trophy } from 'lucide-react'
import {
  formatCurrency,
  formatMultiple,
  formatPct,
  getVerdictStyles,
} from '../utils/formatters'

const CATEGORIES = [
  { id: 'all', label: 'Todos' },
  { id: 'b3', label: 'Ações B3' },
  { id: 'fiis', label: 'FIIs' },
  { id: 'bdrs', label: 'BDRs' },
  { id: 'global', label: 'Internacional' },
  { id: 'etfs', label: 'ETFs' },
]

const COMPARE_PRESETS = [
  { label: 'Bancos & Commodities', tickers: 'PETR4, VALE3, ITUB4' },
  { label: 'Top FIIs', tickers: 'MXRF11, HGLG11, XPML11' },
  { label: 'BDRs Tech', tickers: 'AAPL34, NVDC34, MSFT34' },
  { label: 'Big Techs EUA', tickers: 'NVDA, AAPL, MSFT' },
]

export default function RankingComparator({ onSelectTicker }) {
  const [category, setCategory] = useState('all')
  const [ranking, setRanking] = useState([])
  const [loadingRank, setLoadingRank] = useState(false)

  const [compareInput, setCompareInput] = useState('PETR4, VALE3, ITUB4')
  const [compareItems, setCompareItems] = useState([])
  const [loadingCompare, setLoadingCompare] = useState(false)

  useEffect(() => {
    let cancelled = false
    async function loadRanking() {
      setLoadingRank(true)
      try {
        const res = await fetch(`/api/ranking?category=${category}`)
        if (res.ok) {
          const data = await res.json()
          if (!cancelled) setRanking(data.items || [])
        }
      } finally {
        if (!cancelled) setLoadingRank(false)
      }
    }
    loadRanking()
    return () => {
      cancelled = true
    }
  }, [category])

  async function runCompare(tickersStr) {
    if (!tickersStr.trim()) return
    setLoadingCompare(true)
    try {
      const res = await fetch(
        `/api/compare?tickers=${encodeURIComponent(tickersStr.trim())}`
      )
      if (res.ok) {
        const data = await res.json()
        setCompareItems(data.items || [])
      }
    } finally {
      setLoadingCompare(false)
    }
  }

  useEffect(() => {
    runCompare(compareInput)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const compareMetrics = [
    {
      label: 'Classe do Ativo',
      getValue: (d) => d.asset_class,
      format: (v) => v || '—',
      best: null,
    },
    {
      label: 'Nota Geral (Score)',
      getValue: (d) => d.scoring.overall_score,
      format: (v) => `${v}/100`,
      best: 'max',
    },
    {
      label: 'Cotação Atual',
      getValue: (d) => d.price,
      format: (v, d) => formatCurrency(v, d.currency),
      best: null,
    },
    {
      label: 'Dividend Yield (12M)',
      getValue: (d) => d.fundamentals.dividend_yield_pct,
      format: (v) => formatPct(v),
      best: 'max',
    },
    {
      label: 'Retorno 12M',
      getValue: (d) => d.technicals.return_12m_pct,
      format: (v) => formatPct(v, true),
      best: 'max',
    },
    {
      label: 'P/L (Preço/Lucro)',
      getValue: (d) => d.fundamentals.pe_ratio,
      format: (v) => formatMultiple(v),
      best: 'min_pos',
    },
    {
      label: 'P/VP',
      getValue: (d) => d.fundamentals.pb_ratio,
      format: (v) => formatMultiple(v),
      best: 'min_pos',
    },
    {
      label: 'ROE',
      getValue: (d) => d.fundamentals.roe_pct,
      format: (v) => formatPct(v),
      best: 'max',
    },
    {
      label: 'Margem Líquida',
      getValue: (d) => d.fundamentals.profit_margin_pct,
      format: (v) => formatPct(v),
      best: 'max',
    },
  ]

  function getBestTicker(metric) {
    if (!metric.best || compareItems.length < 2) return null
    const valid = compareItems
      .map((d) => ({ ticker: d.ticker, val: metric.getValue(d) }))
      .filter((x) => typeof x.val === 'number' && !Number.isNaN(x.val))
    if (!valid.length) return null
    if (metric.best === 'max') {
      return valid.reduce((a, b) => (b.val > a.val ? b : a)).ticker
    }
    if (metric.best === 'min_pos') {
      const positives = valid.filter((x) => x.val > 0)
      if (!positives.length) return null
      return positives.reduce((a, b) => (b.val < a.val ? b : a)).ticker
    }
    return null
  }

  return (
    <div className="space-y-6">
      {/* Ranking Section */}
      <div className="rounded-2xl border border-slate-800/80 bg-slate-900/70 p-5">
        <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="flex items-center gap-2 text-sm font-bold text-white">
              <Trophy className="h-4 w-4 text-amber-400" />
              <span>Ranking Multi-Ativos (Ações, FIIs, BDRs, ETFs & Global)</span>
            </div>
            <p className="text-xs text-slate-400">
              Classificação em tempo real pelos parâmetros específicos de cada classe de ativo. Clique para abrir a análise completa.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-1 rounded-xl border border-slate-800 bg-slate-950/70 p-1">
            {CATEGORIES.map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setCategory(m.id)}
                className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                  category === m.id
                    ? 'bg-emerald-500/20 text-emerald-300'
                    : 'text-slate-400 hover:bg-slate-800 hover:text-slate-200'
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>
        </div>

        {loadingRank ? (
          <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-400">
            <Loader2 className="h-5 w-5 animate-spin text-emerald-400" />
            <span>Calculando parâmetros reais dos ativos...</span>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-[11px] uppercase tracking-wider text-slate-400">
                  <th className="py-2.5 pr-3">#</th>
                  <th className="py-2.5 pr-3">Ativo</th>
                  <th className="py-2.5 pr-3">Classe</th>
                  <th className="py-2.5 pr-3">Cotação</th>
                  <th className="py-2.5 pr-3">DY 12M</th>
                  <th className="py-2.5 pr-3">Ret. 12M</th>
                  <th className="py-2.5 pr-3">P/L</th>
                  <th className="py-2.5 pr-3">Score</th>
                  <th className="py-2.5 text-right">Veredito</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {ranking.map((item, idx) => {
                  const st = getVerdictStyles(item.verdict_color)
                  return (
                    <tr
                      key={item.ticker}
                      onClick={() => onSelectTicker(item.ticker)}
                      className="cursor-pointer transition hover:bg-slate-800/50"
                    >
                      <td className="py-3 pr-3 font-mono font-bold text-slate-500">
                        {idx + 1}
                      </td>
                      <td className="py-3 pr-3">
                        <div className="flex items-center gap-2">
                          <span className="font-mono font-bold text-white">
                            {item.display_ticker}
                          </span>
                          <span className="max-w-[170px] truncate text-slate-400">
                            {item.company_name}
                          </span>
                        </div>
                      </td>
                      <td className="py-3 pr-3">
                        <span className="rounded-md border border-slate-700 bg-slate-800/70 px-2 py-0.5 text-[10px] font-semibold text-slate-300">
                          {item.asset_class}
                        </span>
                      </td>
                      <td className="py-3 pr-3 font-mono text-slate-200">
                        {formatCurrency(item.price, item.currency)}
                      </td>
                      <td className="py-3 pr-3 font-mono text-emerald-300">
                        {formatPct(item.dividend_yield_pct)}
                      </td>
                      <td
                        className={`py-3 pr-3 font-mono ${
                          (item.return_12m_pct || 0) >= 0 ? 'text-sky-300' : 'text-rose-300'
                        }`}
                      >
                        {formatPct(item.return_12m_pct, true)}
                      </td>
                      <td className="py-3 pr-3 font-mono text-slate-300">
                        {formatMultiple(item.pe_ratio)}
                      </td>
                      <td className="py-3 pr-3 font-mono font-bold text-white">
                        {item.overall_score}/100
                      </td>
                      <td className="py-3 text-right">
                        <span
                          className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${st.badge}`}
                        >
                          {item.verdict}
                          <ArrowUpRight className="h-3 w-3" />
                        </span>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Side-by-side Comparator */}
      <div className="rounded-2xl border border-slate-800/80 bg-slate-900/70 p-5">
        <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="flex items-center gap-2 text-sm font-bold text-white">
              <Scale className="h-4 w-4 text-sky-400" />
              <span>Comparador Lado a Lado (Qualquer Classe)</span>
            </div>
            <p className="text-xs text-slate-400">
              Compare até 4 ativos (ex.: FIIs, BDRs, ações B3 ou internacionais) separados por vírgula.
            </p>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault()
              runCompare(compareInput)
            }}
            className="flex items-center gap-2"
          >
            <input
              type="text"
              value={compareInput}
              onChange={(e) => setCompareInput(e.target.value)}
              placeholder="Ex: MXRF11, HGLG11, XPML11"
              className="w-64 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={loadingCompare}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 px-3.5 py-2 text-xs font-bold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
            >
              {loadingCompare ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <BarChart3 className="h-3.5 w-3.5" />
              )}
              Comparar
            </button>
          </form>
        </div>

        <div className="mb-4 flex flex-wrap gap-1.5">
          {COMPARE_PRESETS.map((preset) => (
            <button
              key={preset.label}
              type="button"
              onClick={() => {
                setCompareInput(preset.tickers)
                runCompare(preset.tickers)
              }}
              className="rounded-lg border border-slate-800 bg-slate-950/60 px-2.5 py-1 text-[11px] font-medium text-slate-300 transition hover:border-emerald-500/40 hover:text-emerald-300"
            >
              {preset.label}
            </button>
          ))}
        </div>

        {compareItems.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[600px] text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2.5 pr-4">Parâmetro Real</th>
                  {compareItems.map((d) => (
                    <th key={d.ticker} className="py-2.5 px-3">
                      <button
                        type="button"
                        onClick={() => onSelectTicker(d.ticker)}
                        className="font-mono text-sm font-bold text-white hover:text-emerald-400"
                      >
                        {d.display_ticker}
                      </button>
                      <div className="text-[11px] font-normal text-slate-400">
                        {d.scoring.verdict}
                      </div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {compareMetrics.map((m) => {
                  const bestTicker = getBestTicker(m)
                  return (
                    <tr key={m.label} className="hover:bg-slate-800/30">
                      <td className="py-3 pr-4 font-medium text-slate-300">
                        {m.label}
                      </td>
                      {compareItems.map((d) => {
                        const val = m.getValue(d)
                        const isBest = bestTicker === d.ticker
                        return (
                          <td
                            key={`${m.label}-${d.ticker}`}
                            className={`py-3 px-3 font-mono ${
                              isBest ? 'font-bold text-emerald-300' : 'text-slate-200'
                            }`}
                          >
                            {m.format(val, d)}
                            {isBest && (
                              <span className="ml-1.5 rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-sans text-emerald-300">
                                Melhor
                              </span>
                            )}
                          </td>
                        )
                      })}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
