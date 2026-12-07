import {useMarketNavigation} from '../../hooks/useMarketNavigation'
import {useResource} from '../../hooks/useResource'
import Feedback from '../../components/Feedback'
import StockTable from './StockTable'
import Pagination from '../../components/Pagination'

export default function ListedPanel(props) {
  const {market, page, query, kind, draft, setDraft, setComposing, update} = useMarketNavigation('kr', 'KOSPI')
  const state = useResource(query ? `/stocks/search?query=${encodeURIComponent(query)}&page=${page}&kind=${kind}` : `/listed?market=${market}&page=${page}&kind=${kind}`)
  const stocks = state.data?.stocks || []
  return <section className="panel">
    <div className="section-head"><div><p className="eyebrow">DOMESTIC STOCKS</p><h2>국내 상장종목</h2></div><div className="toolbar">{['KOSPI', 'KOSDAQ'].map(name => <button key={name} className={!query && market === name ? 'active' : ''} onClick={() => {update({market: name, page: 1, query: ''}); setDraft('')}}>{name}</button>)}</div></div>
    <div className="toolbar">
      <a href="#overseas">해외주식 검색으로 이동 ↓</a>
      <input aria-label="원하는 종목 검색" value={draft} maxLength={80} onChange={event => setDraft(event.target.value)} onCompositionStart={() => setComposing(true)} onCompositionEnd={() => setComposing(false)} placeholder="원하는 종목 검색 (입력하면 자동 검색)" />
      {draft && <button type="button" onClick={() => {setDraft(''); update({query: '', page: 1})}}>검색 초기화</button>}
    </div>
    <div className="toolbar"><label htmlFor="domestic-kind">종목 유형</label><select id="domestic-kind" value={kind} onChange={event => update({kind: event.target.value, page: 1})}><option value="all">전체</option><option value="stock">주식</option><option value="etf">ETF</option></select></div>
    <small className="muted">종목명·코드 입력 후 자동 검색 · 별표 등록 없이 종목 행을 누르면 차트가 열립니다.</small>
    {query && <p className="muted">KOSPI·KOSDAQ 전체 검색 · “{query}” · {state.data?.total ?? '—'}개{state.loading && ' · 처음에는 전체 목록을 불러오느라 시간이 걸릴 수 있습니다.'}</p>}
    <Feedback {...state} empty={!stocks.length && (query ? '일치하는 종목이 없습니다. 종목명 또는 코드를 확인하세요.' : '이 페이지에 표시할 종목이 없습니다.')} />
    <StockTable {...props} stocks={stocks} />
    <Pagination page={state.data?.page ?? page} data={state.data} loading={state.loading} onChange={value => update({page: value})}/>
    <small className="muted">네이버 금융 제공 시세 · 1분 갱신 · 시각은 한국 시간 · KOSPI / KOSDAQ 지원</small>
  </section>
}
