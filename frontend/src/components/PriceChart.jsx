import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatCurrency } from '../utils/formatters'

const PERIODS = [
  { key: '1mo', label: '1M' },
  { key: '3mo', label: '3M' },
  { key: '6mo', label: '6M' },
  { key: '1y', label: '1A' },
  { key: '5y', label: '5A' },
]

function CustomTooltip({ active, payload, label, currency }) {
  if (!active || !payload || !payload.length) return null
  const item = payload[0]?.payload
  return (
    <div className="rounded-xl border border-slate-700 bg-slate-900/95 p-3 text-xs shadow-xl backdrop-blur">
      <p className="mb-1.5 font-mono font-semibold text-slate-300">{label}</p>
      <div className="space-y-1">
        <div className="flex items-center justify-between gap-4">
          <span className="text-slate-400">Fechamento:</span>
          <span className="font-mono font-bold text-white">
            {formatCurrency(item.close, currency)}
          </span>
        </div>
        {item.sma20 !== null && (
          <div className="flex items-center justify-between gap-4">
            <span className="text-sky-400">Média 20d:</span>
            <span className="font-mono text-sky-300">
              {formatCurrency(item.sma20, currency)}
            </span>
          </div>
        )}
        {item.sma50 !== null && (
          <div className="flex items-center justify-between gap-4">
            <span className="text-amber-400">Média 50d:</span>
            <span className="font-mono text-amber-300">
              {formatCurrency(item.sma50, currency)}
            </span>
          </div>
        )}
      </div>
    </div>
  )
}

export default function PriceChart({ chart, currency, period, onPeriodChange, loading }) {
  const firstClose = chart?.[0]?.close ?? 0
  const lastClose = chart?.[chart.length - 1]?.close ?? 0
  const isUp = lastClose >= firstClose
  const strokeColor = isUp ? '#10b981' : '#f43f5e'
  const gradientId = isUp ? 'priceGradUp' : 'priceGradDown'

  return (
    <div className="rounded-2xl border border-slate-800/80 bg-slate-900/70 p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-white">
            Histórico de Preço & Médias Móveis
          </h3>
          <p className="text-xs text-slate-400">
            Cotação ajustada com SMA 20d (azul) e SMA 50d (âmbar)
          </p>
        </div>

        <div className="flex items-center gap-1 rounded-xl border border-slate-800 bg-slate-950/70 p-1">
          {PERIODS.map((p) => (
            <button
              key={p.key}
              type="button"
              disabled={loading}
              onClick={() => onPeriodChange(p.key)}
              className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                period === p.key
                  ? 'bg-emerald-500/20 text-emerald-300'
                  : 'text-slate-400 hover:bg-slate-800/80 hover:text-slate-200'
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      <div className="h-72 w-full">
        {chart && chart.length > 0 ? (
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chart} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
              <defs>
                <linearGradient id="priceGradUp" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#10b981" stopOpacity={0.32} />
                  <stop offset="95%" stopColor="#10b981" stopOpacity={0.0} />
                </linearGradient>
                <linearGradient id="priceGradDown" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.32} />
                  <stop offset="95%" stopColor="#f43f5e" stopOpacity={0.0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
              <XAxis
                dataKey="date"
                tick={{ fill: '#64748b', fontSize: 11 }}
                tickLine={false}
                axisLine={false}
                minTickGap={32}
              />
              <YAxis
                domain={['auto', 'auto']}
                tick={{ fill: '#64748b', fontSize: 11 }}
                tickLine={false}
                axisLine={false}
                width={58}
                tickFormatter={(v) => v.toFixed(2)}
              />
              <Tooltip content={<CustomTooltip currency={currency} />} />
              <Area
                type="monotone"
                dataKey="close"
                stroke={strokeColor}
                strokeWidth={2.2}
                fill={`url(#${gradientId})`}
                dot={false}
              />
              <Line
                type="monotone"
                dataKey="sma20"
                stroke="#38bdf8"
                strokeWidth={1.5}
                dot={false}
                connectNulls
              />
              <Line
                type="monotone"
                dataKey="sma50"
                stroke="#f59e0b"
                strokeWidth={1.5}
                dot={false}
                connectNulls
              />
            </ComposedChart>
          </ResponsiveContainer>
        ) : (
          <div className="flex h-full items-center justify-center text-sm text-slate-500">
            Sem dados históricos suficientes para este período.
          </div>
        )}
      </div>
    </div>
  )
}
