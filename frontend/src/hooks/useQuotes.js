import {useEffect, useState} from 'react'
import {api} from '../api/client'

export function useQuotes(stocks) {
  const selection = [...new Set(stocks.map(s => `${s.market}:${s.symbol}`))].sort().join(',')
  const [result, setResult] = useState({selection: '', quotes: {}, loading: false, error: ''})
  useEffect(() => {
    let timer, controller, stopped = false, failures = 0
    const empty = {selection, quotes: {}, loading: Boolean(selection), error: ''}
    setResult(empty)
    async function load() {
      if (stopped || document.hidden || !selection) return
      const request = new AbortController()
      controller = request
      try {
        const data = await api(`/quotes?symbols=${encodeURIComponent(selection)}`, undefined, request.signal)
        if (stopped || request.signal.aborted) return
        failures = data.stocks.some(s => s.error) ? failures + 1 : 0
        setResult({selection, quotes: Object.fromEntries(data.stocks.map(s => [s.symbol, s])), loading: false, error: ''})
      } catch (error) {
        if (stopped || request.signal.aborted) return
        failures++
        setResult({...empty, loading: false, error: error.message})
      } finally {
        if (!stopped && !request.signal.aborted && !document.hidden) timer = setTimeout(load, Math.min(60000, 5000 * 2 ** failures))
      }
    }
    function visibility() {
      clearTimeout(timer); controller?.abort()
      setResult({...empty, loading: false, error: document.hidden ? '화면이 숨겨져 빠른 조회를 일시 중지했습니다.' : ''})
      if (!document.hidden) load()
    }
    document.addEventListener('visibilitychange', visibility)
    load()
    return () => {stopped = true; clearTimeout(timer); controller?.abort(); document.removeEventListener('visibilitychange', visibility)}
  }, [selection])
  return result.selection === selection ? result : {quotes: {}, loading: true, error: ''}
}
