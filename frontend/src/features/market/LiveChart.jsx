import {number, date} from '../../api/client'
import LiveStatus from './LiveStatus'

export default function LiveChart({stock, live}) {
  const points = live.history?.[stock.symbol] || []
  const tick = live.quotes?.[stock.symbol]
  const low = Math.min(...points.map(p => p.price)), high = Math.max(...points.map(p => p.price))
  const start = points[0]?.time || 0, end = points.at(-1)?.time || start
  const x = p => 70 + (p.time - start) / Math.max(1, end - start) * 820
  const y = p => 160 - (p.price - low) / Math.max(1, high - low) * 120
  return <section className="live-chart">
    <h3>실시간 체결 · KRX</h3><LiveStatus live={live}/>
    {tick ? <>
      <div className="chart-stats"><div><small>마지막 체결가</small><strong>{number(tick.price)}원</strong></div><div><small>체결 시각</small><strong>{date(tick.asOf)}</strong></div><div><small>누적 거래량</small><strong>{number(tick.volume)}</strong></div><div><small>누적 거래대금</small><strong>{number(tick.value / 100000000)}억 원</strong></div></div>
      <svg className="chart live-plot" viewBox="0 0 920 205" role="img" aria-label={`${stock.name} 수신 이후 실시간 체결 차트`}>
        <text x="65" y="40" textAnchor="end" fill="#a4afbd" fontSize="12">{number(high)}</text>
        <text x="65" y="160" textAnchor="end" fill="#a4afbd" fontSize="12">{number(low)}</text>
        <polyline points={points.map(p => `${x(p)},${y(p)}`).join(' ')} fill="none" stroke="#b7fa54" strokeWidth="2"/>
        {points.map(p => <circle key={p.time} cx={x(p)} cy={y(p)} r="3" fill="#b7fa54"><title>{date(p.asOf)} · {number(p.price)}원</title></circle>)}
        <text x="70" y="195" fill="#a4afbd" fontSize="12">{date(start)}</text><text x="890" y="195" textAnchor="end" fill="#a4afbd" fontSize="12">{date(end)}</text>
      </svg>
      <p className="muted">수신 이후 최대 300개 시점 · 화면에는 최대 초당 1회 최신 체결을 반영합니다. 연결이 끊기면 그래프를 새로 시작합니다.</p>
    </> : <p className="muted">이 종목의 새 체결을 기다립니다. 연결 전에 발생한 체결은 생성하지 않습니다.</p>}
  </section>
}
