import {useResource} from '../../hooks/useResource'
import Feedback from '../../components/Feedback'

export default function FundamentalsPanel({stock}) {
  const state = useResource(`/fundamentals?symbol=${stock.symbol}&market=${stock.market}`, 300000)
  return <section className="panel"><h2>기업 지표 · 투자자 거래</h2><Feedback {...state}/>
    <div className="metrics">{state.data?.metrics.map(item => <div key={item.code}><small>{item.label}</small><strong>{item.value}</strong>{item.asOf && <small>기준 {item.asOf}</small>}</div>)}</div>
    {!!state.data?.investors.length && <div className="table-scroll"><table><thead><tr><th>기준일</th><th>외국인 순매수(주)</th><th>기관 순매수(주)</th><th>개인 순매수(주)</th></tr></thead><tbody>{state.data.investors.map(item => <tr key={item.bizdate}><td>{item.bizdate}</td><td>{item.foreignerPureBuyQuant ?? '—'}</td><td>{item.organPureBuyQuant ?? '—'}</td><td>{item.individualPureBuyQuant ?? '—'}</td></tr>)}</tbody></table></div>}
    <p className="muted">{state.data?.source} · {state.data?.notice}</p>
  </section>
}
