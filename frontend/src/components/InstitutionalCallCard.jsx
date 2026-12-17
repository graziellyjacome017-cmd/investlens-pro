import {
  Crosshair,
  Flame,
  ShieldAlert,
  Target,
  Wallet,
} from 'lucide-react'
import { formatCurrency, formatPct } from '../utils/formatters'

const TONE_MAP = {
  emerald: {
    wrap: 'border-emerald-500/45 bg-gradient-to-br from-emerald-500/15 via-slate-900/95 to-teal-500/10 shadow-emerald-500/10',
    pill: 'bg-emerald-500 text-slate-950',
    text: 'text-emerald-300',
  },
  green: {
    wrap: 'border-green-500/40 bg-gradient-to-br from-green-500/12 via-slate-900/95 to-slate-900 shadow-green-500/10',
    pill: 'bg-green-500 text-slate-950',
    text: 'text-green-300',
  },
  amber: {
    wrap: 'border-amber-500/40 bg-gradient-to-br from-amber-500/12 via-slate-900/95 to-slate-900 shadow-amber-500/10',
    pill: 'bg-amber-400 text-slate-950',
    text: 'text-amber-300',
  },
  rose: {
    wrap: 'border-rose-500/45 bg-gradient-to-br from-rose-500/15 via-slate-900/95 to-slate-900 shadow-rose-500/10',
    pill: 'bg-rose-500 text-white',
    text: 'text-rose-300',
  },
}

export default function InstitutionalCallCard({ call, currency }) {
  if (!call) return null

  const st = TONE_MAP[call.action_tone] || TONE_MAP.amber

  return (
    <section className={`rounded-2xl border p-5 shadow-2xl sm:p-6 ${st.wrap}`}>
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-md bg-slate-950/80 px-2.5 py-1 text-[10px] font-extrabold uppercase tracking-widest text-slate-300">
              <Flame className="h-3.5 w-3.5 text-amber-400" />
              Chamada Assertiva da Mesa
            </span>
            <span className={`rounded-full px-3 py-1 text-xs font-extrabold uppercase tracking-wide ${st.pill}`}>
              {call.action}
            </span>
          </div>

          <p className="max-w-3xl text-sm font-medium leading-relaxed text-slate-100">
            {call.assertive_rationale}
          </p>
        </div>

        <div className="shrink-0 rounded-2xl border border-slate-700/80 bg-slate-950/85 px-5 py-3 text-center">
          <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
            Convicção da Mesa
          </div>
          <div className={`my-0.5 font-mono text-2xl font-extrabold ${st.text}`}>
            {call.conviction_score}%
          </div>
          <div className="text-[11px] font-semibold text-slate-300">
            {call.conviction_label}
          </div>
        </div>
      </div>

      {/* 4 Concrete Execution Boxes */}
      <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-800/90 bg-slate-950/75 p-3.5">
          <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold text-slate-400">
            <Crosshair className="h-3.5 w-3.5 text-emerald-400" />
            <span>Zona Ideal de Entrada</span>
          </div>
          <div className="font-mono text-sm font-extrabold text-white">
            {call.entry_zone_low && call.entry_zone_high
              ? `${formatCurrency(call.entry_zone_low, currency)} – ${formatCurrency(call.entry_zone_high, currency)}`
              : '—'}
          </div>
          <div className="mt-0.5 text-[10px] text-slate-500">
            Faixa otimizada com margem de segurança
          </div>
        </div>

        <div className="rounded-xl border border-slate-800/90 bg-slate-950/75 p-3.5">
          <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold text-slate-400">
            <Target className="h-3.5 w-3.5 text-sky-400" />
            <span>Alvo 12M (Preço Justo)</span>
          </div>
          <div className="flex items-baseline gap-2 font-mono">
            <span className="text-sm font-extrabold text-white">
              {formatCurrency(call.target_12m, currency)}
            </span>
            <span
              className={`text-xs font-bold ${
                (call.upside_12m_pct || 0) >= 0 ? 'text-emerald-400' : 'text-amber-400'
              }`}
            >
              ({formatPct(call.upside_12m_pct, true)})
            </span>
          </div>
          <div className="mt-0.5 text-[10px] text-slate-500">
            Média ponderada Mestres + Consenso
          </div>
        </div>

        <div className="rounded-xl border border-slate-800/90 bg-slate-950/75 p-3.5">
          <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold text-slate-400">
            <ShieldAlert className="h-3.5 w-3.5 text-rose-400" />
            <span>Alerta de Risco / Suporte</span>
          </div>
          <div className="font-mono text-sm font-extrabold text-rose-300">
            {formatCurrency(call.risk_stop_level, currency)}
          </div>
          <div className="mt-0.5 text-[10px] text-slate-500">
            Revisar tese se perder este patamar
          </div>
        </div>

        <div className="rounded-xl border border-slate-800/90 bg-slate-950/75 p-3.5">
          <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold text-slate-400">
            <Wallet className="h-3.5 w-3.5 text-violet-400" />
            <span>Peso Máximo & Horizonte</span>
          </div>
          <div className="font-mono text-sm font-extrabold text-violet-200">
            {call.max_position_pct}
          </div>
          <div className="mt-0.5 text-[10px] text-slate-500">{call.horizon}</div>
        </div>
      </div>

      {/* Anchors transparency strip */}
      {call.anchors_used?.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-800/70 pt-3 text-[11px]">
          <span className="font-semibold text-slate-400">Âncoras do Preço Justo:</span>
          {call.anchors_used.map((anc) => (
            <span
              key={anc.label}
              className="rounded-md border border-slate-800 bg-slate-950/70 px-2 py-0.5 font-mono text-slate-300"
            >
              {anc.label}: <strong className="text-white">{formatCurrency(anc.value, currency)}</strong>
            </span>
          ))}
        </div>
      )}
    </section>
  )
}
