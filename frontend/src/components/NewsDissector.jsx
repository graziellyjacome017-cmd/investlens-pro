import { useState } from 'react'
import {
  ExternalLink,
  Eye,
  Newspaper,
  Sparkles,
  TrendingDown,
  TrendingUp,
  Minus,
} from 'lucide-react'
import { formatDateBR } from '../utils/formatters'

function SentimentBadge({ sentiment, score }) {
  if (sentiment === 'Positivo') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/15 px-2.5 py-0.5 text-xs font-semibold text-emerald-300">
        <TrendingUp className="h-3.5 w-3.5" />
        Positivo ({score > 0 ? `+${score}` : score})
      </span>
    )
  }
  if (sentiment === 'Negativo') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-rose-500/30 bg-rose-500/15 px-2.5 py-0.5 text-xs font-semibold text-rose-300">
        <TrendingDown className="h-3.5 w-3.5" />
        Negativo ({score})
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-slate-600/50 bg-slate-800 px-2.5 py-0.5 text-xs font-semibold text-slate-300">
      <Minus className="h-3.5 w-3.5" />
      Neutro ({score})
    </span>
  )
}

export default function NewsDissector({ news, displayTicker }) {
  const [filter, setFilter] = useState('Todas')

  const articles = news?.articles || []
  const counts = news?.counts || { total: 0, positive: 0, neutral: 0, negative: 0 }

  const filtered = articles.filter((a) => {
    if (filter === 'Positivas') return a.sentiment === 'Positivo'
    if (filter === 'Neutras') return a.sentiment === 'Neutro'
    if (filter === 'Negativas') return a.sentiment === 'Negativo'
    return true
  })

  return (
    <div className="space-y-5">
      {/* Executive Summary Banner */}
      <div className="rounded-2xl border border-slate-800/80 bg-slate-900/70 p-5">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-400">
              <Sparkles className="h-4 w-4" />
              <span>Radar de Notícias Destrinchadas — {displayTicker}</span>
            </div>
            <p className="text-sm leading-relaxed text-slate-200">
              {news?.executive_summary}
            </p>
          </div>

          <div className="flex shrink-0 items-center gap-3">
            <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/10 px-3.5 py-2 text-center">
              <div className="font-mono text-lg font-bold text-emerald-300">
                {counts.positive}
              </div>
              <div className="text-[11px] text-emerald-400/80">Positivas</div>
            </div>
            <div className="rounded-xl border border-slate-700 bg-slate-800/70 px-3.5 py-2 text-center">
              <div className="font-mono text-lg font-bold text-slate-200">
                {counts.neutral}
              </div>
              <div className="text-[11px] text-slate-400">Neutras</div>
            </div>
            <div className="rounded-xl border border-rose-500/20 bg-rose-500/10 px-3.5 py-2 text-center">
              <div className="font-mono text-lg font-bold text-rose-300">
                {counts.negative}
              </div>
              <div className="text-[11px] text-rose-400/80">Negativas</div>
            </div>
          </div>
        </div>

        {/* Filter pills */}
        <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-800 pt-4">
          {['Todas', 'Positivas', 'Neutras', 'Negativas'].map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setFilter(tab)}
              className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                filter === tab
                  ? 'bg-emerald-500 text-slate-950'
                  : 'border border-slate-800 bg-slate-950/60 text-slate-300 hover:bg-slate-800'
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
      </div>

      {/* Articles */}
      {filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-slate-800 bg-slate-900/50 py-14 text-center">
          <Newspaper className="mb-3 h-8 w-8 text-slate-600" />
          <p className="text-sm font-medium text-slate-300">
            Nenhuma notícia encontrada para o filtro "{filter}".
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {filtered.map((article) => (
            <article
              key={article.id}
              className="rounded-2xl border border-slate-800/80 bg-slate-900/70 p-5 transition hover:border-slate-700"
            >
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <SentimentBadge
                    sentiment={article.sentiment}
                    score={article.sentiment_score}
                  />
                  <span className="rounded-full border border-sky-500/30 bg-sky-500/10 px-2.5 py-0.5 text-xs font-medium text-sky-300">
                    {article.category}
                  </span>
                  <span className="rounded-full border border-slate-700 bg-slate-800/80 px-2.5 py-0.5 text-[11px] text-slate-300">
                    Horizonte: {article.destrinchado?.horizonte}
                  </span>
                </div>

                <div className="flex items-center gap-3 text-xs text-slate-400">
                  <span className="font-medium text-slate-300">{article.publisher}</span>
                  <span>•</span>
                  <span>{formatDateBR(article.published_at)}</span>
                </div>
              </div>

              <div className="mb-4 flex items-start justify-between gap-4">
                <h4 className="text-base font-bold leading-snug text-white">
                  {article.title}
                </h4>
                {article.link && (
                  <a
                    href={article.link}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-700 bg-slate-800/80 px-2.5 py-1.5 text-xs font-medium text-slate-200 transition hover:border-emerald-500/50 hover:text-emerald-300"
                  >
                    Ler original
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                )}
              </div>

              {/* Dissection Box */}
              <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-800 bg-slate-950/70 p-4 md:grid-cols-3">
                <div className="space-y-1">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    1. O que aconteceu
                  </div>
                  <p className="text-xs leading-relaxed text-slate-200">
                    {article.destrinchado?.o_que_aconteceu}
                  </p>
                </div>

                <div className="space-y-1 border-t border-slate-800/80 pt-3 md:border-l md:border-t-0 md:pl-4 md:pt-0">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                    2. Impacto nos fundamentos
                  </div>
                  <p className="text-xs leading-relaxed text-slate-200">
                    {article.destrinchado?.impacto_fundamentos}
                  </p>
                </div>

                <div className="space-y-1 border-t border-slate-800/80 pt-3 md:border-l md:border-t-0 md:pl-4 md:pt-0">
                  <div className="flex items-center gap-1 text-[11px] font-bold uppercase tracking-wider text-amber-400">
                    <Eye className="h-3.5 w-3.5" />
                    <span>3. O que observar</span>
                  </div>
                  <p className="text-xs leading-relaxed text-slate-200">
                    {article.destrinchado?.o_que_observar}
                  </p>
                </div>
              </div>

              {article.signals && article.signals.length > 0 && (
                <div className="mt-3 flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] text-slate-500">Sinais na notícia:</span>
                  {article.signals.map((sig, i) => (
                    <span
                      key={`${article.id}-sig-${i}`}
                      className={`rounded px-1.5 py-0.5 font-mono text-[10px] ${
                        sig.startsWith('+')
                          ? 'bg-emerald-500/10 text-emerald-300'
                          : 'bg-rose-500/10 text-rose-300'
                      }`}
                    >
                      {sig}
                    </span>
                  ))}
                </div>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
