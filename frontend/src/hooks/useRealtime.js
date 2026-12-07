import {useEffect, useState} from 'react'

export function useRealtime(stocks) {
  const symbols = [...new Set(stocks.filter(s => ['KOSPI', 'KOSDAQ'].includes(s.market)).map(s => s.symbol))].sort().join(',')
  const [state, setState] = useState({symbols: '', quotes: {}, history: {}, state: 'connecting'})
  useEffect(() => {
    const stream = new EventSource(`/api/realtime/stream?symbols=${encodeURIComponent(symbols)}`)
    let lastMessage = Date.now()
    const offline = () => setState({symbols, quotes: {}, history: {}, state: 'reconnecting', message: '실시간 서버 연결 끊김 · 자동 재연결 중 (다른 탭의 구독 한도도 확인하세요).'})
    stream.onmessage = event => {
      lastMessage = Date.now()
      try {
        const next = JSON.parse(event.data)
        setState(old => {
          const history = old.symbols === symbols && next.state === 'connected' ? {...old.history} : {}
          for (const [symbol, tick] of Object.entries(next.quotes)) {
            const points = [...(history[symbol] || [])]
            const last = points.at(-1)
            if (!last || tick.receivedAt > last.receivedAt) {
              if (last?.time === tick.time) points[points.length - 1] = tick
              else points.push(tick)
            }
            history[symbol] = points.slice(-300)
          }
          return {...next, symbols, history}
        })
        if (['unconfigured', 'unavailable'].includes(next.state)) stream.close()
      } catch {offline()}
    }
    stream.onerror = offline
    const watchdog = setInterval(() => {
      if (stream.readyState !== EventSource.CLOSED && Date.now() - lastMessage > 10000) offline()
    }, 5000)
    return () => {stream.close(); clearInterval(watchdog)}
  }, [symbols])
  return state.symbols === symbols ? state : {quotes: {}, history: {}, state: 'connecting', message: '실시간 구독 변경 중…'}
}
