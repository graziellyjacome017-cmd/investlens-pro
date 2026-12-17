import { useEffect, useRef, useState } from 'react'
import { Loader2, Search, X } from 'lucide-react'
import { formatCurrency, formatPct } from '../utils/formatters'

const CLASS_BADGE = {
  'Ação B3': 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  FII: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
  Fiagro: 'bg-lime-500/15 text-lime-300 border-lime-500/30',
  'FI-Infra': 'bg-teal-500/15 text-teal-300 border-teal-500/30',
  BDR: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  ETF: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  'ETF Global': 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  Cripto: 'bg-orange-500/15 text-orange-300 border-orange-500/30',
  Internacional: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
}

export default function GlobalSearch({ onSelectSymbol }) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(false)
  const [open, setOpen] = useState(false)
  const [highlightIdx, setHighlightIdx] = useState(-1)

  const containerRef = useRef(null)
  const inputRef = useRef(null)

  useEffect(() => {
    function handleKeyGlobal(e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        inputRef.current?.focus()
      }
    }
    window.addEventListener('keydown', handleKeyGlobal)
    return () => window.removeEventListener('keydown', handleKeyGlobal)
  }, [])

  useEffect(() => {
    function handleClickOutside(e) {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  useEffect(() => {
    const trimmed = query.trim()
    if (!trimmed) {
      setResults([])
      setOpen(false)
      return
    }
    const timer = setTimeout(async () => {
      setLoading(true)
      try {
        const res = await fetch(`/api/search?q=${encodeURIComponent(trimmed)}&limit=16`)
        if (res.ok) {
          const data = await res.json()
          setResults(data.items || [])
          setOpen(true)
          setHighlightIdx(-1)
        }
      } finally {
        setLoading(false)
      }
    }, 180)
    return () => clearTimeout(timer)
  }, [query])

  function choose(symbol) {
    setOpen(false)
    setQuery('')
    onSelectSymbol(symbol)
  }

  function handleSubmit(e) {
    e.preventDefault()
    if (highlightIdx >= 0 && results[highlightIdx]) {
      choose(results[highlightIdx].symbol)
      return
    }
    if (results.length > 0 && open) {
      choose(results[0].symbol)
      return
    }
    if (query.trim()) {
      choose(query.trim().toUpperCase())
    }
  }

  function handleKeyDown(e) {
    if (!open || results.length === 0) return
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setHighlightIdx((prev) => (prev + 1) % results.length)
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setHighlightIdx((prev) => (prev <= 0 ? results.length - 1 : prev - 1))
    } else if (e.key === 'Escape') {
      setOpen(false)
    }
  }

  return (
    <div ref={containerRef} className="relative w-full max-w-xl">
      <form onSubmit={handleSubmit} className="flex items-center gap-2">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onFocus={() => results.length > 0 && setOpen(true)}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Pesquisar 2.000+ ativos B3 e Global: qualquer Ação, FII, Fiagro, BDR, ETF, EUA..."
            className="w-full rounded-xl border border-slate-700/80 bg-slate-900/90 py-2.5 pl-10 pr-16 text-xs text-white placeholder-slate-400 shadow-inner transition focus:border-emerald-500 focus:outline-none"
          />
          <div className="absolute right-2.5 top-1/2 flex -translate-y-1/2 items-center gap-1.5">
            {loading && <Loader2 className="h-3.5 w-3.5 animate-spin text-emerald-400" />}
            {query && !loading && (
              <button
                type="button"
                onClick={() => {
                  setQuery('')
                  setResults([])
                  setOpen(false)
                }}
                className="rounded p-0.5 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
            <kbd className="hidden rounded border border-slate-700 bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-slate-400 sm:inline">
              Ctrl+K
            </kbd>
          </div>
        </div>
        <button
          type="submit"
          className="shrink-0 rounded-xl bg-emerald-500 px-4 py-2.5 text-xs font-bold text-slate-950 shadow-lg shadow-emerald-500/15 transition hover:bg-emerald-400"
        >
          Analisar
        </button>
      </form>

      {/* Autocomplete Dropdown */}
      {open && (
        <div className="absolute left-0 right-0 top-full z-50 mt-2 overflow-hidden rounded-2xl border border-slate-700/90 bg-slate-900/95 shadow-2xl backdrop-blur-xl">
          {results.length === 0 ? (
            <div className="px-4 py-4 text-center text-xs text-slate-400">
              {loading
                ? 'Vasculhando catálogo completo da B3 e bolsas mundiais...'
                : `Nenhum resultado direto para "${query}". Pressione Enter para tentar o código exato.`}
            </div>
          ) : (
            <ul className="max-h-96 divide-y divide-slate-800/80 overflow-y-auto">
              {results.map((item, idx) => {
                const badgeCls =
                  CLASS_BADGE[item.asset_class] ||
                  'bg-slate-800 text-slate-300 border-slate-700'
                return (
                  <li key={item.symbol}>
                    <button
                      type="button"
                      onClick={() => choose(item.symbol)}
                      className={`flex w-full items-center justify-between gap-3 px-4 py-2.5 text-left transition ${
                        idx === highlightIdx
                          ? 'bg-emerald-500/15'
                          : 'hover:bg-slate-800/80'
                      }`}
                    >
                      <div className="flex min-w-0 flex-1 items-center gap-3">
                        {item.logo ? (
                          <img
                            src={item.logo}
                            alt={item.display_symbol}
                            className="h-7 w-7 shrink-0 rounded-lg bg-slate-800 object-contain p-0.5"
                            onError={(e) => {
                              e.currentTarget.style.display = 'none'
                            }}
                          />
                        ) : (
                          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-slate-800 font-mono text-[10px] font-bold text-emerald-400">
                            {item.display_symbol.slice(0, 3)}
                          </div>
                        )}
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-mono text-xs font-extrabold text-white">
                              {item.display_symbol}
                            </span>
                            <span
                              className={`rounded-md border px-1.5 py-0.5 text-[10px] font-semibold ${badgeCls}`}
                            >
                              {item.asset_class}
                            </span>
                            <span className="truncate text-[10px] text-slate-500">
                              {item.exchange}
                              {item.subsector ? ` • ${item.subsector}` : ''}
                            </span>
                          </div>
                          <p className="truncate text-xs text-slate-300">{item.name}</p>
                        </div>
                      </div>

                      <div className="shrink-0 text-right font-mono">
                        {item.price !== null && item.price !== undefined ? (
                          <>
                            <div className="text-xs font-bold text-white">
                              {formatCurrency(item.price, item.currency || 'BRL')}
                            </div>
                            {item.change_pct !== null && item.change_pct !== undefined && (
                              <div
                                className={`text-[10px] font-semibold ${
                                  item.change_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'
                                }`}
                              >
                                {formatPct(item.change_pct, true)}
                              </div>
                            )}
                          </>
                        ) : (
                          <span className="text-[11px] text-slate-500">{item.symbol}</span>
                        )}
                      </div>
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
