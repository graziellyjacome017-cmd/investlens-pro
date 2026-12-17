import { useEffect, useState } from 'react'
import {
  AlertOctagon,
  Bot,
  CheckCircle2,
  FileText,
  FileUp,
  Loader2,
  Quote,
  Send,
  ShieldAlert,
  Sparkles,
  TrendingDown,
  TrendingUp,
} from 'lucide-react'

const QUICK_AI_QUESTIONS = [
  'A empresa está realmente melhorando ou piorando conforme o último relatório?',
  'Explique se o lucro contábil está virando dinheiro real no caixa (DFC).',
  'A dívida atual preocupa considerando os juros globais e a Selic?',
  'Vale a pena investir hoje segundo Warren Buffett, Graham e Bazin?',
]

export default function ReportAuditorAndAI({ ticker, displayTicker, defaultAudit }) {
  const [audit, setAudit] = useState(defaultAudit || null)
  const [selectedFile, setSelectedFile] = useState(null)
  const [pastedText, setPastedText] = useState('')
  const [analyzingReport, setAnalyzingReport] = useState(false)
  const [reportError, setReportError] = useState('')

  const [question, setQuestion] = useState('')
  const [aiHistory, setAiHistory] = useState([])
  const [askingAI, setAskingAI] = useState(false)

  useEffect(() => {
    setAudit(defaultAudit || null)
    setSelectedFile(null)
    setPastedText('')
    setAiHistory([])
  }, [ticker, defaultAudit])

  async function handleRunReportAudit(e) {
    e.preventDefault()
    if (!selectedFile && !pastedText.trim()) {
      setReportError('Envie um arquivo PDF/TXT ou cole o texto do Release/Relatório Gerencial.')
      return
    }
    setAnalyzingReport(true)
    setReportError('')
    try {
      const form = new FormData()
      form.append('ticker', ticker)
      form.append('pasted_text', pastedText)
      if (selectedFile) {
        form.append('file', selectedFile)
      }
      const res = await fetch('/api/reports/analyze', {
        method: 'POST',
        body: form,
      })
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        throw new Error(err.detail || 'Falha ao auditar o relatório.')
      }
      const data = await res.json()
      setAudit(data)
    } catch (err) {
      setReportError(err.message)
    } finally {
      setAnalyzingReport(false)
    }
  }

  async function askQuestion(qText) {
    const cleanQ = (qText || question).trim()
    if (!cleanQ) return
    setAskingAI(true)
    setQuestion('')
    try {
      const res = await fetch('/api/ai/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ticker,
          question: cleanQ,
          report_text: pastedText || audit?.preview_text || '',
        }),
      })
      if (res.ok) {
        const data = await res.json()
        setAiHistory((prev) => [
          ...prev,
          { q: cleanQ, a: data.answer, engine: data.engine },
        ])
      }
    } finally {
      setAskingAI(false)
    }
  }

  const evoIdx = audit?.evolution_index ?? 0
  const isImproving = evoIdx >= 10
  const isDeteriorating = evoIdx <= -10

  const bannerStyles = isImproving
    ? 'border-emerald-500/40 bg-gradient-to-r from-emerald-500/15 via-slate-900/90 to-teal-500/10'
    : isDeteriorating
      ? 'border-rose-500/40 bg-gradient-to-r from-rose-500/15 via-slate-900/90 to-amber-500/10'
      : 'border-amber-500/40 bg-gradient-to-r from-amber-500/15 via-slate-900/90 to-slate-900'

  return (
    <div className="space-y-6">
      {/* 1. HERO AFFIRMATION VERDICT: ESTÁ MELHORANDO OU NÃO? */}
      {audit && (
        <div className={`rounded-2xl border p-6 shadow-xl ${bannerStyles}`}>
          <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-md bg-slate-950/80 px-2.5 py-1 font-mono text-[11px] font-bold text-slate-300">
                  FONTE: {audit.report_filename}
                </span>
                {audit.pages_read > 0 && (
                  <span className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] text-emerald-300">
                    {audit.pages_read} págs. lidas • {(audit.characters_analyzed || 0).toLocaleString('pt-BR')} caracteres
                  </span>
                )}
              </div>

              <div className="flex items-center gap-2.5">
                {isImproving ? (
                  <TrendingUp className="h-7 w-7 shrink-0 text-emerald-400" />
                ) : isDeteriorating ? (
                  <TrendingDown className="h-7 w-7 shrink-0 text-rose-400" />
                ) : (
                  <AlertOctagon className="h-7 w-7 shrink-0 text-amber-400" />
                )}
                <h3
                  className={`text-lg font-extrabold tracking-tight sm:text-xl ${
                    isImproving
                      ? 'text-emerald-300'
                      : isDeteriorating
                        ? 'text-rose-300'
                        : 'text-amber-300'
                  }`}
                >
                  {audit.verdict_affirmation}
                </h3>
              </div>

              <p className="max-w-3xl text-xs leading-relaxed text-slate-200">
                {audit.executive_conclusion}
              </p>
            </div>

            {/* Evolution Index Meter (-100 to +100) */}
            <div className="shrink-0 rounded-2xl border border-slate-700/80 bg-slate-950/85 px-6 py-4 text-center">
              <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                Índice de Evolução Operacional
              </div>
              <div
                className={`my-1 font-mono text-3xl font-extrabold ${
                  evoIdx >= 10
                    ? 'text-emerald-400'
                    : evoIdx <= -10
                      ? 'text-rose-400'
                      : 'text-amber-400'
                }`}
              >
                {evoIdx > 0 ? `+${evoIdx}` : evoIdx}
                <span className="text-sm font-normal text-slate-500"> / 100</span>
              </div>
              <div className="text-[10px] text-slate-400">
                Escala de -100 (Deterioração) a +100 (Expansão)
              </div>
            </div>
          </div>

          {/* 6 Analytical Axes Bidirectional Bars */}
          <div className="mt-6 grid grid-cols-1 gap-3 border-t border-slate-800/80 pt-5 md:grid-cols-2 lg:grid-cols-3">
            {audit.axes.map((ax) => {
              const sc = ax.score
              const posWidth = sc > 0 ? Math.min(50, sc / 2) : 0
              const negWidth = sc < 0 ? Math.min(50, Math.abs(sc) / 2) : 0
              return (
                <div
                  key={ax.name}
                  className="rounded-xl border border-slate-800 bg-slate-950/75 p-3.5"
                >
                  <div className="mb-1.5 flex items-center justify-between gap-2 text-xs">
                    <span className="font-bold text-white">{ax.name}</span>
                    <span
                      className={`font-mono font-bold ${
                        sc >= 10
                          ? 'text-emerald-400'
                          : sc <= -10
                            ? 'text-rose-400'
                            : 'text-amber-300'
                      }`}
                    >
                      {sc > 0 ? `+${sc}` : sc}
                    </span>
                  </div>
                  {/* Centered zero bar */}
                  <div className="relative mb-2 h-2 w-full overflow-hidden rounded-full bg-slate-800">
                    <div className="absolute left-1/2 top-0 h-full w-0.5 bg-slate-500" />
                    {sc > 0 && (
                      <div
                        className="absolute top-0 h-full rounded-r-full bg-emerald-500"
                        style={{ left: '50%', width: `${posWidth}%` }}
                      />
                    )}
                    {sc < 0 && (
                      <div
                        className="absolute top-0 h-full rounded-l-full bg-rose-500"
                        style={{ left: `${50 - negWidth}%`, width: `${negWidth}%` }}
                      />
                    )}
                  </div>
                  <p className="text-[11px] leading-snug text-slate-400">{ax.detail}</p>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* 2. UPLOAD ANY REPORT (PDF / RELEASE / FII MANAGERIAL REPORT / PASTED TEXT) */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
          <div className="mb-3 flex items-center gap-2 text-sm font-extrabold text-white">
            <FileUp className="h-4 w-4 text-emerald-400" />
            <span>Enviar Qualquer Relatório de {displayTicker} (PDF, ITR, DFP, Release, FII)</span>
          </div>
          <p className="mb-4 text-xs text-slate-400">
            Suba o PDF oficial divulgado pela empresa/gestora (ou cole o texto do fato relevante/balanço). O motor forense lê todas as páginas, extrai KPIs, detecta red flags contábeis e cruza com o balanço anterior para afirmar se melhorou ou piorou.
          </p>

          <form onSubmit={handleRunReportAudit} className="space-y-3">
            <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-700 bg-slate-950/60 px-4 py-5 text-center transition hover:border-emerald-500/60 hover:bg-slate-950">
              <FileText className="mb-1.5 h-6 w-6 text-emerald-400" />
              <span className="text-xs font-bold text-slate-200">
                {selectedFile
                  ? `Arquivo selecionado: ${selectedFile.name}`
                  : 'Clique para selecionar um PDF, TXT, CSV ou MD (até 25 MB)'}
              </span>
              <span className="mt-0.5 text-[11px] text-slate-500">
                Suporta Release Trimestral (1T–4T), DFP Anual, 10-Q/10-K e Relatório Gerencial de FII
              </span>
              <input
                type="file"
                accept=".pdf,.txt,.md,.csv"
                onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                className="hidden"
              />
            </label>

            <textarea
              rows={4}
              value={pastedText}
              onChange={(e) => setPastedText(e.target.value)}
              placeholder="Ou cole aqui trechos do Release de Resultados, Fato Relevante, Guidance ou Carta do Gestor..."
              className="w-full rounded-xl border border-slate-700 bg-slate-950 p-3 text-xs text-slate-200 placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
            />

            {reportError && <p className="text-xs text-rose-400">{reportError}</p>}

            <div className="flex items-center gap-2">
              <button
                type="submit"
                disabled={analyzingReport}
                className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl bg-emerald-500 px-4 py-2.5 text-xs font-extrabold text-slate-950 shadow-lg shadow-emerald-500/15 transition hover:bg-emerald-400 disabled:opacity-50"
              >
                {analyzingReport ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Lendo páginas e cruzando com último balanço...
                  </>
                ) : (
                  <>
                    <Sparkles className="h-4 w-4" />
                    Auditar Relatório & Afirmar Evolução
                  </>
                )}
              </button>
              {audit?.has_custom_report && (
                <button
                  type="button"
                  onClick={() => {
                    setSelectedFile(null)
                    setPastedText('')
                    setAudit(defaultAudit)
                  }}
                  className="rounded-xl border border-slate-700 bg-slate-800 px-3 py-2.5 text-xs font-semibold text-slate-300 hover:bg-slate-700"
                >
                  Limpar
                </button>
              )}
            </div>
          </form>

          {/* Forensic Findings from Uploaded Document */}
          {audit?.has_custom_report && (
            <div className="mt-5 space-y-3 border-t border-slate-800 pt-4">
              {audit.extracted_kpis?.length > 0 && (
                <div>
                  <div className="mb-1.5 text-[11px] font-bold uppercase tracking-wider text-sky-400">
                    Números & KPIs Extraídos do Documento
                  </div>
                  <div className="space-y-1.5">
                    {audit.extracted_kpis.map((k, idx) => (
                      <div
                        key={`kpi-${idx}`}
                        className="rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-1.5 text-xs"
                      >
                        <strong className="text-sky-300">{k.kpi}: </strong>
                        <span className="font-mono text-slate-200">{k.excerpt}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-3">
                  <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-bold text-emerald-400">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    <span>Sinais de Melhoria ({audit.catalysts_found?.length || 0})</span>
                  </div>
                  {audit.catalysts_found?.length > 0 ? (
                    <ul className="space-y-1 text-[11px] text-slate-200">
                      {audit.catalysts_found.map((c, i) => (
                        <li key={`cat-${i}`}>• {c}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-[11px] text-slate-500">Nenhum catalisador textual explícito.</p>
                  )}
                </div>

                <div className="rounded-xl border border-rose-500/20 bg-rose-500/5 p-3">
                  <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-bold text-rose-400">
                    <ShieldAlert className="h-3.5 w-3.5" />
                    <span>Alertas Forenses / Red Flags ({audit.red_flags_found?.length || 0})</span>
                  </div>
                  {audit.red_flags_found?.length > 0 ? (
                    <ul className="space-y-1 text-[11px] text-slate-200">
                      {audit.red_flags_found.map((r, i) => (
                        <li key={`rf-${i}`}>• {r}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-[11px] text-slate-500">Nenhuma red flag contábil grave detectada.</p>
                  )}
                </div>
              </div>

              {audit.verbatim_quotes?.length > 0 && (
                <div>
                  <div className="mb-1.5 flex items-center gap-1 text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    <Quote className="h-3.5 w-3.5" />
                    <span>Trechos Quantitativos Chave do Relatório</span>
                  </div>
                  <div className="space-y-1.5">
                    {audit.verbatim_quotes.map((qt, i) => (
                      <blockquote
                        key={`qt-${i}`}
                        className="rounded-lg border-l-2 border-emerald-500 bg-slate-950/70 px-3 py-2 text-[11px] italic text-slate-300"
                      >
                        "{qt}"
                      </blockquote>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* 3. INTERACTIVE FOCUSED FINANCIAL AI ANALYST */}
        <div className="flex flex-col justify-between rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
          <div>
            <div className="mb-1 flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-extrabold text-white">
                <Bot className="h-4 w-4 text-cyan-400" />
                <span>IA Analista CNPI — Focada em Balanços, Macro & Relatórios</span>
              </div>
              <span className="rounded border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 font-mono text-[10px] font-bold text-cyan-300">
                GROUNDED 100% REAL
              </span>
            </div>
            <p className="mb-4 text-xs text-slate-400">
              Pergunte qualquer coisa sobre {displayTicker}: evolução do último balanço, qualidade do caixa, dívida vs juros mundiais, valuation de Buffett/Graham ou sobre o PDF enviado.
            </p>

            {/* Quick Prompt Chips */}
            <div className="mb-4 flex flex-wrap gap-1.5">
              {QUICK_AI_QUESTIONS.map((qText) => (
                <button
                  key={qText}
                  type="button"
                  disabled={askingAI}
                  onClick={() => askQuestion(qText)}
                  className="rounded-xl border border-slate-800 bg-slate-950/80 px-2.5 py-1.5 text-left text-[11px] text-slate-300 transition hover:border-cyan-500/40 hover:text-cyan-300 disabled:opacity-50"
                >
                  {qText}
                </button>
              ))}
            </div>

            {/* Conversation Output */}
            <div className="max-h-96 space-y-3 overflow-y-auto pr-1">
              {aiHistory.length === 0 && !askingAI && (
                <div className="rounded-xl border border-dashed border-slate-800 py-10 text-center text-xs text-slate-500">
                  Clique em uma pergunta acima ou digite sua dúvida abaixo para uma análise cruzada de {displayTicker}.
                </div>
              )}

              {aiHistory.map((turn, idx) => (
                <div key={`turn-${idx}`} className="space-y-2">
                  <div className="ml-8 rounded-xl bg-emerald-500/15 px-3.5 py-2 text-xs font-semibold text-emerald-200">
                    {turn.q}
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-slate-950/85 p-3.5 text-xs leading-relaxed text-slate-200">
                    <div className="mb-1.5 font-mono text-[10px] text-cyan-400">
                      {turn.engine}
                    </div>
                    <div className="whitespace-pre-line">{turn.a}</div>
                  </div>
                </div>
              ))}

              {askingAI && (
                <div className="flex items-center gap-2 rounded-xl border border-slate-800 bg-slate-950/70 p-3.5 text-xs text-cyan-300">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Cruzando DRE, Balanço Patrimonial, DFC e cenário macro mundial...</span>
                </div>
              )}
            </div>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault()
              askQuestion(question)
            }}
            className="mt-4 flex items-center gap-2 border-t border-slate-800 pt-3"
          >
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder={`Pergunte sobre o balanço ou relatório de ${displayTicker}...`}
              className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2 text-xs text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={askingAI || !question.trim()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-500 px-3.5 py-2 text-xs font-bold text-slate-950 transition hover:bg-cyan-400 disabled:opacity-40"
            >
              <Send className="h-3.5 w-3.5" />
              Perguntar
            </button>
          </form>
        </div>
      </div>
    </div>
  )
}
