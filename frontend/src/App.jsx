import { useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Bot,
  CheckCircle2,
  Compass,
  FileSpreadsheet,
  Globe2,
  Loader2,
  Newspaper,
  Radar,
  RefreshCw,
  TrendingDown,
  TrendingUp,
  Trophy,
  Users,
} from 'lucide-react'
import DividendsAndValuation from './components/DividendsAndValuation'
import FinancialStatementsPanel from './components/FinancialStatementsPanel'
import FundamentalsGrid from './components/FundamentalsGrid'
import GlobalSearch from './components/GlobalSearch'
import InstitutionalCallCard from './components/InstitutionalCallCard'
import MacroAndExplainerPanel from './components/MacroAndExplainerPanel'
import MarketExplorer from './components/MarketExplorer'
import MastersPanel from './components/MastersPanel'
import NewsDissector from './components/NewsDissector'
import PortfoliosAndFriends from './components/PortfoliosAndFriends'
import PriceChart from './components/PriceChart'
import RankingComparator from './components/RankingComparator'
import ReportAuditorAndAI from './components/ReportAuditorAndAI'
import ScoreGauge from './components/ScoreGauge'
import { formatCurrency, formatPct } from './utils/formatters'

const ASSET_PRESETS = {
  b3: [
    { symbol: 'PETR4.SA', label: 'PETR4' },
    { symbol: 'WEGE3.SA', label: 'WEGE3' },
    { symbol: 'VALE3.SA', label: 'VALE3' },
    { symbol: 'ITUB4.SA', label: 'ITUB4' },
    { symbol: 'BBAS3.SA', label: 'BBAS3' },
    { symbol: 'PRIO3.SA', label: 'PRIO3' },
  ],
  fiis: [
    { symbol: 'MXRF11.SA', label: 'MXRF11' },
    { symbol: 'HGLG11.SA', label: 'HGLG11' },
    { symbol: 'XPML11.SA', label: 'XPML11' },
    { symbol: 'KNRI11.SA', label: 'KNRI11' },
    { symbol: 'BTLG11.SA', label: 'BTLG11' },
    { symbol: 'VISC11.SA', label: 'VISC11' },
  ],
  bdrs: [
    { symbol: 'NVDC34.SA', label: 'NVDC34' },
    { symbol: 'AAPL34.SA', label: 'AAPL34' },
    { symbol: 'MSFT34.SA', label: 'MSFT34' },
    { symbol: 'ROXO34.SA', label: 'ROXO34' },
    { symbol: 'GOGL34.SA', label: 'GOGL34' },
    { symbol: 'AMZO34.SA', label: 'AMZO34' },
  ],
  global: [
    { symbol: 'NVDA', label: 'NVDA' },
    { symbol: 'AAPL', label: 'AAPL' },
    { symbol: 'MSFT', label: 'MSFT' },
    { symbol: 'O', label: 'O (REIT)' },
    { symbol: 'MELI', label: 'MELI' },
    { symbol: 'TSM', label: 'TSM' },
  ],
  etfs: [
    { symbol: 'IVVB11.SA', label: 'IVVB11' },
    { symbol: 'BOVA11.SA', label: 'BOVA11' },
    { symbol: 'VOO', label: 'VOO' },
    { symbol: 'QQQ', label: 'QQQ' },
    { symbol: 'SCHD', label: 'SCHD' },
    { symbol: 'BTC-USD', label: 'BTC' },
  ],
}

const MARKET_GROUPS = [
  { id: 'b3', label: 'Ações B3' },
  { id: 'fiis', label: 'FIIs & Fiagros' },
  { id: 'bdrs', label: 'BDRs' },
  { id: 'global', label: 'Internacional' },
  { id: 'etfs', label: 'ETFs & Cripto' },
]

export default function App() {
  const [activeTicker, setActiveTicker] = useState('WEGE3.SA')
  const [marketGroup, setMarketGroup] = useState('b3')
  const [period, setPeriod] = useState('1y')
  const [activeTab, setActiveTab] = useState('overview')

  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [autoRefresh, setAutoRefresh] = useState(true)
  const [lastUpdated, setLastUpdated] = useState('')
  const [error, setError] = useState('')

  async function fetchAnalysis(tickerToLoad, chartPeriod, force = false, silent = false) {
    if (silent) {
      setRefreshing(true)
    } else {
      setLoading(true)
    }
    setError('')
    try {
      const res = await fetch(
        `/api/analyze/${encodeURIComponent(tickerToLoad)}?period=${chartPeriod}&force_refresh=${force}`
      )
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}))
        throw new Error(errBody.detail || `Erro ao buscar dados de ${tickerToLoad}`)
      }
      const json = await res.json()
      setData(json)
      setLastUpdated(
        new Date().toLocaleTimeString('pt-BR', {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        })
      )
    } catch (err) {
      if (!silent) {
        setError(err.message || 'Falha ao conectar com a API de análise.')
      }
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  useEffect(() => {
    fetchAnalysis(activeTicker, period, false, false)
  }, [activeTicker, period])

  // Continuous live auto-refresh every 60s when enabled
  useEffect(() => {
    if (!autoRefresh) return
    const id = setInterval(() => {
      if (document.visibilityState === 'visible') {
        fetchAnalysis(activeTicker, period, true, true)
      }
    }, 60000)
    return () => clearInterval(id)
  }, [autoRefresh, activeTicker, period])

  function handleSelectTicker(symbol) {
    setActiveTicker(symbol)
    if (
      activeTab === 'ranking' ||
      activeTab === 'portfolios' ||
      activeTab === 'explorer'
    ) {
      setActiveTab('overview')
    }
  }

  const isPositiveDay = (data?.change_pct ?? 0) >= 0
  const isGlobalTab =
    activeTab === 'ranking' ||
    activeTab === 'portfolios' ||
    activeTab === 'explorer'

  const evoIdx = data?.evolution_audit?.evolution_index ?? 0

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-slate-950/90 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-3.5 sm:px-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-emerald-400 via-teal-500 to-cyan-600 text-slate-950 shadow-lg shadow-emerald-500/20">
              <Globe2 className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-extrabold tracking-tight text-white">
                  InvestLens <span className="text-emerald-400">INSTITUTIONAL</span>
                </h1>
                <span className="rounded border border-emerald-500/30 bg-emerald-500/10 px-1.5 py-0.5 font-mono text-[10px] font-bold text-emerald-300">
                  v4.0
                </span>
              </div>
              <p className="text-[11px] text-slate-400">
                2.000+ Ativos B3 & Global • Leitor de Relatórios PDF & IA • Macro Mundial × Balanços
              </p>
            </div>
          </div>

          <GlobalSearch onSelectSymbol={handleSelectTicker} />
        </div>

        {/* Multi-Asset Quick Bar */}
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 border-t border-slate-900 px-4 py-2 sm:px-6">
          <div className="flex items-center gap-1 overflow-x-auto">
            {MARKET_GROUPS.map((g) => (
              <button
                key={g.id}
                type="button"
                onClick={() => setMarketGroup(g.id)}
                className={`shrink-0 rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                  marketGroup === g.id
                    ? 'bg-slate-800 text-white'
                    : 'text-slate-400 hover:bg-slate-900 hover:text-slate-200'
                }`}
              >
                {g.label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-1.5 overflow-x-auto">
            {ASSET_PRESETS[marketGroup].map((item) => {
              const selected = activeTicker.toUpperCase() === item.symbol.toUpperCase()
              return (
                <button
                  key={item.symbol}
                  type="button"
                  onClick={() => handleSelectTicker(item.symbol)}
                  className={`shrink-0 rounded-lg px-2.5 py-1 font-mono text-[11px] font-semibold transition ${
                    selected
                      ? 'bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-500/40'
                      : 'bg-slate-900/80 text-slate-400 hover:bg-slate-800 hover:text-slate-200'
                  }`}
                >
                  {item.label}
                </button>
              )
            })}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {/* Institutional Navigation Tabs */}
        <div className="mb-6 flex flex-wrap items-center gap-1.5 border-b border-slate-800/80 pb-3">
          <button
            type="button"
            onClick={() => setActiveTab('overview')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-bold transition ${
              activeTab === 'overview'
                ? 'bg-emerald-500 text-slate-950 shadow-lg shadow-emerald-500/15'
                : 'bg-slate-900 text-slate-300 hover:bg-slate-800'
            }`}
          >
            <Activity className="h-3.5 w-3.5" />
            Visão Geral
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('reports')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-bold transition ${
              activeTab === 'reports'
                ? 'bg-emerald-500 text-slate-950 shadow-lg shadow-emerald-500/15'
                : 'border border-cyan-500/30 bg-cyan-500/10 text-cyan-300 hover:bg-cyan-500/20'
            }`}
          >
            <Bot className="h-3.5 w-3.5" />
            Relatórios PDF & IA
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('macro_balance')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-bold transition ${
              activeTab === 'macro_balance'
                ? 'bg-emerald-500 text-slate-950 shadow-lg shadow-emerald-500/15'
                : 'bg-slate-900 text-slate-300 hover:bg-slate-800'
            }`}
          >
            <Radar className="h-3.5 w-3.5" />
            Balanço × Mundo
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('statements')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-bold transition ${
              activeTab === 'statements'
                ? 'bg-emerald-500 text-slate-950 shadow-lg shadow-emerald-500/15'
                : 'bg-slate-900 text-slate-300 hover:bg-slate-800'
            }`}
          >
            <FileSpreadsheet className="h-3.5 w-3.5" />
            DRE / BP (1T/Sem./Anual)
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('masters')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-bold transition ${
              activeTab === 'masters'
                ? 'bg-emerald-500 text-slate-950 shadow-lg shadow-emerald-500/15'
                : 'bg-slate-900 text-slate-300 hover:bg-slate-800'
            }`}
          >
            <BookOpen className="h-3.5 w-3.5" />
            Graham & Buffett
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('news')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-bold transition ${
              activeTab === 'news'
                ? 'bg-emerald-500 text-slate-950 shadow-lg shadow-emerald-500/15'
                : 'bg-slate-900 text-slate-300 hover:bg-slate-800'
            }`}
          >
            <Newspaper className="h-3.5 w-3.5" />
            Notícias
            {data?.news?.counts?.total > 0 && (
              <span
                className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] ${
                  activeTab === 'news'
                    ? 'bg-slate-950/20 text-slate-950'
                    : 'bg-slate-800 text-emerald-300'
                }`}
              >
                {data.news.counts.total}
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('portfolios')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-bold transition ${
              activeTab === 'portfolios'
                ? 'bg-emerald-500 text-slate-950 shadow-lg shadow-emerald-500/15'
                : 'border border-emerald-500/30 bg-emerald-500/10 text-emerald-300 hover:bg-emerald-500/20'
            }`}
          >
            <Users className="h-3.5 w-3.5" />
            Carteiras & Amigos
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('explorer')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-bold transition ${
              activeTab === 'explorer'
                ? 'bg-emerald-500 text-slate-950 shadow-lg shadow-emerald-500/15'
                : 'border border-violet-500/30 bg-violet-500/10 text-violet-300 hover:bg-violet-500/20'
            }`}
          >
            <Compass className="h-3.5 w-3.5" />
            Todos Ativos (2.000+)
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('ranking')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-bold transition ${
              activeTab === 'ranking'
                ? 'bg-emerald-500 text-slate-950 shadow-lg shadow-emerald-500/15'
                : 'bg-slate-900 text-slate-300 hover:bg-slate-800'
            }`}
          >
            <Trophy className="h-3.5 w-3.5" />
            Comparador
          </button>
        </div>

        {/* Error State */}
        {error && !isGlobalTab && (
          <div className="mb-6 flex items-center gap-3 rounded-2xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">
            <AlertTriangle className="h-5 w-5 shrink-0 text-rose-400" />
            <div>
              <p className="font-semibold">Não foi possível carregar o ativo</p>
              <p className="text-xs text-rose-300/80">{error}</p>
            </div>
          </div>
        )}

        {/* Loading Skeleton */}
        {loading && !isGlobalTab && (
          <div className="flex flex-col items-center justify-center gap-3 rounded-2xl border border-slate-800/80 bg-slate-900/40 py-24">
            <Loader2 className="h-8 w-8 animate-spin text-emerald-400" />
            <p className="text-sm font-medium text-slate-300">
              Auditando balanços, cruzando macroeconomia mundial e valuation dos mestres de{' '}
              <span className="font-mono font-bold text-white">{activeTicker}</span>...
            </p>
          </div>
        )}

        {/* Shared Active Asset Header on Ticker Tabs */}
        {!loading && data && !isGlobalTab && (
          <div className="mb-6 flex flex-col justify-between gap-4 rounded-2xl border border-slate-800/80 bg-slate-900/70 p-6 md:flex-row md:items-center">
            <div className="flex items-start gap-4">
              {data.logo && (
                <img
                  src={data.logo}
                  alt={data.display_ticker}
                  className="hidden h-14 w-14 shrink-0 rounded-2xl bg-slate-800 object-contain p-1.5 sm:block"
                  onError={(e) => {
                    e.currentTarget.style.display = 'none'
                  }}
                />
              )}
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-lg bg-slate-800 px-2.5 py-1 font-mono text-sm font-extrabold text-emerald-400">
                    {data.display_ticker}
                  </span>
                  <span className="rounded-md border border-violet-500/30 bg-violet-500/15 px-2 py-0.5 text-[11px] font-bold text-violet-300">
                    {data.asset_class}
                  </span>
                  <span className="rounded-md border border-slate-700 bg-slate-950/60 px-2 py-0.5 text-[11px] font-medium text-slate-300">
                    {data.market}
                  </span>
                  {data.evolution_audit && (
                    <button
                      type="button"
                      onClick={() => setActiveTab('reports')}
                      className={`rounded-md border px-2 py-0.5 text-[11px] font-bold transition ${
                        evoIdx >= 10
                          ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300 hover:bg-emerald-500/25'
                          : evoIdx <= -10
                            ? 'border-rose-500/40 bg-rose-500/15 text-rose-300 hover:bg-rose-500/25'
                            : 'border-amber-500/40 bg-amber-500/15 text-amber-300 hover:bg-amber-500/25'
                      }`}
                    >
                      Último Balanço: {evoIdx >= 10 ? 'MELHORANDO' : evoIdx <= -10 ? 'DETERIORANDO' : 'ESTÁVEL'} ({evoIdx > 0 ? `+${evoIdx}` : evoIdx}) →
                    </button>
                  )}
                </div>
                <h2 className="text-2xl font-extrabold tracking-tight text-white">
                  {data.company_name}
                </h2>
                <p className="text-xs text-slate-400">
                  {data.sector} • {data.industry}
                </p>
              </div>
            </div>

            <div className="flex items-end gap-4 md:flex-col md:items-end md:gap-1">
              <div className="font-mono text-3xl font-extrabold text-white">
                {formatCurrency(data.price, data.currency)}
              </div>
              <div className="flex flex-wrap items-center justify-end gap-2">
                <div
                  className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 font-mono text-xs font-bold ${
                    isPositiveDay
                      ? 'bg-emerald-500/15 text-emerald-300'
                      : 'bg-rose-500/15 text-rose-300'
                  }`}
                >
                  {isPositiveDay ? (
                    <TrendingUp className="h-3.5 w-3.5" />
                  ) : (
                    <TrendingDown className="h-3.5 w-3.5" />
                  )}
                  {formatPct(data.change_pct, true)} hoje
                </div>
                <button
                  type="button"
                  onClick={() => setAutoRefresh((v) => !v)}
                  title="Alternar atualização automática a cada 60 segundos"
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-2 py-1 text-[10px] font-bold transition ${
                    autoRefresh
                      ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                      : 'border-slate-700 bg-slate-900 text-slate-400'
                  }`}
                >
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      autoRefresh ? 'animate-pulse bg-emerald-400' : 'bg-slate-500'
                    }`}
                  />
                  {autoRefresh ? 'AO VIVO 60s' : 'PAUSADO'}
                </button>
                <button
                  type="button"
                  disabled={refreshing}
                  onClick={() => fetchAnalysis(activeTicker, period, true, true)}
                  title="Forçar atualização imediata dos dados reais"
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-2 py-1 text-[10px] font-bold text-slate-200 transition hover:border-emerald-500/50 hover:text-emerald-300 disabled:opacity-50"
                >
                  <RefreshCw className={`h-3 w-3 ${refreshing ? 'animate-spin' : ''}`} />
                  {lastUpdated || 'Atualizar'}
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Tab 1: Overview */}
        {!loading && data && activeTab === 'overview' && (
          <div className="space-y-6">
            <InstitutionalCallCard
              call={data.decision_call}
              currency={data.currency}
            />

            <ScoreGauge scoring={data.scoring} />

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
              <div className="lg:col-span-2">
                <PriceChart
                  chart={data.chart}
                  currency={data.currency}
                  period={period}
                  onPeriodChange={setPeriod}
                  loading={loading}
                />
              </div>

              <div className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-800/80 bg-slate-900/70 p-5">
                <div className="space-y-3">
                  <h3 className="text-sm font-bold text-white">
                    Tese Automática (Prós & Riscos)
                  </h3>

                  <div className="space-y-2">
                    <div className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                      Pontos Fortes
                    </div>
                    <ul className="space-y-1.5">
                      {data.scoring.pros.map((pro, i) => (
                        <li
                          key={`pro-${i}`}
                          className="flex items-start gap-2 text-xs leading-relaxed text-slate-200"
                        >
                          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                          <span>{pro}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="space-y-2 border-t border-slate-800 pt-3">
                    <div className="text-[11px] font-bold uppercase tracking-wider text-rose-400">
                      Pontos de Atenção / Riscos
                    </div>
                    <ul className="space-y-1.5">
                      {data.scoring.cons.map((con, i) => (
                        <li
                          key={`con-${i}`}
                          className="flex items-start gap-2 text-xs leading-relaxed text-slate-200"
                        >
                          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
                          <span>{con}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setActiveTab('reports')}
                    className="flex items-center justify-center gap-1.5 rounded-xl border border-cyan-500/30 bg-cyan-500/10 py-2 text-[11px] font-bold text-cyan-300 transition hover:bg-cyan-500/20"
                  >
                    <Bot className="h-3.5 w-3.5" />
                    Enviar PDF / IA
                  </button>
                  <button
                    type="button"
                    onClick={() => setActiveTab('macro_balance')}
                    className="flex items-center justify-center gap-1.5 rounded-xl border border-amber-500/30 bg-amber-500/10 py-2 text-[11px] font-bold text-amber-300 transition hover:bg-amber-500/20"
                  >
                    <Radar className="h-3.5 w-3.5" />
                    Balanço × Mundo
                  </button>
                </div>
              </div>
            </div>

            <DividendsAndValuation
              dividends={data.dividends}
              fundamentals={data.fundamentals}
              price={data.price}
              currency={data.currency}
              assetClass={data.asset_class}
              onOpenMasters={() => setActiveTab('masters')}
            />

            <div className="space-y-3">
              <h3 className="text-sm font-bold text-white">
                Parâmetros Reais — {data.asset_class}
              </h3>
              <FundamentalsGrid
                fundamentals={data.fundamentals}
                technicals={data.technicals}
                dividends={data.dividends}
                currency={data.currency}
                price={data.price}
                assetClass={data.asset_class}
              />
            </div>
          </div>
        )}

        {/* Tab 2: PDF Report Auditor & Focused Financial AI */}
        {!loading && data && activeTab === 'reports' && (
          <ReportAuditorAndAI
            ticker={data.ticker}
            displayTicker={data.display_ticker}
            defaultAudit={data.evolution_audit}
          />
        )}

        {/* Tab 3: Didactic Balance Sheet Explainer & World Macro Cross-Intelligence */}
        {!loading && data && activeTab === 'macro_balance' && (
          <MacroAndExplainerPanel
            macroExplainer={data.macro_and_explainer}
            displayTicker={data.display_ticker}
          />
        )}

        {/* Tab 4: Financial Statements (Quarterly, Semiannual, Annual) */}
        {!loading && data && activeTab === 'statements' && (
          <FinancialStatementsPanel
            statements={data.statements}
            currency={data.currency}
            assetClass={data.asset_class}
            displayTicker={data.display_ticker}
          />
        )}

        {/* Tab 5: Masters Valuation (Graham, Buffett, Bazin, Lynch, Piotroski) */}
        {!loading && data && activeTab === 'masters' && (
          <MastersPanel
            masters={data.masters}
            price={data.price}
            currency={data.currency}
            assetClass={data.asset_class}
            displayTicker={data.display_ticker}
          />
        )}

        {/* Tab 6: News Dissector */}
        {!loading && data && activeTab === 'news' && (
          <NewsDissector news={data.news} displayTicker={data.display_ticker} />
        )}

        {/* Tab 7: Multi-Portfolio & Friends Arena */}
        {activeTab === 'portfolios' && (
          <PortfoliosAndFriends onSelectTicker={handleSelectTicker} />
        )}

        {/* Tab 8: Complete 2,000+ Asset Explorer */}
        {activeTab === 'explorer' && (
          <MarketExplorer onSelectTicker={handleSelectTicker} />
        )}

        {/* Tab 9: Ranking & Comparator */}
        {activeTab === 'ranking' && (
          <RankingComparator onSelectTicker={handleSelectTicker} />
        )}
      </main>

      <footer className="mx-auto mt-10 max-w-7xl border-t border-slate-900 px-4 pb-24 pt-6 text-center text-[11px] text-slate-500 sm:px-6 md:pb-8">
        InvestLens INSTITUTIONAL v4.0 — Terminal PWA Multi-Ativos com Chamada Assertiva da Mesa, Atualização Contínua, Leitor de PDF & IA, Cruzamento Macro Mundial e Carteiras.
      </footer>

      {/* Mobile PWA Bottom Navigation Bar */}
      <nav className="fixed bottom-0 left-0 right-0 z-40 border-t border-slate-800/90 bg-slate-950/95 px-2 py-2 backdrop-blur-xl md:hidden">
        <div className="grid grid-cols-5 gap-1">
          {[
            { id: 'overview', label: 'Análise', icon: Activity },
            { id: 'reports', label: 'PDF & IA', icon: Bot },
            { id: 'macro_balance', label: 'Mundo', icon: Radar },
            { id: 'portfolios', label: 'Carteiras', icon: Users },
            { id: 'explorer', label: 'Ativos', icon: Compass },
          ].map((navItem) => {
            const Icon = navItem.icon
            const isActive = activeTab === navItem.id
            return (
              <button
                key={navItem.id}
                type="button"
                onClick={() => setActiveTab(navItem.id)}
                className={`flex flex-col items-center justify-center gap-0.5 rounded-xl py-1.5 text-[10px] font-bold transition ${
                  isActive
                    ? 'bg-emerald-500/15 text-emerald-300'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{navItem.label}</span>
              </button>
            )
          })}
        </div>
      </nav>
    </div>
  )
}
