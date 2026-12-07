import {useState} from 'react'
import Dialog from '../../components/Dialog'
import Feedback from '../../components/Feedback'
import {useResource} from '../../hooks/useResource'
import NewsBrowser, {Articles, CollectionStatus} from './NewsBrowser'

export default function NewsPanel({initialQuery = '코스피 OR 코스닥 OR 증시', compact = true}) {
  const [open, setOpen] = useState(false)
  const state = useResource(compact ? '/news/feed?period=today' : `/news?query=${encodeURIComponent(initialQuery)}`, 60000)
  const items = state.data?.items || []
  const feedback = <Feedback {...state} empty={!items.length && '검색 결과가 없습니다.'} />
  return <section className="panel">
    <div className="section-head"><h2>{compact ? '오늘의 주식·경제 뉴스' : '종목 관련 뉴스'}</h2>{compact && <button className="text-button" onClick={() => setOpen(true)}>전체보기 →</button>}</div>
    {feedback}<Articles items={items.slice(0, compact ? 4 : 10)} />
    <small className="muted">Google News · 1분마다 갱신 · 원문은 새 탭에서 열립니다.</small>
    {compact && <CollectionStatus data={state.data}/>}
    {open && <Dialog title="주식·경제 뉴스 전체보기" wide onClose={() => setOpen(false)}><NewsBrowser/></Dialog>}
  </section>
}
