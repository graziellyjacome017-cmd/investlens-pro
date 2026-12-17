import { useEffect, useState } from 'react'
import {
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  Compass,
  Loader2,
  Search,
} from 'lucide-react'
import { formatCompactNumber, formatCurrency, formatPct } from '../utils/formatters'

const EXPLORER_CATS = [
  { id: 'all', label: 'Todos B3' },
  { id: 'stocks', label: 'Ações' },
  { id: 'fiis', label: 'FIIs & Fiagros' },
  { id: 'bdrs', label: 'BDRs Internacionais' },
  { id: 'etfs', label: 'ETFs' },
]

export default function MarketExplorer({ onSelectTicker }) {
  const [category, setCategory] = useState('all')
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState('volume')
  const [page, setPage] = useState(1)
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    const timer = setTimeout(async () => {
      setLoading(true)
      try {
        const params = new URLSearchParams({
          category,
          search: search.trim(),
          sort,
          page: String(page),
          page_size: '36',
        })
        const res = await fetch(`/api/explorer?${params.toString()}`)
        if (res.ok) {
          const json = await res.json()
          if (!cancelled) setData(json)
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }, 150)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [category, search, sort, page])

  const counts = data?.catalog_counts || {}

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
        <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="flex items-center gap-2 text-sm font-extrabold text-white">
              <Compass className="h-4 w-4 text-emerald-400" />
              <span>
                Catálogo Universal — {counts.all || '2.000+'} Ativos Listados (Todas as Ações, FIIs, Fiagros, BDRs & ETFs)
              </span>
            </div>
            <p className="text-xs text-slate-400">
              Explore 100% da bolsa brasileira sem restrições (e use a barra superior Ctrl+K para qualquer ativo nos EUA/Europa/Ásia). Clique em qualquer card para abrir a análise completa + balanços.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value)
                  setPage(1)
                }}
                placeholder="Filtrar por código, nome ou setor..."
                className="w-60 rounded-xl border border-slate-700 bg-slate-950 py-1.5 pl-8 pr-3 text-xs text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
              />
            </div>

            <select
              value={sort}
              onChange={(e) => {
                setSort(e.target.value)
                setPage(1)
              }}
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-200 focus:border-emerald-500 focus:outline-none"
            >
              <option value="volume">Mais Negociados (Liquidez)</option>
              <option value="change_desc">Maiores Altas do Dia</option>
              <option value="change_asc">Maiores Baixas do Dia</option>
              <option value="market_cap">Maior Valor de Mercado</option>
            </select>
          </div>
        </div>

        {/* Category Filter Tabs with Live Counts */}
        <div className="flex flex-wrap items-center gap-1.5 border-t border-slate-800 pt-3">
          {EXPLORER_CATS.map((c) => {
            const cnt = counts[c.id]
            return (
              <button
                key={c.id}
                type="button"
                onClick={() => {
                  setCategory(c.id)
                  setPage(1)
                }}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                  category === c.id
                    ? 'bg-emerald-500 text-slate-950'
                    : 'bg-slate-950/70 text-slate-300 hover:bg-slate-800'
                }`}
              >
                <span>{c.label}</span>
                {cnt !== undefined && (
                  <span
                    className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] ${
                      category === c.id
                        ? 'bg-slate-950/20 text-slate-950'
                        : 'bg-slate-800 text-slate-400'
                    }`}
                  >
                    {cnt}
                  </span>
                )}
              </button>
            )
          })}
        </div>
      </div>

      {/* Results Grid */}
      {loading ? (
        <div className="flex items-center justify-center gap-2 rounded-2xl border border-slate-800 bg-slate-900/50 py-16 text-sm text-slate-400">
          <Loader2 className="h-5 w-5 animate-spin text-emerald-400" />
          <span>Carregando catálogo completo de ativos...</span>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {(data?.items || []).map((item) => {
              const isPos = (item.change_pct || 0) >= 0
              return (
                <button
                  key={item.symbol}
                  type="button"
                  onClick={() => onSelectTicker(item.symbol)}
                  className="group flex flex-col justify-between rounded-2xl border border-slate-800/80 bg-slate-900/75 p-4 text-left transition hover:border-emerald-500/50 hover:bg-slate-900"
                >
                  <div>
                    <div className="mb-2 flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        {item.logo ? (
                          <img
                            src={item.logo}
                            alt={item.display_symbol}
                            className="h-8 w-8 rounded-lg bg-slate-800 object-contain p-0.5"
                            onError={(e) => {
                              e.currentTarget.style.display = 'none'
                            }}
                          />
                        ) : (
                          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-800 font-mono text-[10px] font-bold text-emerald-400">
                            {item.display_symbol.slice(0, 3)}
                          </div>
                        )}
                        <div>
                          <div className="flex items-center gap-1.5">
                            <span className="font-mono text-sm font-extrabold text-white group-hover:text-emerald-400">
                              {item.display_symbol}
                            </span>
                            <ArrowUpRight className="h-3.5 w-3.5 text-slate-600 transition group-hover:text-emerald-400" />
                          </div>
                          <span className="text-[10px] font-semibold text-violet-300">
                            {item.asset_class}
                          </span>
                        </div>
                      </div>

                      <div className="text-right font-mono">
                        <div className="text-sm font-extrabold text-white">
                          {formatCurrency(item.price, 'BRL')}
                        </div>
                        <div
                          className={`text-[11px] font-bold ${
                            isPos ? 'text-emerald-400' : 'text-rose-400'
                          }`}
                        >
                          {formatPct(item.change_pct, true)}
                        </div>
                      </div>
                    </div>

                    <p className="line-clamp-1 text-xs font-medium text-slate-300">
                      {item.name}
                    </p>
                  </div>

                  <div className="mt-3 flex items-center justify-between border-t border-slate-800/80 pt-2 text-[10px] text-slate-500">
                    <span className="truncate pr-2">
                      {item.subsector || item.sector || 'Mercado B3'}
                    </span>
                    <span className="shrink-0 font-mono">
                      Vol: {formatCompactNumber(item.volume, '')}
                    </span>
                  </div>
                </button>
              )
            })}
          </div>

          {/* Pagination */}
          {data && data.total_pages > 1 && (
            <div className="flex items-center justify-between rounded-2xl border border-slate-800/80 bg-slate-900/70 px-5 py-3 text-xs">
              <span className="text-slate-400">
                Mostrando página <strong className="text-white">{data.page}</strong> de{' '}
                <strong className="text-white">{data.total_pages}</strong> ({data.total} ativos encontrados)
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 font-semibold text-slate-200 hover:bg-slate-700 disabled:opacity-40"
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                  Anterior
                </button>
                <button
                  type="button"
                  disabled={page >= data.total_pages}
                  onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 font-semibold text-slate-200 hover:bg-slate-700 disabled:opacity-40"
                >
                  Próxima
                  <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
