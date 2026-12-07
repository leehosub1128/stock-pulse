// The backend shares the exact same display name with its search index.
export function etfName(stock) {
  if (stock.kind !== 'etf') return null
  return {display: stock.displayName || `${stock.symbol} 상장지수펀드`, original: stock.name || stock.symbol}
}
