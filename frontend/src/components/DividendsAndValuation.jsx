import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Coins, Target } from 'lucide-react'
import { formatCurrency, formatPct } from '../utils/formatters'

function DividendTooltip({ active, payload, label, currency }) {
  if (!active || !payload || !payload.length) return null
  return (
    <div className="rounded-xl border border-slate-700 bg-slate-900/95 px-3 py-2 text-xs shadow-xl">
      <div className="font-mono text-slate-400">{label}</div>
      <div className="font-mono font-bold text-emerald-300">
        {formatCurrency(payload[0].value, currency)}
      </div>
    </div>
  )
}

function FairPriceRow({ label, subtitle, fairPrice, currentPrice, currency }) {
  if (!fairPrice || !currentPrice) return null
  const diffPct = ((fairPrice - currentPrice) / currentPrice) * 100
  const isDiscount = diffPct >= 0
  return (
    <div className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-950/60 px-3.5 py-2.5">
      <div>
        <div className="text-xs font-semibold text-slate-200">{label}</div>
        <div className="text-[11px] text-slate-500">{subtitle}</div>
      </div>
      <div className="text-right">
        <div className="font-mono text-sm font-bold text-white">
          {formatCurrency(fairPrice, currency)}
        </div>
        <div
          className={`font-mono text-[11px] font-semibold ${
            isDiscount ? 'text-emerald-400' : 'text-amber-400'
          }`}
        >
          {isDiscount ? `Margem +${diffPct.toFixed(1)}%` : `${diffPct.toFixed(1)}% vs atual`}
        </div>
      </div>
    </div>
  )
}

export default function DividendsAndValuation({
  dividends,
  fundamentals,
  price,
  currency,
  assetClass,
  onOpenMasters,
}) {
  const history = dividends?.history_12m || []
  const hasDivs = history.length > 0
  const hasAnalyst =
    fundamentals.target_low_price &&
    fundamentals.target_mean_price &&
    fundamentals.target_high_price

  const hasFairModels =
    fundamentals.bazin_ceiling_price ||
    fundamentals.graham_fair_price ||
    fundamentals.buffett_intrinsic_price ||
    hasAnalyst

  if (!hasDivs && !hasFairModels) return null

  let analystMarkerPct = 50
  if (hasAnalyst && price && fundamentals.target_high_price > fundamentals.target_low_price) {
    analystMarkerPct = Math.max(
      0,
      Math.min(
        100,
        ((price - fundamentals.target_low_price) /
          (fundamentals.target_high_price - fundamentals.target_low_price)) *
          100
      )
    )
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      {/* Dividends History */}
      <div className="rounded-2xl border border-slate-800/80 bg-slate-900/70 p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2 text-sm font-bold text-white">
              <Coins className="h-4 w-4 text-emerald-400" />
              <span>
                {assetClass === 'FII'
                  ? 'Rendimentos Pagos (Últimos 12 Meses)'
                  : 'Histórico de Proventos / Dividendos (12M)'}
              </span>
            </div>
            <p className="text-xs text-slate-400">
              {hasDivs
                ? `${dividends.count_12m} pagamentos nos últimos 12 meses • Total: ${formatCurrency(dividends.total_12m, currency)}`
                : 'Este ativo não distribuiu dividendos nos últimos 12 meses.'}
            </p>
          </div>

          {dividends?.effective_dy_pct !== null && dividends?.effective_dy_pct !== undefined && (
            <span className="rounded-lg border border-emerald-500/30 bg-emerald-500/15 px-2.5 py-1 font-mono text-xs font-bold text-emerald-300">
              DY 12M: {formatPct(dividends.effective_dy_pct)}
            </span>
          )}
        </div>

        {hasDivs ? (
          <>
            <div className="h-48 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={history} margin={{ top: 6, right: 6, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                  <XAxis
                    dataKey="date"
                    tick={{ fill: '#64748b', fontSize: 10 }}
                    tickLine={false}
                    axisLine={false}
                    tickFormatter={(v) => v.slice(2, 7)}
                  />
                  <YAxis
                    tick={{ fill: '#64748b', fontSize: 10 }}
                    tickLine={false}
                    axisLine={false}
                  />
                  <Tooltip content={<DividendTooltip currency={currency} />} />
                  <Bar dataKey="amount" fill="#10b981" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-3 grid grid-cols-3 gap-2 border-t border-slate-800 pt-3 text-center">
              <div>
                <div className="text-[10px] uppercase text-slate-500">Último</div>
                <div className="font-mono text-xs font-bold text-white">
                  {formatCurrency(dividends.last_dividend, currency)}
                </div>
              </div>
              <div>
                <div className="text-[10px] uppercase text-slate-500">Média Mensal</div>
                <div className="font-mono text-xs font-bold text-emerald-300">
                  {formatCurrency(dividends.monthly_avg_12m, currency)}
                </div>
              </div>
              <div>
                <div className="text-[10px] uppercase text-slate-500">Acumulado 12M</div>
                <div className="font-mono text-xs font-bold text-white">
                  {formatCurrency(dividends.total_12m, currency)}
                </div>
              </div>
            </div>
          </>
        ) : (
          <div className="flex h-48 items-center justify-center rounded-xl border border-dashed border-slate-800 text-xs text-slate-500">
            Ativo focado em ganho de capital / reinvestimento (sem proventos em 12M).
          </div>
        )}
      </div>

      {/* Fair Price & Analyst Consensus */}
      <div className="rounded-2xl border border-slate-800/80 bg-slate-900/70 p-5">
        <div className="mb-4 flex items-start justify-between gap-2">
          <div>
            <div className="flex items-center gap-2 text-sm font-bold text-white">
              <Target className="h-4 w-4 text-sky-400" />
              <span>Modelos de Preço Justo & Consenso Institucional</span>
            </div>
            <p className="text-xs text-slate-400">
              Graham, Buffett (DCF Owner Earnings), Bazin e Consenso de Mercado.
            </p>
          </div>
          {onOpenMasters && (
            <button
              type="button"
              onClick={onOpenMasters}
              className="shrink-0 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-[11px] font-bold text-emerald-300 transition hover:bg-emerald-500/20"
            >
              Ver Checklists →
            </button>
          )}
        </div>

        <div className="space-y-2.5">
          <FairPriceRow
            label="Valor Intrínseco Warren Buffett (DCF 10a)"
            subtitle="Fluxo de Caixa do Dono descontado pelo WACC"
            fairPrice={fundamentals.buffett_intrinsic_price}
            currentPrice={price}
            currency={currency}
          />
          <FairPriceRow
            label="Preço Justo de Graham"
            subtitle="Fórmula clássica: √(22,5 × LPA × VPA)"
            fairPrice={fundamentals.graham_fair_price}
            currentPrice={price}
            currency={currency}
          />
          <FairPriceRow
            label="Preço Teto de Bazin (DY 6%)"
            subtitle="Valor máximo para garantir 6% a.a. em dividendos"
            fairPrice={fundamentals.bazin_ceiling_price}
            currentPrice={price}
            currency={currency}
          />

          {hasAnalyst ? (
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
              <div className="mb-2 flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-200">
                  Consenso de Analistas ({fundamentals.analyst_count || '—'} instituições)
                </span>
                {fundamentals.analyst_recommendation && (
                  <span className="rounded bg-sky-500/15 px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-sky-300">
                    {fundamentals.analyst_recommendation.replace('_', ' ')}
                  </span>
                )}
              </div>
              <div className="mb-2 flex items-center justify-between font-mono text-[11px] text-slate-400">
                <span>Mín: {formatCurrency(fundamentals.target_low_price, currency)}</span>
                <span className="font-bold text-sky-300">
                  Média: {formatCurrency(fundamentals.target_mean_price, currency)}
                </span>
                <span>Máx: {formatCurrency(fundamentals.target_high_price, currency)}</span>
              </div>
              <div className="relative h-2.5 w-full rounded-full bg-slate-800">
                <div className="h-full w-full rounded-full bg-gradient-to-r from-rose-500/60 via-sky-500/70 to-emerald-500/70" />
                <div
                  className="absolute top-1/2 h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-slate-950 bg-white shadow"
                  style={{ left: `${analystMarkerPct}%` }}
                  title={`Cotação atual: ${formatCurrency(price, currency)}`}
                />
              </div>
              <div className="mt-1.5 text-right text-[10px] text-slate-500">
                Ponto branco = cotação atual ({formatCurrency(price, currency)})
              </div>
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-slate-800 p-4 text-center text-xs text-slate-500">
              Sem cobertura de preço-alvo consensual para este ativo específico.
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
