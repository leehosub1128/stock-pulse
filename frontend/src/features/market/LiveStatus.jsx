import {date} from '../../api/client'

export default function LiveStatus({live}) {
  const ticks = Object.values(live.quotes || {})
  const latest = ticks.length ? Math.max(...ticks.map(t => t.receivedAt)) : null
  const errors = Object.entries(live.errors || {})
  return <div className="live-status" role="status">
    <span className={`live-dot ${live.state === 'connected' ? 'connected' : ''}`} />
    <span>{live.message || '실시간 연결 확인 중…'}
      {live.state === 'connected' && <small>구독 승인 {live.subscribed?.length || 0}종목 · 마지막 수신 {date(latest)} · 장외·거래정지·미체결 시 가격은 변하지 않습니다.</small>}
      {errors.map(([symbol, message]) => <small className="error" key={symbol}>{symbol}: {message}</small>)}
    </span>
  </div>
}
