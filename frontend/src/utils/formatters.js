export function formatCurrency(value, currency = 'BRL') {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  const prefix = currency === 'BRL' ? 'R$ ' : currency === 'USD' ? 'US$ ' : `${currency} `
  return `${prefix}${Number(value).toLocaleString('pt-BR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`
}

export function formatCompactNumber(value, currency = 'BRL') {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  const prefix = currency === 'BRL' ? 'R$ ' : currency === 'USD' ? 'US$ ' : ''
  const abs = Math.abs(value)
  const sign = value < 0 ? '-' : ''
  if (abs >= 1e12) return `${sign}${prefix}${(abs / 1e12).toLocaleString('pt-BR', { maximumFractionDigits: 2 })} tri`
  if (abs >= 1e9) return `${sign}${prefix}${(abs / 1e9).toLocaleString('pt-BR', { maximumFractionDigits: 2 })} bi`
  if (abs >= 1e6) return `${sign}${prefix}${(abs / 1e6).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} mi`
  return `${sign}${prefix}${abs.toLocaleString('pt-BR', { maximumFractionDigits: 0 })}`
}

export function formatPct(value, showSign = false) {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  const num = Number(value)
  const sign = showSign && num > 0 ? '+' : ''
  return `${sign}${num.toLocaleString('pt-BR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}%`
}

export function formatMultiple(value, suffix = 'x') {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return `${Number(value).toLocaleString('pt-BR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}${suffix}`
}

export function formatDateBR(isoString) {
  if (!isoString) return ''
  try {
    const d = new Date(isoString)
    return d.toLocaleDateString('pt-BR', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
    })
  } catch {
    return isoString
  }
}

export function getVerdictStyles(verdictColor) {
  switch (verdictColor) {
    case 'emerald':
      return {
        badge: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
        stroke: '#10b981',
        glow: 'shadow-emerald-500/20',
        bar: 'bg-emerald-500',
      }
    case 'green':
      return {
        badge: 'bg-green-500/15 text-green-300 border-green-500/40',
        stroke: '#22c55e',
        glow: 'shadow-green-500/20',
        bar: 'bg-green-500',
      }
    case 'amber':
      return {
        badge: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
        stroke: '#f59e0b',
        glow: 'shadow-amber-500/20',
        bar: 'bg-amber-500',
      }
    default:
      return {
        badge: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
        stroke: '#f43f5e',
        glow: 'shadow-rose-500/20',
        bar: 'bg-rose-500',
      }
  }
}
