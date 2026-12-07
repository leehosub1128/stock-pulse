import {useState} from 'react'
import {useResource} from '../../hooks/useResource'
import Feedback from '../../components/Feedback'
import {date} from '../../api/client'

export function Articles({items}) {
  return <div className="news-list">{items.map(item => <a key={item.id} href={item.link} target="_blank" rel="noopener noreferrer" className="article">
    <strong>{item.title} ↗</strong><small>{item.source} · {date(item.publishedAt)}</small>
  </a>)}</div>
}

export function CollectionStatus({data}) {
  if (!data) return null
  return <div className="muted"><small>{data.notice}<br/>마지막 수집 확인: {date(data.checkedAt)} · 화면을 열어 둔 동안 1분마다 확인합니다.</small>
    {data.failures?.length > 0 && <p className="error" role="status">{data.failures.join(' / ')}. {data.allFailed ? '새 기사 수집에 실패했습니다. 저장된 기사만 표시합니다.' : '정상 수집된 주제와 저장된 기사를 표시합니다.'}</p>}
  </div>
}

export default function NewsBrowser() {
  const [topic, setTopic] = useState('all')
  const [period, setPeriod] = useState('today')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)
  const [revision, setRevision] = useState(0)
  const state = useResource(`/news/feed?topic=${topic}&period=${period}&query=${encodeURIComponent(query)}&page=${page}`, 60000, revision)
  const items = state.data?.items || []
  return <>
    <form className="toolbar" onSubmit={event => {event.preventDefault(); setQuery(new FormData(event.currentTarget).get('query').trim()); setTopic('all'); setPage(1)}}>
      <input name="query" aria-label="전체 뉴스 검색어" placeholder="기업명·산업·경제 키워드 (비우면 전체)" maxLength={120}/><button>뉴스 검색</button>
      <button type="button" onClick={() => setRevision(v => v + 1)}>새로고침</button>
    </form>
    <div className="toolbar news-filters">
      <label>주제 <select aria-label="뉴스 주제" value={topic} disabled={Boolean(query)} onChange={e => {setTopic(e.target.value); setPage(1)}}><option value="all">전체</option>{state.data?.topics.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
      <label>기간 <select aria-label="뉴스 기간" value={period} onChange={e => {setPeriod(e.target.value); setPage(1)}}><option value="today">오늘 (한국 시간)</option><option value="7d">최근 7일</option><option value="all">저장된 전체 기사</option></select></label>
      {query && <span>검색: {query}</span>}
    </div>
    <CollectionStatus data={state.data}/>
    <p className="muted">{state.data?.total ?? '—'}건 · 최신순 · {page}페이지</p>
    <Feedback {...state} empty={!items.length && '이 조건으로 수집된 기사가 없습니다. 기간을 넓히거나 검색어를 바꿔보세요.'}/>
    <Articles items={items}/>
    <div className="toolbar pager"><button disabled={page === 1 || state.loading} onClick={() => setPage(p => p - 1)}>이전 기사</button><span>{page}</span><button disabled={!state.data?.hasNext || state.loading} onClick={() => setPage(p => p + 1)}>다음 기사</button></div>
  </>
}
