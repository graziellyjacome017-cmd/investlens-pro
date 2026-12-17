import { Award, BookOpen, CheckCircle2, ShieldCheck, Sparkles, XCircle } from 'lucide-react'
import { formatCompactNumber, formatCurrency, formatPct } from '../utils/formatters'

function ValuationCard({ title, author, targetPrice, secondaryLabel, secondaryValue, currentPrice, currency, badgeColor }) {
  const hasPrice = targetPrice !== null && targetPrice !== undefined && targetPrice > 0
  const upside =
    hasPrice && currentPrice && currentPrice > 0
      ? ((targetPrice - currentPrice) / currentPrice) * 100
      : null

  return (
    <div className="flex flex-col justify-between rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5 transition hover:border-slate-700">
      <div>
        <div className="mb-2 flex items-center justify-between gap-2">
          <span className={`rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${badgeColor}`}>
            {author}
          </span>
          {upside !== null && (
            <span
              className={`rounded-full px-2 py-0.5 font-mono text-[11px] font-bold ${
                upside >= 15
                  ? 'bg-emerald-500/15 text-emerald-300'
                  : upside >= 0
                    ? 'bg-sky-500/15 text-sky-300'
                    : 'bg-rose-500/15 text-rose-300'
              }`}
            >
              {upside >= 0 ? `Margem +${upside.toFixed(1)}%` : `${upside.toFixed(1)}% vs atual`}
            </span>
          )}
        </div>
        <h4 className="text-xs font-semibold text-slate-400">{title}</h4>
        <div className="my-2 font-mono text-2xl font-extrabold text-white">
          {hasPrice ? formatCurrency(targetPrice, currency) : 'N/A'}
        </div>
      </div>
      {secondaryLabel && (
        <div className="mt-2 flex items-center justify-between border-t border-slate-800/80 pt-2.5 text-[11px]">
          <span className="text-slate-400">{secondaryLabel}</span>
          <span className="font-mono font-semibold text-slate-200">{secondaryValue}</span>
        </div>
      )}
    </div>
  )
}

function ChecklistCard({ title, subtitle, passedCount, totalCount, checks, accentCls }) {
  const pct = totalCount > 0 ? Math.round((passedCount / totalCount) * 100) : 0
  return (
    <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <h4 className={`text-sm font-extrabold ${accentCls}`}>{title}</h4>
          <p className="text-xs text-slate-400">{subtitle}</p>
        </div>
        <div className="shrink-0 rounded-xl border border-slate-700 bg-slate-950 px-3 py-1.5 text-right">
          <div className="font-mono text-sm font-extrabold text-white">
            {passedCount}/{totalCount}
          </div>
          <div className="text-[10px] text-slate-400">{pct}% aprovado</div>
        </div>
      </div>

      <div className="mb-4 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
        <div
          className={`h-full rounded-full transition-all ${
            pct >= 70 ? 'bg-emerald-500' : pct >= 45 ? 'bg-amber-500' : 'bg-rose-500'
          }`}
          style={{ width: `${pct}%` }}
        />
      </div>

      <ul className="space-y-2">
        {checks.map((c, idx) => (
          <li
            key={`${title}-${idx}`}
            className="flex items-center justify-between gap-3 rounded-xl border border-slate-800/70 bg-slate-950/60 px-3 py-2 text-xs"
          >
            <div className="flex items-center gap-2">
              {c.passed ? (
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
              ) : (
                <XCircle className="h-4 w-4 shrink-0 text-rose-400/80" />
              )}
              <span className={c.passed ? 'text-slate-200' : 'text-slate-400'}>
                {c.rule}
              </span>
            </div>
            <span
              className={`shrink-0 font-mono font-bold ${
                c.passed ? 'text-emerald-300' : 'text-slate-400'
              }`}
            >
              {c.value}
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export default function MastersPanel({ masters, price, currency, assetClass, displayTicker }) {
  if (!masters) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
        Modelos dos Mestres indisponíveis para este ativo.
      </div>
    )
  }

  const { graham, buffett, bazin_barsi, lynch_greenblatt, piotroski } = masters

  return (
    <div className="space-y-6">
      {/* Header Explanation */}
      <div className="rounded-2xl border border-emerald-500/20 bg-gradient-to-r from-emerald-500/10 via-slate-900/80 to-sky-500/10 p-5">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-emerald-400">
              <BookOpen className="h-4 w-4" />
              <span>Escola Fundamentalista — Valuation dos Grandes Mestres ({displayTicker})</span>
            </div>
            <p className="mt-1 text-xs leading-relaxed text-slate-300">
              Cálculo em tempo real aplicando as fórmulas originais de <strong>Benjamin Graham</strong> (Valor Patrimonial & Lucros),{' '}
              <strong>Warren Buffett</strong> (Fluxo de Caixa Descontado / Owner Earnings & Fosso Competitivo),{' '}
              <strong>Décio Bazin / Luiz Barsi</strong> (Preço Teto por Dividendos de 3 anos),{' '}
              <strong>Peter Lynch</strong> (PEGY) e <strong>Piotroski F-Score</strong>.
            </p>
          </div>
          <div className="shrink-0 rounded-xl border border-slate-700 bg-slate-950/80 px-4 py-2.5 text-right">
            <div className="text-[10px] uppercase text-slate-400">Cotação Atual de Mercado</div>
            <div className="font-mono text-xl font-extrabold text-white">
              {formatCurrency(price, currency)}
            </div>
          </div>
        </div>
      </div>

      {/* 4 Valuation Price Targets */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <ValuationCard
          author="Benjamin Graham"
          title="Preço Justo Clássico √(22,5 × LPA × VPA)"
          targetPrice={graham.fair_price_classic}
          currentPrice={price}
          currency={currency}
          secondaryLabel="Fórmula Revisada (Crescimento)"
          secondaryValue={formatCurrency(graham.fair_price_growth, currency)}
          badgeColor="border-amber-500/40 bg-amber-500/15 text-amber-300"
        />

        <ValuationCard
          author="Warren Buffett (DCF)"
          title="Valor Intrínseco (Owner Earnings 10a)"
          targetPrice={buffett.intrinsic_value_dcf}
          currentPrice={price}
          currency={currency}
          secondaryLabel="Teto c/ Margem Seg. 25%"
          secondaryValue={formatCurrency(buffett.buy_ceiling_25pct_mos, currency)}
          badgeColor="border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
        />

        <ValuationCard
          author="Décio Bazin (6%)"
          title="Preço Teto Dividendos (12 Meses)"
          targetPrice={bazin_barsi.ceiling_6pct_12m}
          currentPrice={price}
          currency={currency}
          secondaryLabel="Teto Média 3 Anos (6%)"
          secondaryValue={formatCurrency(bazin_barsi.ceiling_6pct_3y_avg, currency)}
          badgeColor="border-sky-500/40 bg-sky-500/15 text-sky-300"
        />

        <ValuationCard
          author="Luiz Barsi (8%)"
          title="Preço Teto Conservador (DY 8% a.a.)"
          targetPrice={bazin_barsi.ceiling_8pct_barsi}
          currentPrice={price}
          currency={currency}
          secondaryLabel="Payout Ratio Atual"
          secondaryValue={formatPct(bazin_barsi.payout_pct)}
          badgeColor="border-violet-500/40 bg-violet-500/15 text-violet-300"
        />
      </div>

      {/* Lynch, Greenblatt & Buffett DCF Assumptions Bar */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-slate-800/80 bg-slate-900/70 p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-cyan-300">Peter Lynch — PEGY Ratio</span>
            <Sparkles className="h-4 w-4 text-cyan-400" />
          </div>
          <div className="my-1.5 font-mono text-xl font-extrabold text-white">
            {lynch_greenblatt.pegy_ratio !== null ? `${lynch_greenblatt.pegy_ratio}x` : 'N/A'}
          </div>
          <p className="text-[11px] text-slate-400">
            Status: <strong className="text-slate-200">{lynch_greenblatt.lynch_verdict}</strong> • P/L dividido por (Crescimento + DY). Abaixo de 1,0x indica crescimento barato.
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-slate-900/70 p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-emerald-300">Joel Greenblatt — Magic Formula</span>
            <Award className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="my-1.5 flex items-baseline gap-3 font-mono">
            <div>
              <span className="text-[10px] text-slate-400">EY (EBIT/EV): </span>
              <span className="text-lg font-extrabold text-white">
                {formatPct(lynch_greenblatt.earnings_yield_pct)}
              </span>
            </div>
            <div>
              <span className="text-[10px] text-slate-400">ROIC: </span>
              <span className="text-lg font-extrabold text-emerald-300">
                {formatPct(lynch_greenblatt.roic_pct)}
              </span>
            </div>
          </div>
          <p className="text-[11px] text-slate-400">
            Combina empresas baratas (alto Earnings Yield) com negócios excelentes (alto ROIC).
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-slate-900/70 p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-amber-300">Premissas DCF Buffett</span>
            <ShieldCheck className="h-4 w-4 text-amber-400" />
          </div>
          <div className="my-1.5 font-mono text-sm font-bold text-white">
            Owner Earnings: {formatCompactNumber(buffett.owner_earnings, currency)}
          </div>
          <p className="text-[11px] text-slate-400">
            Desconto WACC: <strong className="text-slate-200">{buffett.discount_rate_pct}% a.a.</strong> • Cresc. projetado: <strong className="text-slate-200">{buffett.assumed_growth_pct}% a.a.</strong> (Perpetuidade 3,5%).
          </p>
        </div>
      </div>

      {/* Main Checklists: Buffett vs Graham */}
      {assetClass !== 'ETF' && assetClass !== 'Cripto' && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <ChecklistCard
            title="Checklist Warren Buffett — Moat & Qualidade"
            subtitle="Avalia fosso competitivo durável, retorno sobre capital investido, margens e baixa necessidade de Capex."
            passedCount={buffett.passed_count}
            totalCount={buffett.total_count}
            checks={buffett.checks}
            accentCls="text-emerald-400"
          />

          <ChecklistCard
            title="Checklist Benjamin Graham — O Investidor Inteligente"
            subtitle="Avalia margem de segurança patrimonial, solidez de liquidez e múltiplos descontados."
            passedCount={graham.passed_count}
            totalCount={graham.total_count}
            checks={graham.checks}
            accentCls="text-amber-400"
          />
        </div>
      )}

      {/* Bazin & Piotroski F-Score */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <ChecklistCard
          title="Checklist Décio Bazin & Luiz Barsi — Carteira Previdenciária"
          subtitle="Foco em geração de renda passiva constante com piso de 6% a.a. em dólar/moeda forte e dívida saudável."
          passedCount={bazin_barsi.passed_count}
          totalCount={bazin_barsi.total_count}
          checks={bazin_barsi.checks}
          accentCls="text-sky-400"
        />

        {piotroski && piotroski.score !== null && (
          <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5">
            <div className="mb-4 flex items-start justify-between gap-3">
              <div>
                <h4 className="text-sm font-extrabold text-violet-400">
                  Piotroski F-Score Contábil (Saúde nos Balanços)
                </h4>
                <p className="text-xs text-slate-400">
                  9 testes rigorosos comparando a evolução contábil entre os últimos dois exercícios anuais.
                </p>
              </div>
              <div className="shrink-0 rounded-xl border border-slate-700 bg-slate-950 px-3 py-1.5 text-right">
                <div className="font-mono text-sm font-extrabold text-white">
                  {piotroski.score}/9
                </div>
                <div className="text-[10px] text-violet-300">{piotroski.label}</div>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {piotroski.criteria.map((c) => (
                <div
                  key={c.name}
                  className="flex items-center justify-between gap-2 rounded-xl border border-slate-800/70 bg-slate-950/60 px-3 py-2 text-[11px]"
                >
                  <div className="flex items-center gap-1.5">
                    {c.passed ? (
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                    ) : (
                      <XCircle className="h-3.5 w-3.5 shrink-0 text-slate-500" />
                    )}
                    <span className={c.passed ? 'text-slate-200' : 'text-slate-400'}>
                      {c.name}
                    </span>
                  </div>
                  <span className="font-mono text-[10px] text-slate-400">{c.detail}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
