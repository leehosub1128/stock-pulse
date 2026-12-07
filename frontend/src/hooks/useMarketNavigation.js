import {useCallback, useEffect, useState, useSyncExternalStore} from 'react'

export function readNavigation(search, prefix, defaultMarket) {
  const params = new URLSearchParams(search)
  const markets = prefix === 'kr' ? ['KOSPI', 'KOSDAQ'] : ['NASDAQ', 'NYSE', 'AMEX']
  const market = params.get(`${prefix}Market`)
  const kind = params.get(`${prefix}Kind`)
  const page = Number(params.get(`${prefix}Page`) || 1)
  return {market: markets.includes(market) ? market : defaultMarket,
    kind: ['all', 'stock', 'etf'].includes(kind) ? kind : 'all',
    page: Number.isInteger(page) && page >= 1 && page <= 1000 ? page : 1,
    query: (params.get(`${prefix}Query`) || '').slice(0, prefix === 'us' ? 300 : 80)}
}

function subscribe(callback) {
  window.addEventListener('popstate', callback)
  window.addEventListener('stock-navigation', callback)
  return () => {
    window.removeEventListener('popstate', callback)
    window.removeEventListener('stock-navigation', callback)
  }
}
const snapshot = () => window.location.search

export function useMarketNavigation(prefix, defaultMarket) {
  const search = useSyncExternalStore(subscribe, snapshot)
  const state = readNavigation(search, prefix, defaultMarket)
  const update = useCallback((changes, replace = false) => {
    const url = new URL(window.location.href)
    for (const [key, value] of Object.entries(changes)) {
      url.searchParams.set(prefix + key[0].toUpperCase() + key.slice(1), String(value))
    }
    if (url.href === window.location.href) return
    window.history[replace ? 'replaceState' : 'pushState'](null, '', url)
    window.dispatchEvent(new Event('stock-navigation'))
  }, [prefix])
  const [draft, setDraft] = useState(state.query)
  const [composing, setComposing] = useState(false)
  useEffect(() => {setDraft(state.query)}, [state.query])
  useEffect(() => {
    if (composing || draft.trim() === state.query) return
    const timer = setTimeout(() => update({query: draft.trim(), page: 1}), 350)
    return () => clearTimeout(timer)
  }, [draft, composing, state.query, update])
  return {...state, update, draft, setDraft, setComposing}
}
