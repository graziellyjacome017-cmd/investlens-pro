import {
  BookOpenCheck,
  ExternalLink,
  Globe,
  Layers,
  Newspaper,
  Radar,
} from 'lucide-react'
import { formatDateBR, formatPct } from '../utils/formatters'

export default function MacroAndExplainerPanel({ macroExplainer, displayTicker }) {
  if (!macroExplainer) return null

  const { macro_snapshot, balance_explainer, cross_vectors, strategic_synthesis } =
    macroExplainer
  const indicators = macro_snapshot?.indicators || []
  const worldNews = macro_snapshot?.world_news || []

  return (
    <div className="space-y-6">
      {/* 1. LIVE GLOBAL MACRO RADAR */}
      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-extrabold text-white">
            <Globe className="h-4 w-4 text-sky-400" />
            <span>Radar Macroeconômico Mundial ao Vivo</span>
          </div>
          {macro_snapshot?.regime && (
            <span className="rounded-full border border-sky-500/30 bg-sky-500/10 px-3 py-1 text-xs font-bold text-sky-300">
              Regime Atual: {macro_snapshot.regime}
            </span>
          )}
        </div>

        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-7">
          {indicators.map((ind) => {
            const isPos = (ind.change_pct || 0) >= 0
            return (
              <div
                key={ind.symbol}
                className="rounded-xl border border-slate-800 bg-slate-950/75 p-3"
              >
                <div className="truncate text-[11px] font-medium text-slate-400">
                  {ind.label}
                </div>
                <div className="my-1 font-mono text-sm font-extrabold text-white">
                  {ind.value !== null
                    ? ind.unit === 'R$' || ind.unit === 'US$'
                      ? `${ind.unit} ${ind.value.toLocaleString('pt-BR')}`
                      : `${ind.value.toLocaleString('pt-BR')}${ind.unit === '%' ? '%' : ''}`
                    : '—'}
                </div>
                <div
                  className={`font-mono text-[10px] font-bold ${
                    isPos ? 'text-emerald-400' : 'text-rose-400'
                  }`}
                >
                  {formatPct(ind.change_pct, true)}
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {/* 2. BALANCE SHEET EXPLAINED WITHOUT JARGON */}
      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
        <div className="mb-4">
          <div className="flex items-center gap-2 text-sm font-extrabold text-white">
            <BookOpenCheck className="h-4 w-4 text-emerald-400" />
            <span>Balanço de {displayTicker} Explicado (DuPont, Caixa Real & Patrimônio)</span>
          </div>
          <p className="text-xs text-slate-400">
            Tradução completa dos demonstrativos contábeis da empresa para tomada de decisão institucional.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {balance_explainer.map((card, idx) => (
            <div
              key={`exp-${idx}`}
              className="rounded-xl border border-slate-800 bg-slate-950/70 p-4"
            >
              <div className="mb-2 flex items-start justify-between gap-2">
                <h4 className="text-xs font-extrabold text-emerald-300">{card.title}</h4>
                <span className="shrink-0 rounded-md border border-slate-700 bg-slate-900 px-2 py-0.5 font-mono text-[10px] font-bold text-slate-200">
                  {card.badge}
                </span>
              </div>
              <p className="text-xs leading-relaxed text-slate-300">{card.explanation}</p>
            </div>
          ))}
        </div>
      </div>

      {/* 3. WORLD MACRO × COMPANY BALANCE SHEET CROSS-INTELLIGENCE */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5 lg:col-span-2">
          <div>
            <div className="flex items-center gap-2 text-sm font-extrabold text-white">
              <Radar className="h-4 w-4 text-amber-400" />
              <span>Cruzamento Mundial: Economia Global × Balanço de {displayTicker}</span>
            </div>
            <p className="text-xs text-slate-400">
              Como juros mundiais, dólar, petróleo, China e o índice VIX impactam diretamente as linhas contábeis deste ativo.
            </p>
          </div>

          {/* Strategic Synthesis Banner */}
          <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-xs leading-relaxed text-slate-100">
            <div className="mb-1 flex items-center gap-1.5 font-bold uppercase tracking-wider text-amber-300">
              <Layers className="h-3.5 w-3.5" />
              <span>Síntese Estratégica Integrada</span>
            </div>
            {strategic_synthesis}
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {cross_vectors.map((vec, idx) => (
              <div
                key={`vec-${idx}`}
                className="rounded-xl border border-slate-800 bg-slate-950/70 p-4"
              >
                <div className="mb-1.5 flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-white">{vec.vector}</span>
                </div>
                <div className="mb-2 inline-block rounded bg-sky-500/15 px-2 py-0.5 font-mono text-[10px] font-bold text-sky-300">
                  {vec.impact}
                </div>
                <p className="text-xs leading-relaxed text-slate-300">{vec.analysis}</p>
              </div>
            ))}
          </div>
        </div>

        {/* World Macro News Feed */}
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
          <div className="mb-3 flex items-center gap-2 text-sm font-extrabold text-white">
            <Newspaper className="h-4 w-4 text-sky-400" />
            <span>Notícias do Mundo & Macro</span>
          </div>
          <p className="mb-4 text-xs text-slate-400">
            Fatos globais (Fed, Juros, Petróleo, China, Inflação) monitorados no cruzamento.
          </p>

          <div className="space-y-2.5">
            {worldNews.map((n, idx) => (
              <a
                key={`wn-${idx}`}
                href={n.link}
                target="_blank"
                rel="noreferrer"
                className="block rounded-xl border border-slate-800 bg-slate-950/70 p-3 transition hover:border-sky-500/40"
              >
                <div className="mb-1 flex items-center justify-between gap-2">
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-semibold text-sky-300">
                    {n.theme}
                  </span>
                  <ExternalLink className="h-3 w-3 text-slate-500" />
                </div>
                <div className="text-xs font-semibold leading-snug text-slate-200">
                  {n.title}
                </div>
                <div className="mt-1 text-[10px] text-slate-500">
                  {n.publisher} • {formatDateBR(n.published_at)}
                </div>
              </a>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
