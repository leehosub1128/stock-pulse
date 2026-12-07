import {useState} from 'react'
import Dialog from '../../components/Dialog'
import Feedback from '../../components/Feedback'
import {useResource} from '../../hooks/useResource'
import {number, date} from '../../api/client'
import NewsPanel from '../news/NewsPanel'
import FundamentalsPanel from './FundamentalsPanel'
import CurrentQuote from './CurrentQuote'
import {etfName} from './etfName'

export default function ChartDialog({stock, fast, onClose}) {
  const label = ['KOSPI', 'KOSDAQ'].includes(stock.market) ? null : etfName(stock)
  const [period, setPeriod] = useState('1d')
  const [hover, setHover] = useState(null)
  const state = useResource(`/chart?symbol=${stock.symbol}&market=${stock.market}&period=${period}`)
  const points = state.data?.points || []
  const index = Math.min(hover ?? points.length - 1, points.length - 1)
  const selected = points[index]
  const previous = points[index - 1]
  const base = state.data?.previousClose
  const low = Math.min(...points.map(p => p.price)), high = Math.max(...points.map(p => p.price))
  const x = i => 70 + i / Math.max(1, points.length - 1) * 820
  const y = p => 320 - (p - low) / Math.max(high - low, 1) * 270
  const line = points.map((p, i) => `${x(i)},${y(p.price)}`).join(' ')
  const change = selected && base ? (selected.price - base) / base * 100 : null
  return <Dialog title={`${label?.display || stock.name} · ${stock.symbol}`} wide onClose={onClose}>
    {label && <p className="muted"><span lang="en">{label.original}</span><br/>한글 표시명은 참고 번역이며 일부 고유명사는 원문을 유지합니다.</p>}
    <CurrentQuote stock={stock} fast={fast}/>
    <h3>과거 차트 · 지연 데이터</h3>
    <div className="toolbar">{[['1d', '오늘'], ['5d', '5일'], ['1mo', '1개월']].map(([value, label]) => <button key={value} className={period === value ? 'active' : ''} onClick={() => {setPeriod(value); setHover(null)}}>{label}</button>)}</div>
    <Feedback {...state} empty={!points.length && '제공된 차트 데이터가 없습니다.'} />
    {!!points.length && <>
      <div className="chart-stats"><div><small>선택 시각 (한국 시간)</small><strong>{date(selected?.time)}</strong></div><div><small>가격 ({state.data.currency})</small><strong>{number(selected?.price)}</strong></div><div><small>기준 종가 대비</small><strong>{number(change)}%</strong></div><div><small>직전 봉 대비 가격 변화</small><strong>{previous && selected ? number(selected.price - previous.price) : '—'}</strong></div></div>
      <svg className="chart" viewBox="0 0 920 370" role="img" aria-label={`${stock.name} 가격 추이`} onPointerMove={event => {const rect = event.currentTarget.getBoundingClientRect(); const ratio = ((event.clientX - rect.left) / rect.width * 920 - 70) / 820; setHover(Math.max(0, Math.min(points.length - 1, Math.round(ratio * (points.length - 1)))))}}>
        {[0, 1, 2, 3, 4].map(i => {const price = low + (high - low) * i / 4; return <g key={i}><line x1="70" x2="890" y1={y(price)} y2={y(price)} stroke="#303b48"/><text x="65" y={y(price)} textAnchor="end" fill="#a4afbd" fontSize="11">{number(price)}</text></g>})}
        <polyline points={line} fill="none" stroke="#b7fa54" strokeWidth="2" />
        {selected && <g><line x1={x(index)} x2={x(index)} y1="40" y2="330" stroke="#8696ac" strokeDasharray="4 4"/><circle cx={x(index)} cy={y(selected.price)} r="4" fill="#b7fa54"/></g>}
        <text x="70" y="355" fill="#a4afbd" fontSize="12">{date(points[0].time)}</text><text x="890" y="355" textAnchor="end" fill="#a4afbd" fontSize="12">{date(points.at(-1).time)}</text>
      </svg>
      <input type="range" aria-label="차트 시간 선택" min="0" max={points.length - 1} value={index} onChange={event => setHover(Number(event.target.value))} />
      <p className="muted">{state.data.source} · {state.data.delay} · {state.data.interval}봉 · 1분마다 재조회. 기준 종가: {number(base)}</p>
    </>}
    {['KOSPI', 'KOSDAQ'].includes(stock.market) && <FundamentalsPanel stock={stock}/>}
    <NewsPanel key={stock.symbol} initialQuery={`"${stock.name}" 주식`} compact={false} />
  </Dialog>
}
