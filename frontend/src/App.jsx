import {useState} from 'react'
import {api, number, date} from './api/client'
import {useResource} from './hooks/useResource'
import {useQuotes} from './hooks/useQuotes'
import OverseasPanel from './features/market/OverseasPanel'
import Feedback from './components/Feedback'
import AuthDialog from './features/auth/AuthDialog'
import NewsPanel from './features/news/NewsPanel'
import ListedPanel from './features/market/ListedPanel'
import StockTable, {Change} from './features/market/StockTable'
import ChartDialog from './features/market/ChartDialog'
import DisclosuresPanel from './features/disclosures/DisclosuresPanel'
import CommunityPanel from './features/community/CommunityPanel'

export default function App() {
  const [revision, setRevision] = useState(0)
  const [watchRevision, setWatchRevision] = useState(0)
  const account = useResource('/auth/me', 60000, revision)
  const user = account.data?.user
  const [authOpen, setAuthOpen] = useState(false)
  const [selected, setSelected] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const market = useResource('/market?indicesOnly=1', 60000, revision)
  const watch = useResource(user ? '/watchlist' : null, 60000, watchRevision)
  const favorites = watch.data?.items || []
  const fast = useQuotes([...favorites, ...(selected ? [selected] : [])])
  const watchedStocks = favorites.map(stock => ({...stock,
    ...(market.data?.stocks || []).find(item => item.symbol === stock.symbol),
    ...(fast.quotes[stock.symbol] || {}),
    name: stock.name,
    kind: stock.kind !== 'unknown' ? stock.kind : fast.quotes[stock.symbol]?.kind,
    displayName: stock.displayName || fast.quotes[stock.symbol]?.displayName,
    ...(fast.error ? {price: null, change: null, volume: null, value: null, valueText: null, error: fast.error} : {})}))
  const refresh = () => setRevision(value => value + 1)
  const refreshWatch = () => setWatchRevision(value => value + 1)
  async function toggle(stock) {
    if (!user) {setAuthOpen(true); return}
    setBusy(true); setError('')
    try {await api('/watchlist', {symbol: stock.symbol, market: stock.market, name: stock.name, kind: stock.kind || 'unknown'}); refreshWatch()}
    catch (error) {setError(error.message)} finally {setBusy(false)}
  }
  async function logout() {
    try {await api('/auth/logout', {}); refresh()}
    catch (error) {setError(error.message)}
  }
  const tableProps = {favorites, onToggle: toggle, onSelect: setSelected, busy}
  return <div className="app">
    <header><a className="brand" href="/">STOCK<span>PULSE</span></a><div className="toolbar">{user ? <><span>{user.username}님</span><button onClick={logout}>로그아웃</button></> : <button className="primary" onClick={() => setAuthOpen(true)}>로그인 / 회원가입</button>}</div></header>
    <main>
      <section className="hero"><p className="eyebrow">MARKET INTELLIGENCE</p><h1>오늘의 시장을<br/><em>한눈에.</em></h1><p className="muted">시세·뉴스·차트·공시. 실제 제공된 데이터와 기준 시각을 확인하세요.</p></section>
      <p className="live-status">계좌 없이 빠른 조회 · 관심종목과 열린 종목은 응답 후 5초 간격 재조회 · 국내 네이버 / 해외 Yahoo · 제공처 지연 가능</p>
      {error && <p className="error" role="alert">{error}</p>}
      {account.error && <p className="error">회원 서버 연결: {account.error}</p>}
      <Feedback loading={market.loading} error={market.error} />
      <section className="index-grid">{market.data?.indices.map(index => <div className="panel" key={index.name}><p className="eyebrow">{index.name}</p><strong className="index-price">{number(index.price)}</strong><Change value={index.change} /><small>{index.error || `${index.source} · ${date(index.asOf)}`}</small></div>)}</section>
      <div className="content-grid"><section className="panel"><div className="section-head"><h2>내 관심종목</h2><button onClick={refreshWatch}>새로고침</button></div>
        {!user ? <p className="muted">로그인 후 종목의 별표를 눌러 관심종목을 등록하세요.</p> : <><Feedback {...watch} empty={!favorites.length && '아래 상장종목에서 별표를 눌러 추가하세요.'}/><StockTable {...tableProps} stocks={watchedStocks}/></>}
      </section><NewsPanel /></div>
      <CommunityPanel user={user} onLogin={() => setAuthOpen(true)}/>
      <ListedPanel {...tableProps}/><OverseasPanel {...tableProps}/><DisclosuresPanel />
    </main>
    <footer>시세는 제공처에 따라 지연될 수 있습니다. 연결 실패 시 조회 불가로 표시합니다.</footer>
    {authOpen && <AuthDialog onClose={() => setAuthOpen(false)} onAuthenticated={refresh}/>}
    {selected && <ChartDialog key={selected.symbol} stock={selected} fast={fast} onClose={() => setSelected(null)}/>}
  </div>
}
