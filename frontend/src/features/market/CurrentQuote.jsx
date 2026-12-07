import {number, date} from '../../api/client'

export default function CurrentQuote({stock, fast}) {
  const quote = fast.quotes[stock.symbol]
  return <section className="live-chart">
    <h3>빠른 현재가 조회 · {['NASDAQ', 'NYSE', 'AMEX'].includes(stock.market) ? 'Yahoo Finance' : '네이버 금융'}</h3>
    <p className="muted">응답 후 5초 간격 재조회 · 체결 즉시 수신이 아닙니다. {['NASDAQ', 'NYSE', 'AMEX'].includes(stock.market) ? '해외 시세 캐시 15초 · 정규장 기준, 시간외 가격 미지원' : '현재가 캐시 5초 · 거래량·대금 캐시 15초'}</p>
    {fast.loading && <p>시세 조회 중…</p>}
    {(fast.error || quote?.error) && <p className="error">{fast.error || quote.error}</p>}
    <div className="chart-stats"><div><small>현재가 ({quote?.currency || (['NASDAQ', 'NYSE', 'AMEX'].includes(stock.market) ? 'USD' : 'KRW')})</small><strong>{number(quote?.price)}</strong></div><div><small>등락률</small><strong>{number(quote?.change)}%</strong></div><div><small>누적 거래량</small><strong>{number(quote?.volume)}</strong></div><div><small>거래대금</small><strong>{quote?.valueText || '—'}</strong></div></div>
    <small>시세 기준: {date(quote?.asOf)} · 조회 확인: {date(quote?.checkedAt)}<br/>장외·미체결·제공처 지연 시 값은 변하지 않을 수 있습니다. 아래 과거 차트는 별도 지연 데이터입니다.</small>
  </section>
}
