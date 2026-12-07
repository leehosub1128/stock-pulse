import {useResource} from '../../hooks/useResource'
import Feedback from '../../components/Feedback'

export default function DisclosuresPanel() {
  const state = useResource('/disclosures', 300000)
  return <section className="panel"><h2>최근 기업 공시</h2><Feedback {...state} />
    {state.data?.message && <p className="muted">{state.data.message}</p>}
    {state.data?.configured && !state.data.items.length && <p className="muted">최근 7일간 제공된 공시가 없습니다.</p>}
    {state.data?.items.map(item => <a className="article" key={item.link} href={item.link} target="_blank" rel="noopener noreferrer"><strong>{item.name} · {item.title} ↗</strong><small>{item.date} · DART</small></a>)}
  </section>
}
