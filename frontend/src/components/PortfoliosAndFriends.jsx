import { useEffect, useState } from 'react'
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'
import {
  Calculator,
  Coins,
  Crown,
  Loader2,
  Plus,
  Trash2,
  TrendingDown,
  TrendingUp,
  Users,
  Wallet,
} from 'lucide-react'
import { formatCurrency, formatPct, getVerdictStyles } from '../utils/formatters'

const PIE_COLORS = ['#10b981', '#38bdf8', '#8b5cf6', '#f59e0b', '#f43f5e', '#14b8a6']

const AVATAR_STYLES = {
  emerald: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
  sky: 'bg-sky-500/20 text-sky-300 border-sky-500/40',
  violet: 'bg-violet-500/20 text-violet-300 border-violet-500/40',
  amber: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  rose: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
}

export default function PortfoliosAndFriends({ onSelectTicker }) {
  const [leaderboard, setLeaderboard] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [detail, setDetail] = useState(null)
  const [loadingList, setLoadingList] = useState(true)
  const [loadingDetail, setLoadingDetail] = useState(false)

  // New Portfolio form
  const [showNewPortfolio, setShowNewPortfolio] = useState(false)
  const [newName, setNewName] = useState('')
  const [newOwner, setNewOwner] = useState('')
  const [newColor, setNewColor] = useState('sky')
  const [creatingPortfolio, setCreatingPortfolio] = useState(false)

  // Add Holding form
  const [tickerInput, setTickerInput] = useState('')
  const [tickerSuggestions, setTickerSuggestions] = useState([])
  const [qtyInput, setQtyInput] = useState('')
  const [avgPriceInput, setAvgPriceInput] = useState('')
  const [upsertMode, setUpsertMode] = useState('add')
  const [savingHolding, setSavingHolding] = useState(false)
  const [holdingError, setHoldingError] = useState('')

  // Smart contribution simulator
  const [aporteAmount, setAporteAmount] = useState(2000)

  async function loadOverview(preferId = null) {
    setLoadingList(true)
    try {
      const res = await fetch('/api/portfolios')
      if (res.ok) {
        const data = await res.json()
        const lb = data.leaderboard || []
        setLeaderboard(lb)
        const targetId =
          preferId ||
          selectedId ||
          lb.find((p) => p.is_primary)?.id ||
          lb[0]?.id ||
          data.portfolios?.[0]?.id
        if (targetId) {
          setSelectedId(targetId)
        }
      }
    } finally {
      setLoadingList(false)
    }
  }

  async function loadPortfolioDetail(pid) {
    if (!pid) return
    setLoadingDetail(true)
    try {
      const res = await fetch(`/api/portfolios/${pid}`)
      if (res.ok) {
        const data = await res.json()
        setDetail(data)
      }
    } finally {
      setLoadingDetail(false)
    }
  }

  useEffect(() => {
    loadOverview()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (selectedId) {
      loadPortfolioDetail(selectedId)
    }
  }, [selectedId])

  // Live ticker autocomplete inside holding form
  useEffect(() => {
    const q = tickerInput.trim()
    if (q.length < 2) {
      setTickerSuggestions([])
      return
    }
    const timer = setTimeout(async () => {
      try {
        const res = await fetch(`/api/search?q=${encodeURIComponent(q)}&limit=6`)
        if (res.ok) {
          const d = await res.json()
          setTickerSuggestions(d.items || [])
        }
      } catch {
        setTickerSuggestions([])
      }
    }, 220)
    return () => clearTimeout(timer)
  }, [tickerInput])

  async function handleCreatePortfolio(e) {
    e.preventDefault()
    if (!newName.trim() || !newOwner.trim()) return
    setCreatingPortfolio(true)
    try {
      const res = await fetch('/api/portfolios', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: newName.trim(),
          owner_name: newOwner.trim(),
          is_primary: false,
          avatar_color: newColor,
        }),
      })
      if (res.ok) {
        const d = await res.json()
        setNewName('')
        setNewOwner('')
        setShowNewPortfolio(false)
        await loadOverview(d.portfolio.id)
      }
    } finally {
      setCreatingPortfolio(false)
    }
  }

  async function handleDeletePortfolio(pid) {
    if (leaderboard.length <= 1) return
    await fetch(`/api/portfolios/${pid}`, { method: 'DELETE' })
    const remaining = leaderboard.filter((p) => p.id !== pid)
    const nextId = remaining[0]?.id || null
    setSelectedId(nextId)
    await loadOverview(nextId)
  }

  async function handleSaveHolding(e) {
    e.preventDefault()
    if (!selectedId || !tickerInput.trim()) return
    const qty = Number(String(qtyInput).replace(',', '.'))
    const avg = Number(String(avgPriceInput).replace(',', '.'))
    if (!qty || qty <= 0 || !avg || avg <= 0) {
      setHoldingError('Informe quantidade e preço médio válidos (> 0).')
      return
    }
    setSavingHolding(true)
    setHoldingError('')
    try {
      const res = await fetch(`/api/portfolios/${selectedId}/holdings`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ticker: tickerInput.trim().toUpperCase(),
          quantity: qty,
          avg_price: avg,
          mode: upsertMode,
        }),
      })
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        throw new Error(err.detail || 'Não foi possível salvar o ativo.')
      }
      const updated = await res.json()
      setDetail(updated)
      setTickerInput('')
      setQtyInput('')
      setAvgPriceInput('')
      setTickerSuggestions([])
      await loadOverview(selectedId)
    } catch (err) {
      setHoldingError(err.message)
    } finally {
      setSavingHolding(false)
    }
  }

  async function handleRemoveHolding(holdingId) {
    if (!selectedId) return
    const res = await fetch(`/api/portfolios/${selectedId}/holdings/${holdingId}`, {
      method: 'DELETE',
    })
    if (res.ok) {
      const updated = await res.json()
      setDetail(updated)
      await loadOverview(selectedId)
    }
  }

  const s = detail?.summary

  return (
    <div className="space-y-6">
      {/* 1. ARENA / LEADERBOARD DE CARTEIRAS (EU VS AMIGOS) */}
      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-sm font-extrabold text-white">
              <Users className="h-4 w-4 text-emerald-400" />
              <span>Arena de Carteiras — Minha Carteira vs Amigos</span>
            </div>
            <p className="text-xs text-slate-400">
              Compare rentabilidade real, Yield on Cost (dividendos sobre preço pago), renda mensal e qualidade fundamentalista. Clique em qualquer carteira para gerenciá-la.
            </p>
          </div>

          <button
            type="button"
            onClick={() => setShowNewPortfolio((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 px-3.5 py-2 text-xs font-bold text-slate-950 shadow-lg shadow-emerald-500/15 transition hover:bg-emerald-400"
          >
            <Plus className="h-4 w-4" />
            Nova Carteira / Amigo
          </button>
        </div>

        {/* Create Portfolio Form */}
        {showNewPortfolio && (
          <form
            onSubmit={handleCreatePortfolio}
            className="mb-4 grid grid-cols-1 gap-3 rounded-xl border border-emerald-500/30 bg-slate-950/80 p-4 sm:grid-cols-4"
          >
            <input
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Nome da Carteira (ex: Carteira do Pedro)"
              className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
              required
            />
            <input
              type="text"
              value={newOwner}
              onChange={(e) => setNewOwner(e.target.value)}
              placeholder="Dono (ex: Pedro / Você)"
              className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
              required
            />
            <select
              value={newColor}
              onChange={(e) => setNewColor(e.target.value)}
              className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white focus:border-emerald-500 focus:outline-none"
            >
              <option value="emerald">Cor: Esmeralda</option>
              <option value="sky">Cor: Azul</option>
              <option value="violet">Cor: Violeta</option>
              <option value="amber">Cor: Ouro</option>
              <option value="rose">Cor: Coral</option>
            </select>
            <button
              type="submit"
              disabled={creatingPortfolio}
              className="rounded-xl bg-emerald-500 px-4 py-2 text-xs font-bold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
            >
              {creatingPortfolio ? 'Criando...' : 'Criar Carteira'}
            </button>
          </form>
        )}

        {loadingList ? (
          <div className="flex items-center justify-center gap-2 py-8 text-xs text-slate-400">
            <Loader2 className="h-4 w-4 animate-spin text-emerald-400" />
            <span>Atualizando ranking das carteiras em tempo real...</span>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[780px] text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-[11px] uppercase tracking-wider text-slate-400">
                  <th className="py-2.5 pr-3">Pos.</th>
                  <th className="py-2.5 pr-3">Carteira / Investidor</th>
                  <th className="py-2.5 pr-3">Patrimônio (R$)</th>
                  <th className="py-2.5 pr-3">Rentabilidade</th>
                  <th className="py-2.5 pr-3">Yield on Cost</th>
                  <th className="py-2.5 pr-3">Renda / Mês</th>
                  <th className="py-2.5 pr-3">Qualidade</th>
                  <th className="py-2.5 pr-3">Destaque</th>
                  <th className="py-2.5 text-right">Ação</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {leaderboard.map((p, idx) => {
                  const active = p.id === selectedId
                  const avCls = AVATAR_STYLES[p.avatar_color] || AVATAR_STYLES.sky
                  const isPos = p.total_profit_pct >= 0
                  return (
                    <tr
                      key={p.id}
                      onClick={() => setSelectedId(p.id)}
                      className={`cursor-pointer transition ${
                        active ? 'bg-emerald-500/10' : 'hover:bg-slate-800/50'
                      }`}
                    >
                      <td className="py-3 pr-3 font-mono font-bold">
                        {idx === 0 ? (
                          <span className="inline-flex items-center gap-1 text-amber-400">
                            <Crown className="h-4 w-4" /> 1º
                          </span>
                        ) : (
                          <span className="text-slate-400">{idx + 1}º</span>
                        )}
                      </td>
                      <td className="py-3 pr-3">
                        <div className="flex items-center gap-2.5">
                          <span
                            className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full border font-bold ${avCls}`}
                          >
                            {p.owner_name.slice(0, 1).toUpperCase()}
                          </span>
                          <div>
                            <div className="font-bold text-white">{p.name}</div>
                            <div className="text-[11px] text-slate-400">
                              {p.owner_name} • {p.assets_count} ativos
                            </div>
                          </div>
                        </div>
                      </td>
                      <td className="py-3 pr-3 font-mono font-bold text-white">
                        {formatCurrency(p.total_current_brl, 'BRL')}
                      </td>
                      <td
                        className={`py-3 pr-3 font-mono font-bold ${
                          isPos ? 'text-emerald-400' : 'text-rose-400'
                        }`}
                      >
                        {formatPct(p.total_profit_pct, true)}
                        <div className="text-[10px] font-normal text-slate-400">
                          {formatCurrency(p.total_profit_brl, 'BRL')}
                        </div>
                      </td>
                      <td className="py-3 pr-3 font-mono font-bold text-sky-300">
                        {formatPct(p.portfolio_yoc_pct)} a.a.
                      </td>
                      <td className="py-3 pr-3 font-mono text-emerald-300">
                        {formatCurrency(p.monthly_dividends_brl, 'BRL')}
                      </td>
                      <td className="py-3 pr-3 font-mono font-bold text-white">
                        {p.quality_score}/100
                      </td>
                      <td className="py-3 pr-3 font-mono text-[11px] text-slate-300">
                        {p.best_asset}
                      </td>
                      <td
                        className="py-3 text-right"
                        onClick={(e) => e.stopPropagation()}
                      >
                        {leaderboard.length > 1 && (
                          <button
                            type="button"
                            onClick={() => handleDeletePortfolio(p.id)}
                            title="Excluir carteira"
                            className="rounded-lg p-1.5 text-slate-500 transition hover:bg-rose-500/15 hover:text-rose-300"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* 2. PAINEL DETALHADO DA CARTEIRA SELECIONADA */}
      {loadingDetail ? (
        <div className="flex items-center justify-center gap-2 rounded-2xl border border-slate-800 bg-slate-900/50 py-16 text-sm text-slate-300">
          <Loader2 className="h-6 w-6 animate-spin text-emerald-400" />
          <span>Calculando patrimônio, Yield on Cost e parâmetros reais da carteira...</span>
        </div>
      ) : (
        detail &&
        s && (
          <div className="space-y-6">
            {/* Active Portfolio Banner + Switcher Pills */}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                {leaderboard.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => setSelectedId(p.id)}
                    className={`rounded-xl px-3.5 py-1.5 text-xs font-bold transition ${
                      p.id === selectedId
                        ? 'bg-emerald-500 text-slate-950'
                        : 'border border-slate-800 bg-slate-900 text-slate-300 hover:bg-slate-800'
                    }`}
                  >
                    {p.name} ({p.owner_name})
                  </button>
                ))}
              </div>
              <span className="font-mono text-[11px] text-slate-400">
                Câmbio US$/R$ ao vivo: <strong className="text-slate-200">R$ {detail.usd_brl_rate.toFixed(2)}</strong>
              </span>
            </div>

            {/* 4 KPI Cards */}
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
                <div className="flex items-center justify-between text-xs text-slate-400">
                  <span>Patrimônio Atual</span>
                  <Wallet className="h-4 w-4 text-emerald-400" />
                </div>
                <div className="my-2 font-mono text-2xl font-extrabold text-white">
                  {formatCurrency(s.total_current_brl, 'BRL')}
                </div>
                <div className="text-[11px] text-slate-400">
                  Custo investido: <span className="font-mono text-slate-200">{formatCurrency(s.total_invested_brl, 'BRL')}</span>
                </div>
              </div>

              <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
                <div className="flex items-center justify-between text-xs text-slate-400">
                  <span>Lucro / Rentabilidade</span>
                  {s.total_profit_brl >= 0 ? (
                    <TrendingUp className="h-4 w-4 text-emerald-400" />
                  ) : (
                    <TrendingDown className="h-4 w-4 text-rose-400" />
                  )}
                </div>
                <div
                  className={`my-2 font-mono text-2xl font-extrabold ${
                    s.total_profit_brl >= 0 ? 'text-emerald-400' : 'text-rose-400'
                  }`}
                >
                  {formatPct(s.total_profit_pct, true)}
                </div>
                <div className="font-mono text-[11px] text-slate-300">
                  Resultado: {formatCurrency(s.total_profit_brl, 'BRL')}
                </div>
              </div>

              <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
                <div className="flex items-center justify-between text-xs text-slate-400">
                  <span>Renda Passiva & YoC</span>
                  <Coins className="h-4 w-4 text-sky-400" />
                </div>
                <div className="my-2 font-mono text-2xl font-extrabold text-sky-300">
                  {formatCurrency(s.monthly_dividends_brl, 'BRL')}
                  <span className="text-xs font-normal text-slate-400">/mês</span>
                </div>
                <div className="text-[11px] text-slate-400">
                  Yield on Cost: <strong className="font-mono text-emerald-300">{formatPct(s.portfolio_yoc_pct)}</strong> • DY Atual: {formatPct(s.portfolio_dy_pct)}
                </div>
              </div>

              <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
                <div className="flex items-center justify-between text-xs text-slate-400">
                  <span>Nota Fundamentalista</span>
                  <Crown className="h-4 w-4 text-amber-400" />
                </div>
                <div className="my-2 font-mono text-2xl font-extrabold text-white">
                  {s.quality_score}
                  <span className="text-sm font-normal text-slate-400">/100</span>
                </div>
                <div className="text-[11px] text-slate-400">
                  {s.assets_count} ativos em {s.classes_count} classes diferentes
                </div>
              </div>
            </div>

            {/* Allocation Chart + Smart New Contribution Calculator */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              {/* Allocation Donut */}
              <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
                <h4 className="mb-1 text-sm font-bold text-white">
                  Divisão Patrimonial por Classe de Ativo
                </h4>
                <p className="mb-4 text-xs text-slate-400">
                  Equilíbrio entre Ações B3, FIIs, BDRs, Internacional e ETFs
                </p>

                {detail.allocation_by_class.length > 0 ? (
                  <div className="flex flex-col items-center gap-4 sm:flex-row">
                    <div className="h-48 w-48 shrink-0">
                      <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                          <Pie
                            data={detail.allocation_by_class}
                            dataKey="value_brl"
                            nameKey="name"
                            innerRadius={48}
                            outerRadius={76}
                            paddingAngle={3}
                          >
                            {detail.allocation_by_class.map((_, idx) => (
                              <Cell
                                key={`cell-${idx}`}
                                fill={PIE_COLORS[idx % PIE_COLORS.length]}
                              />
                            ))}
                          </Pie>
                          <Tooltip
                            formatter={(val) => formatCurrency(val, 'BRL')}
                            contentStyle={{
                              backgroundColor: '#0f172a',
                              borderColor: '#334155',
                              borderRadius: '0.75rem',
                              fontSize: '12px',
                            }}
                          />
                        </PieChart>
                      </ResponsiveContainer>
                    </div>

                    <div className="w-full flex-1 space-y-2">
                      {detail.allocation_by_class.map((cls, idx) => (
                        <div
                          key={cls.name}
                          className="flex items-center justify-between rounded-xl bg-slate-950/60 px-3 py-2 text-xs"
                        >
                          <div className="flex items-center gap-2">
                            <span
                              className="h-2.5 w-2.5 rounded-full"
                              style={{ backgroundColor: PIE_COLORS[idx % PIE_COLORS.length] }}
                            />
                            <span className="font-medium text-slate-200">{cls.name}</span>
                          </div>
                          <div className="font-mono">
                            <span className="font-bold text-white">{cls.pct.toFixed(1)}%</span>
                            <span className="ml-2 text-slate-400">
                              ({formatCurrency(cls.value_brl, 'BRL')})
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : (
                  <div className="py-12 text-center text-xs text-slate-500">
                    Carteira vazia. Adicione ativos abaixo para visualizar a alocação.
                  </div>
                )}
              </div>

              {/* Smart Contribution Simulator */}
              <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2 text-sm font-bold text-white">
                      <Calculator className="h-4 w-4 text-emerald-400" />
                      <span>Onde Aportar Hoje? (Rebalanceamento Inteligente)</span>
                    </div>
                    <p className="text-xs text-slate-400">
                      Prioriza os ativos da carteira com maior Score, menor peso atual e desconto frente a Graham/Bazin.
                    </p>
                  </div>
                </div>

                <div className="mb-4 flex items-center gap-3">
                  <label className="text-xs font-semibold text-slate-300">
                    Valor do Novo Aporte (R$):
                  </label>
                  <input
                    type="number"
                    min="100"
                    step="100"
                    value={aporteAmount}
                    onChange={(e) => setAporteAmount(Math.max(0, Number(e.target.value)))}
                    className="w-36 rounded-xl border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-xs font-bold text-emerald-300 focus:border-emerald-500 focus:outline-none"
                  />
                </div>

                {detail.smart_aporte_plan?.length > 0 ? (
                  <div className="space-y-2.5">
                    {detail.smart_aporte_plan.map((item) => {
                      const allocBrl = (aporteAmount * item.share_pct) / 100
                      const unitBrl = item.current_price * item.fx_applied
                      const estUnits = unitBrl > 0 ? Math.floor(allocBrl / unitBrl) : 0
                      return (
                        <div
                          key={item.ticker}
                          className="flex items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-950/65 px-3.5 py-2.5 text-xs"
                        >
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="font-mono font-extrabold text-white">
                                {item.display_ticker}
                              </span>
                              <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[10px] text-emerald-300">
                                {item.share_pct}% do aporte
                              </span>
                            </div>
                            <div className="mt-0.5 text-[11px] text-slate-400">
                              {item.reason}
                            </div>
                          </div>
                          <div className="text-right font-mono">
                            <div className="font-bold text-emerald-300">
                              {formatCurrency(allocBrl, 'BRL')}
                            </div>
                            <div className="text-[11px] text-slate-400">
                              ~{estUnits} {item.asset_class === 'FII' ? 'cotas' : 'unid.'}
                            </div>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                ) : (
                  <div className="py-8 text-center text-xs text-slate-500">
                    Adicione ativos com bons fundamentos na carteira para gerar sugestões de aporte.
                  </div>
                )}
              </div>
            </div>

            {/* Add / Update Position Form */}
            <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
              <h4 className="mb-3 text-sm font-bold text-white">
                Adicionar ou Atualizar Ativo em "{detail.portfolio.name}"
              </h4>
              <form
                onSubmit={handleSaveHolding}
                className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5"
              >
                <div className="relative">
                  <input
                    type="text"
                    value={tickerInput}
                    onChange={(e) => setTickerInput(e.target.value.toUpperCase())}
                    placeholder="Ativo (ex: BBAS3, KNRI11, AAPL)"
                    className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
                    required
                  />
                  {tickerSuggestions.length > 0 && (
                    <ul className="absolute left-0 right-0 top-full z-30 mt-1 max-h-48 divide-y divide-slate-800 overflow-y-auto rounded-xl border border-slate-700 bg-slate-900 shadow-xl">
                      {tickerSuggestions.map((sug) => (
                        <li key={sug.symbol}>
                          <button
                            type="button"
                            onClick={() => {
                              setTickerInput(sug.symbol)
                              setTickerSuggestions([])
                            }}
                            className="flex w-full items-center justify-between px-3 py-2 text-left text-xs hover:bg-slate-800"
                          >
                            <span className="font-mono font-bold text-white">
                              {sug.display_symbol}
                            </span>
                            <span className="truncate pl-2 text-[11px] text-slate-400">
                              {sug.asset_class} • {sug.name}
                            </span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <input
                  type="number"
                  step="any"
                  min="0.0001"
                  value={qtyInput}
                  onChange={(e) => setQtyInput(e.target.value)}
                  placeholder="Quantidade (ex: 100)"
                  className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
                  required
                />

                <input
                  type="number"
                  step="any"
                  min="0.01"
                  value={avgPriceInput}
                  onChange={(e) => setAvgPriceInput(e.target.value)}
                  placeholder="Preço Pago na moeda do ativo"
                  className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
                  required
                />

                <select
                  value={upsertMode}
                  onChange={(e) => setUpsertMode(e.target.value)}
                  className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-emerald-500 focus:outline-none"
                >
                  <option value="add">Somar aporte (recalcula PM)</option>
                  <option value="set">Definir posição exata</option>
                </select>

                <button
                  type="submit"
                  disabled={savingHolding}
                  className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-bold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
                >
                  {savingHolding ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Plus className="h-4 w-4" />
                  )}
                  Salvar Posição
                </button>
              </form>
              {holdingError && (
                <p className="mt-2 text-xs text-rose-400">{holdingError}</p>
              )}
            </div>

            {/* Complete Holdings Table */}
            <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
              <h4 className="mb-4 text-sm font-bold text-white">
                Ativos em "{detail.portfolio.name}" ({detail.holdings.length})
              </h4>

              <div className="overflow-x-auto">
                <table className="w-full min-w-[880px] text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 text-[11px] uppercase tracking-wider text-slate-400">
                      <th className="py-2.5 pr-3">Ativo</th>
                      <th className="py-2.5 pr-3">Qtd</th>
                      <th className="py-2.5 pr-3">PM Pago</th>
                      <th className="py-2.5 pr-3">Atual</th>
                      <th className="py-2.5 pr-3">Patrimônio (R$)</th>
                      <th className="py-2.5 pr-3">Lucro / Prej.</th>
                      <th className="py-2.5 pr-3">Peso</th>
                      <th className="py-2.5 pr-3">YoC / DY</th>
                      <th className="py-2.5 pr-3">Score</th>
                      <th className="py-2.5 text-right">Remover</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {detail.holdings.map((h) => {
                      const st = getVerdictStyles(h.verdict_color)
                      const isPos = h.profit_pct >= 0
                      return (
                        <tr key={h.id} className="transition hover:bg-slate-800/40">
                          <td className="py-3 pr-3">
                            <button
                              type="button"
                              onClick={() => onSelectTicker(h.ticker)}
                              className="text-left group"
                            >
                              <div className="flex items-center gap-2">
                                <span className="font-mono font-extrabold text-white group-hover:text-emerald-400">
                                  {h.display_ticker}
                                </span>
                                <span className="rounded border border-slate-700 bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                                  {h.asset_class}
                                </span>
                              </div>
                              <div className="max-w-[160px] truncate text-[11px] text-slate-400">
                                {h.company_name}
                              </div>
                            </button>
                          </td>
                          <td className="py-3 pr-3 font-mono text-slate-200">
                            {h.quantity}
                          </td>
                          <td className="py-3 pr-3 font-mono text-slate-300">
                            {formatCurrency(h.avg_price, h.currency)}
                          </td>
                          <td className="py-3 pr-3 font-mono font-semibold text-white">
                            {formatCurrency(h.current_price, h.currency)}
                          </td>
                          <td className="py-3 pr-3 font-mono font-bold text-white">
                            {formatCurrency(h.current_brl, 'BRL')}
                          </td>
                          <td
                            className={`py-3 pr-3 font-mono font-bold ${
                              isPos ? 'text-emerald-400' : 'text-rose-400'
                            }`}
                          >
                            {formatPct(h.profit_pct, true)}
                            <div className="text-[10px] font-normal text-slate-400">
                              {formatCurrency(h.profit_brl, 'BRL')}
                            </div>
                          </td>
                          <td className="py-3 pr-3 font-mono text-slate-300">
                            {h.weight_pct.toFixed(1)}%
                          </td>
                          <td className="py-3 pr-3 font-mono">
                            <span className="font-bold text-emerald-300">
                              {formatPct(h.yoc_pct)}
                            </span>
                            <div className="text-[10px] text-slate-500">
                              DY: {formatPct(h.dy_current_pct)}
                            </div>
                          </td>
                          <td className="py-3 pr-3">
                            <span
                              className={`inline-flex items-center rounded-full border px-2 py-0.5 font-mono text-[10px] font-bold ${st.badge}`}
                            >
                              {h.score} • {h.verdict}
                            </span>
                          </td>
                          <td className="py-3 text-right">
                            <button
                              type="button"
                              onClick={() => handleRemoveHolding(h.id)}
                              className="rounded-lg p-1.5 text-slate-500 transition hover:bg-rose-500/15 hover:text-rose-300"
                              title="Remover ativo"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )
      )}
    </div>
  )
}
