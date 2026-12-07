import {useMarketNavigation} from '../../hooks/useMarketNavigation'
import {useResource} from '../../hooks/useResource'
import Feedback from '../../components/Feedback'
import StockTable from './StockTable'
import Pagination from '../../components/Pagination'

export default function OverseasPanel(props) {
  const {market, page, query, kind, draft, setDraft, setComposing, update} = useMarketNavigation('us', 'NASDAQ')
  const type = kind === 'etf' ? 'etf' : 'stock'
  const state = useResource(`/overseas?query=${encodeURIComponent(query)}&market=${market}&page=${page}&kind=${type}`, 60000)
  return <section className="panel" id="overseas"><h2>해외 주식 · ETF</h2>
    <div className="toolbar"><label htmlFor="overseas-kind">해외 종목 유형</label><select id="overseas-kind" value={type} onChange={event => update({kind: event.target.value, page: 1})}><option value="stock">주식</option><option value="etf">ETF</option></select></div>
    {type === 'stock' && <div className="toolbar">{['NASDAQ', 'NYSE', 'AMEX'].map(name => <button key={name} className={!query && market === name ? 'active' : ''} onClick={() => {update({market: name, page: 1, query: ''}); setDraft('')}}>{name === 'NASDAQ' ? '나스닥' : name === 'NYSE' ? '뉴욕증시' : 'AMEX'}</button>)}</div>}
    <input aria-label="해외주식 검색" placeholder={type === 'etf' ? 'ETF 검색: 인베스코, 뱅가드, 나스닥, 반도체, QQQ' : '한글명·영문명·티커: 애플, 테슬라, 코카콜라, AAPL'} maxLength={type === 'etf' ? 300 : 80} value={draft} onChange={e => setDraft(e.target.value)} onCompositionStart={() => setComposing(true)} onCompositionEnd={() => setComposing(false)}/>
    <p className="muted">입력하면 자동 검색 · 종목 클릭으로 차트 열기 · 별표로 관심 등록. 시세는 정규장 기준이며 제공처 지연이 있을 수 있습니다.</p>
    {type === 'etf' ? <p className="muted">미국 전체 거래소 ETF · 한글 운용사·지수 검색어 및 제공처 한국어 테마·설명으로 검색합니다. 한글 표시명은 참고 번역이며 일부 고유명사는 원문을 유지합니다. 티커와 제공처 영문명을 함께 표시합니다. 검색 목록은 서버에서 미리 준비합니다. 서버 시작 직후 준비 중일 때는 잠시 기다릴 수 있습니다.</p> : query && <p className="muted">네이버 주식 검색 결과를 최대 10개 표시합니다.</p>}
    {!query && <p className="muted">시가총액 순 · 페이지당 10종목 · 네이버 금융 제공 목록</p>}
    <Feedback {...state} empty={!state.data?.stocks?.length ? (query ? '일치하는 미국 종목이 없습니다. 다른 종목명이나 티커로 검색하세요.' : '이 페이지에 표시할 종목이 없습니다.') : ''}/><StockTable {...props} stocks={state.data?.stocks || []}/>
    {(!query || type === 'etf') && <Pagination page={state.data?.page ?? page} data={state.data} loading={state.loading} onChange={value => update({page: value})}/>}
  </section>
}
