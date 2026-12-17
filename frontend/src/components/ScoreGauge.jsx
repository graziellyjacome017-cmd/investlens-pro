import { getVerdictStyles } from '../utils/formatters'

export default function ScoreGauge({ scoring }) {
  const { overall_score, verdict, verdict_color, verdict_summary, pillars, profiles } = scoring
  const styles = getVerdictStyles(verdict_color)

  const radius = 54
  const circumference = 2 * Math.PI * radius
  const dashOffset = circumference - (overall_score / 100) * circumference

  return (
    <div className="rounded-2xl border border-slate-800/80 bg-slate-900/70 p-6 backdrop-blur-sm">
      <div className="flex flex-col gap-6 lg:flex-row lg:items-center">
        {/* Gauge */}
        <div className="flex items-center gap-5">
          <div className="relative flex h-32 w-32 shrink-0 items-center justify-center">
            <svg className="h-32 w-32 -rotate-90" viewBox="0 0 128 128">
              <circle
                cx="64"
                cy="64"
                r={radius}
                stroke="#1e293b"
                strokeWidth="10"
                fill="none"
              />
              <circle
                cx="64"
                cy="64"
                r={radius}
                stroke={styles.stroke}
                strokeWidth="10"
                strokeLinecap="round"
                fill="none"
                strokeDasharray={circumference}
                strokeDashoffset={dashOffset}
                className="transition-all duration-700 ease-out"
              />
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span className="font-mono text-3xl font-extrabold text-white">
                {overall_score}
              </span>
              <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                de 100
              </span>
            </div>
          </div>

          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`inline-flex items-center rounded-full border px-3 py-1 text-xs font-bold uppercase tracking-wide ${styles.badge}`}
              >
                {verdict}
              </span>
            </div>
            <p className="max-w-sm text-sm leading-relaxed text-slate-300">
              {verdict_summary}
            </p>
            <div className="flex flex-wrap gap-1.5 pt-1">
              {profiles.map((p) => (
                <span
                  key={p}
                  className="rounded-md border border-slate-700/70 bg-slate-800/80 px-2 py-0.5 text-[11px] font-medium text-slate-300"
                >
                  {p}
                </span>
              ))}
            </div>
          </div>
        </div>

        {/* 5 Pillars */}
        <div className="flex-1 space-y-2.5 border-t border-slate-800 pt-4 lg:border-l lg:border-t-0 lg:pl-6 lg:pt-0">
          <div className="mb-1 flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-400">
            <span>Pilares da Nota (Parâmetros Reais)</span>
            <span>Peso</span>
          </div>
          {pillars.map((pillar) => {
            const barColor =
              pillar.score >= 70
                ? 'bg-emerald-500'
                : pillar.score >= 50
                  ? 'bg-amber-500'
                  : 'bg-rose-500'
            return (
              <div key={pillar.name} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-slate-200">{pillar.name}</span>
                  <div className="flex items-center gap-2 font-mono">
                    <span className="font-semibold text-white">{pillar.score}/100</span>
                    <span className="w-8 text-right text-slate-500">{pillar.weight}</span>
                  </div>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${barColor}`}
                    style={{ width: `${pillar.score}%` }}
                  />
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
