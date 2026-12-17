import { useState } from 'react'
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  FileSpreadsheet,
  Info,
  Sparkles,
} from 'lucide-react'
import {
  formatCompactNumber,
  formatCurrency,
  formatDateBR,
  formatPct,
} from '../utils/formatters'

function FinChartTooltip({ active, payload, label, currency }) {
  if (!active || !payload || !payload.length) return null
  const item = payload[0]?.payload
  return (
    <div className="rounded-xl border border-slate-700 bg-slate-900/95 p-3 text-xs shadow-2xl">
      <div className="mb-1.5 font-mono font-bold text-white">
        {label} <span className="text-slate-400">({item.date})</span>
      </div>
      <div className="space-y-1">
        <div className="flex justify-between gap-4">
          <span className="text-sky-400">Receita Líquida:</span>
          <span className="font-mono font-semibold text-white">
            {formatCompactNumber(item.revenue, currency)}
          </span>
        </div>
        {item.ebitda !== null && (
          <div className="flex justify-between gap-4">
            <span className="text-violet-400">EBITDA:</span>
            <span className="font-mono font-semibold text-violet-200">
              {formatCompactNumber(item.ebitda, currency)}
            </span>
          </div>
        )}
        <div className="flex justify-between gap-4">
          <span className="text-emerald-400">Lucro Líquido:</span>
          <span className="font-mono font-semibold text-emerald-300">
            {formatCompactNumber(item.net_income, currency)}
          </span>
        </div>
        {item.net_margin_pct !== null && (
          <div className="flex justify-between gap-4 border-t border-slate-800 pt-1">
            <span className="text-amber-400">Margem Líquida:</span>
            <span className="font-mono font-bold text-amber-300">
              {formatPct(item.net_margin_pct)}
            </span>
          </div>
        )}
      </div>
    </div>
  )
}

export default function FinancialStatementsPanel({
  statements,
  currency,
  assetClass,
  displayTicker,
}) {
  const [freq, setFreq] = useState('quarterly')

  if (!statements || (!statements.quarterly?.length && !statements.annual?.length)) {
    return (
      <div className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-10 text-center">
        <FileSpreadsheet className="mx-auto mb-3 h-9 w-9 text-slate-500" />
        <h3 className="text-base font-bold text-white">
          Demonstrativos Contábeis Corporativos não aplicáveis para {displayTicker} ({assetClass})
        </h3>
        <p className="mx-auto mt-1 max-w-lg text-xs text-slate-400">
          {assetClass === 'FII'
            ? 'Fundos Imobiliários são avaliados por distribuição de caixa mensal, P/VP patrimonial e relatórios gerenciais de rendimentos (veja o gráfico de proventos de 12 meses na aba Análise).'
            : 'Este ativo não reporta DRE/Balanço corporativo padronizado.'}
        </p>
      </div>
    )
  }

  const seriesMap = {
    quarterly: statements.quarterly || [],
    semiannual: statements.semiannual || [],
    annual: statements.annual || [],
  }
  const activeSeries =
    seriesMap[freq].length > 0
      ? seriesMap[freq]
      : statements.annual?.length
        ? statements.annual
        : statements.quarterly

  const diag = statements.latest_diagnosis
  const cal = statements.earnings_calendar || {}

  const tableRows = [
    { section: 'DRE — Demonstração de Resultados' },
    { label: 'Receita Líquida', key: 'revenue', fmt: 'money' },
    { label: 'Lucro Bruto', key: 'gross_profit', fmt: 'money' },
    { label: 'Margem Bruta (%)', key: 'gross_margin_pct', fmt: 'pct' },
    { label: 'EBITDA', key: 'ebitda', fmt: 'money' },
    { label: 'Margem EBITDA (%)', key: 'ebitda_margin_pct', fmt: 'pct' },
    { label: 'EBIT (Lucro Operacional)', key: 'ebit', fmt: 'money' },
    { label: 'Lucro Líquido', key: 'net_income', fmt: 'money', highlight: true },
    { label: 'Margem Líquida (%)', key: 'net_margin_pct', fmt: 'pct' },
    { section: 'Balanço Patrimonial & Solidez' },
    { label: 'Caixa & Equivalentes', key: 'cash', fmt: 'money' },
    { label: 'Dívida Bruta Total', key: 'total_debt', fmt: 'money' },
    { label: 'Dívida Líquida (Caixa Líq. se < 0)', key: 'net_debt', fmt: 'money' },
    { label: 'Patrimônio Líquido', key: 'equity', fmt: 'money' },
    { section: 'DFC — Fluxo de Caixa' },
    { label: 'Caixa Operacional (FCO)', key: 'operating_cf', fmt: 'money' },
    { label: 'Capex (Investimentos)', key: 'capex', fmt: 'money' },
    { label: 'Fluxo de Caixa Livre (FCF)', key: 'free_cash_flow', fmt: 'money', highlight: true },
  ]

  return (
    <div className="space-y-6">
      {/* Earnings Calendar & Next Release Banner */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="rounded-2xl border border-sky-500/25 bg-sky-500/10 p-5 lg:col-span-1">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-sky-300">
            <CalendarClock className="h-4 w-4" />
            <span>Agenda de Balanços & Proventos</span>
          </div>
          <div className="mt-3 space-y-2.5 text-xs">
            <div className="flex items-center justify-between rounded-xl bg-slate-950/60 px-3 py-2">
              <span className="text-slate-400">Próxima Divulgação:</span>
              <span className="font-mono font-bold text-white">
                {cal.next_earnings_date ? formatDateBR(cal.next_earnings_date) : 'A confirmar'}
              </span>
            </div>
            {cal.eps_estimate_avg !== null && cal.eps_estimate_avg !== undefined && (
              <div className="flex items-center justify-between rounded-xl bg-slate-950/60 px-3 py-2">
                <span className="text-slate-400">LPA Esperado (Consenso):</span>
                <span className="font-mono font-bold text-emerald-300">
                  {formatCurrency(cal.eps_estimate_avg, currency)}
                </span>
              </div>
            )}
            {cal.revenue_estimate_avg !== null && cal.revenue_estimate_avg !== undefined && (
              <div className="flex items-center justify-between rounded-xl bg-slate-950/60 px-3 py-2">
                <span className="text-slate-400">Receita Esperada:</span>
                <span className="font-mono font-bold text-sky-300">
                  {formatCompactNumber(cal.revenue_estimate_avg, currency)}
                </span>
              </div>
            )}
            {cal.ex_dividend_date && (
              <div className="flex items-center justify-between rounded-xl bg-slate-950/60 px-3 py-2">
                <span className="text-slate-400">Última/Próx. Data-Ex:</span>
                <span className="font-mono text-slate-200">
                  {formatDateBR(cal.ex_dividend_date)}
                </span>
              </div>
            )}
          </div>
        </div>

        {/* Automated Latest Balance Sheet Dissection */}
        {diag?.has_statements && (
          <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5 lg:col-span-2">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-emerald-400">
                <Sparkles className="h-4 w-4" />
                <span>{diag.headline}</span>
              </div>
              <div className="flex flex-wrap gap-1.5 font-mono text-[11px]">
                {diag.highlights?.revenue_yoy_pct !== null &&
                  diag.highlights?.revenue_yoy_pct !== undefined && (
                    <span className="rounded-md bg-slate-800 px-2 py-0.5 text-slate-200">
                      Receita YoY: {formatPct(diag.highlights.revenue_yoy_pct, true)}
                    </span>
                  )}
                {diag.highlights?.net_income_yoy_pct !== null &&
                  diag.highlights?.net_income_yoy_pct !== undefined && (
                    <span className="rounded-md bg-slate-800 px-2 py-0.5 text-emerald-300">
                      Lucro YoY: {formatPct(diag.highlights.net_income_yoy_pct, true)}
                    </span>
                  )}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              {diag.bullets.map((b, i) => (
                <div
                  key={`diag-${i}`}
                  className="rounded-xl border border-slate-800 bg-slate-950/65 p-3"
                >
                  <div className="mb-1 flex items-center gap-1.5 text-[11px] font-bold">
                    {b.tone === 'positive' ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                    ) : b.tone === 'negative' ? (
                      <AlertTriangle className="h-3.5 w-3.5 text-rose-400" />
                    ) : (
                      <Info className="h-3.5 w-3.5 text-sky-400" />
                    )}
                    <span
                      className={
                        b.tone === 'positive'
                          ? 'text-emerald-300'
                          : b.tone === 'negative'
                            ? 'text-rose-300'
                            : 'text-sky-300'
                      }
                    >
                      {b.topic}
                    </span>
                  </div>
                  <p className="text-xs leading-relaxed text-slate-300">{b.text}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Period Selector & Financial Evolution Chart */}
      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-white">
              Evolução de Resultados — Receita, EBITDA, Lucro & Margens
            </h3>
            <p className="text-xs text-slate-400">
              Alterne entre relatórios Trimestrais (1T–4T), Semestrais (1S–2S) e Anuais
            </p>
          </div>

          <div className="flex items-center gap-1 rounded-xl border border-slate-800 bg-slate-950 p-1">
            {[
              { id: 'quarterly', label: 'Trimestral (1T–4T)', count: statements.quarterly?.length || 0 },
              { id: 'semiannual', label: 'Semestral (1S–2S)', count: statements.semiannual?.length || 0 },
              { id: 'annual', label: 'Anual (Exercícios)', count: statements.annual?.length || 0 },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                disabled={tab.count === 0}
                onClick={() => setFreq(tab.id)}
                className={`rounded-lg px-3 py-1.5 text-xs font-bold transition disabled:opacity-40 ${
                  freq === tab.id
                    ? 'bg-emerald-500 text-slate-950'
                    : 'text-slate-400 hover:bg-slate-800 hover:text-white'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={activeSeries} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
              <XAxis
                dataKey="label"
                tick={{ fill: '#94a3b8', fontSize: 11 }}
                tickLine={false}
                axisLine={false}
              />
              <YAxis
                yAxisId="money"
                tick={{ fill: '#64748b', fontSize: 11 }}
                tickLine={false}
                axisLine={false}
                tickFormatter={(v) => formatCompactNumber(v, '').trim()}
              />
              <YAxis
                yAxisId="pct"
                orientation="right"
                tick={{ fill: '#f59e0b', fontSize: 11 }}
                tickLine={false}
                axisLine={false}
                tickFormatter={(v) => `${v}%`}
              />
              <Tooltip content={<FinChartTooltip currency={currency} />} />
              <Legend wrapperStyle={{ fontSize: '12px' }} />
              <Bar
                yAxisId="money"
                dataKey="revenue"
                name="Receita Líquida"
                fill="#38bdf8"
                radius={[4, 4, 0, 0]}
              />
              <Bar
                yAxisId="money"
                dataKey="ebitda"
                name="EBITDA"
                fill="#8b5cf6"
                radius={[4, 4, 0, 0]}
              />
              <Bar
                yAxisId="money"
                dataKey="net_income"
                name="Lucro Líquido"
                fill="#10b981"
                radius={[4, 4, 0, 0]}
              />
              <Line
                yAxisId="pct"
                type="monotone"
                dataKey="net_margin_pct"
                name="Margem Líquida (%)"
                stroke="#f59e0b"
                strokeWidth={2.2}
                dot={{ r: 3.5 }}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Complete Accounting Table (DRE + Balance Sheet + Cash Flow) */}
      <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
        <div className="mb-4">
          <h3 className="text-sm font-bold text-white">
            Demonstrativos Contábeis Completos ({freq === 'quarterly' ? 'Trimestral' : freq === 'semiannual' ? 'Semestral' : 'Anual'})
          </h3>
          <p className="text-xs text-slate-400">
            Valores oficiais reportados em {currency} • DRE, Balanço Patrimonial e Fluxo de Caixa
          </p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[680px] text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="py-2.5 pr-4">Linha Contábil</th>
                {activeSeries.map((col) => (
                  <th key={col.date + col.label} className="py-2.5 px-3 text-right font-mono">
                    <div className="font-bold text-white">{col.label}</div>
                    <div className="text-[10px] font-normal text-slate-500">{col.date}</div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {tableRows.map((row, idx) => {
                if (row.section) {
                  return (
                    <tr key={`sec-${idx}`} className="bg-slate-950/70">
                      <td
                        colSpan={activeSeries.length + 1}
                        className="py-2 px-2 text-[11px] font-extrabold uppercase tracking-wider text-emerald-400"
                      >
                        {row.section}
                      </td>
                    </tr>
                  )
                }
                return (
                  <tr
                    key={row.key}
                    className={`hover:bg-slate-800/40 ${
                      row.highlight ? 'bg-emerald-500/5 font-semibold' : ''
                    }`}
                  >
                    <td className="py-2.5 pr-4 text-slate-200">{row.label}</td>
                    {activeSeries.map((col) => {
                      const val = col[row.key]
                      const isNeg = typeof val === 'number' && val < 0
                      return (
                        <td
                          key={`${row.key}-${col.date}-${col.label}`}
                          className={`py-2.5 px-3 text-right font-mono ${
                            isNeg
                              ? 'text-rose-300'
                              : row.highlight
                                ? 'font-bold text-emerald-300'
                                : 'text-slate-200'
                          }`}
                        >
                          {row.fmt === 'pct'
                            ? formatPct(val)
                            : formatCompactNumber(val, currency)}
                        </td>
                      )
                    })}
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
