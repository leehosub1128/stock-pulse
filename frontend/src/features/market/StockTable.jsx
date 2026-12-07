import {useEffect, useRef, useState} from 'react'
import {number, date} from '../../api/client'
import {etfName} from './etfName'

function Price({stock}) {
  const previous = useRef(stock.price)
  const [flash, setFlash] = useState('')
  useEffect(() => {
    if ((stock.live || stock.polling) && stock.price != null && previous.current != null && stock.price !== previous.current) {
      setFlash(stock.price > previous.current ? 'flash-up' : 'flash-down')
    }
    previous.current = stock.price
    const timer = setTimeout(() => setFlash(''), 700)
    return () => clearTimeout(timer)
  }, [stock.price, stock.live, stock.polling])
  return <td className={flash}>{number(stock.price)}<small>{stock.currency || ''}</small></td>
}

export function Change({value}) {
  return <span className={value == null ? 'muted' : value >= 0 ? 'up' : 'down'}>{value == null ? '—' : `${value > 0 ? '+' : ''}${number(value)}%`}</span>
}

export default function StockTable({stocks, favorites, onToggle, onSelect, busy}) {
  return <div className="table-scroll"><table><thead><tr><th>관심</th><th>종목</th><th>현재가</th><th>등락률</th><th>거래량</th><th>거래대금</th></tr></thead><tbody>
    {stocks.map(stock => {const label = ['KOSPI', 'KOSDAQ'].includes(stock.market) ? null : etfName(stock); return <tr key={stock.symbol} className="stock-row" onClick={() => onSelect(stock)}>
      <td onClick={event => event.stopPropagation()}><button className={`star ${favorites.some(item => item.symbol === stock.symbol) ? 'on' : ''}`} aria-label={`${label?.display || stock.name} 관심종목 변경`} aria-pressed={favorites.some(item => item.symbol === stock.symbol)} disabled={busy} onClick={() => onToggle(stock)}>★</button></td>
      <td><button className="stock-link" onClick={event => {event.stopPropagation(); onSelect(stock)}}>{label?.display || stock.name}</button><small>{stock.symbol} · {stock.market}{label && ' · ETF'}</small>{label && <small lang="en">{label.original}</small>}<small>{stock.error || `${stock.source || ''} · ${date(stock.asOf)}`}</small>{stock.polling && !stock.error && <small>빠른 조회 확인: {date(stock.checkedAt)} · 제공처 지연 가능</small>}</td>
      <Price stock={stock}/><td><Change value={stock.change} /></td><td>{number(stock.volume)}</td><td>{stock.valueText || (stock.value == null ? '—' : `${number(stock.value / 100000000)}억 원`)}{stock.detailsError && <small>{stock.detailsError}</small>}</td>
    </tr>})}
  </tbody></table></div>
}
