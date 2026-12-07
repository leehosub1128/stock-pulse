import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
from .client import get_json
from ..errors import APIError
from .etf_names import display_name

_search_lock = threading.Lock()
_search_catalog = None
_search_expires = 0


def prepare_catalog(force=False):
    global _search_catalog, _search_expires
    if not force and _search_catalog is not None and time.monotonic() < _search_expires:
        return _search_catalog
    with _search_lock:
        if force or _search_catalog is None or time.monotonic() >= _search_expires:
            def fetch_market(name):
                rows = []
                for current in range(1, 101):
                    data = listed(name, current)
                    rows.extend(data['stocks'])
                    if not data['hasNext']:
                        return rows
                raise APIError('전체 종목 목록을 가져오지 못했습니다. 잠시 후 다시 검색하세요.', 502)
            with ThreadPoolExecutor(max_workers=2) as pool:
                groups = list(pool.map(fetch_market, ['KOSPI', 'KOSDAQ']))
            # Publish only a complete catalog; a failed market must not look like no matches.
            _search_catalog = list({row['symbol']: row for group in groups for row in group}.values())
            _search_expires = time.monotonic() + 60
        return _search_catalog


def warm_catalog(stop):
    while not stop.is_set():
        try:
            prepare_catalog(force=True)
        except (APIError, KeyError, TypeError, ValueError):
            # Keep the previous snapshot's original expiry; never label stale data fresh.
            pass
        stop.wait(50)


def search_stocks(query, page=1, kind='all', market_name=None):
    term = ''.join(query.split()).casefold()
    if len(query) > 80 or not 1 <= page <= 1000 or kind not in ('all', 'stock', 'etf'):
        raise APIError('검색어, 종목 유형 또는 페이지를 확인하세요.')
    if market_name not in (None, 'KOSPI', 'KOSDAQ') or (not term and market_name is None):
        raise APIError('종목명 또는 시장을 확인하세요.')
    matches = [row for row in prepare_catalog()
               if (market_name is None or row['market'] == market_name)
               and (kind == 'all' or row.get('kind') == kind)
               and (term in ''.join(row['name'].split()).casefold() or term in row['symbol'].casefold())]
    if term:
        matches.sort(key=lambda row: (term not in (''.join(row['name'].split()).casefold(), row['symbol'].casefold()), row['name']))
    total = len(matches)
    page = min(page, max(1, math.ceil(total / 10)))
    return {'stocks': matches[(page-1)*10:page*10], 'total': total, 'totalPages': math.ceil(total / 10), 'page': page,
            'hasNext': page*10 < total, 'source': '네이버 금융', 'query': query, 'kind': kind, 'market': market_name}


def search_overseas(query, kind='all'):
    query = query.strip()
    if not query or len(query) > 80 or kind not in ('all', 'stock', 'etf'):
        raise APIError('종목명 또는 티커를 1~80자로 입력하세요.')
    data = get_json(f'https://ac.stock.naver.com/ac?q={quote(query)}&target=stock&st=111', 60)
    if not isinstance(data.get('items'), list):
        raise APIError('해외 검색 응답을 읽을 수 없습니다.', 502)
    matches = {}
    for item in data['items']:
        if item.get('typeCode') not in ('NASDAQ', 'NYSE', 'AMEX') or item.get('category') != 'stock':
            continue
        item_kind = 'etf' if '/etf/' in item.get('url', '') else 'stock'
        if kind != 'all' and kind != item_kind:
            continue
        symbol = item['code'].replace('.', '-').replace(' ', '-').upper()
        try:
            validate_symbol(symbol, item['typeCode'])
        except APIError:
            continue
        matches[symbol] = {'symbol': symbol, 'name': item['name'], 'market': item['typeCode'], 'kind': item_kind}

    def hydrate(stock):
        try:
            return {**quote_stock(stock, fast=True), 'name': stock['name']}
        except (APIError, KeyError, TypeError, IndexError):
            return {**stock, 'price': None, 'change': None, 'volume': None, 'value': None,
                    'currency': 'USD', 'source': '네이버 금융 검색', 'error': '현재가 조회 실패'}
    with ThreadPoolExecutor(max_workers=4) as pool:
        stocks = list(pool.map(hydrate, list(matches.values())[:10]))
    return {'stocks': stocks, 'query': query, 'source': '네이버 금융 검색',
            'notice': '제공처 검색 결과 중 NASDAQ·NYSE 종목을 최대 10개 표시합니다.'}

def number(value):
    try:
        result = float(str(value).replace(',', ''))
        return result if math.isfinite(result) else None
    except (ValueError, TypeError):
        return None

def validate_symbol(symbol, market):
    if market not in ('KOSPI', 'KOSDAQ', 'NASDAQ', 'NYSE', 'AMEX'):
        raise APIError('지원하지 않는 시장입니다.')
    if not re.fullmatch(r'[A-Z]{1,10}(?:-[A-Z])?' if market in ('NASDAQ', 'NYSE', 'AMEX') else r'[0-9A-Z]{6}', symbol):
        raise APIError('종목코드를 확인하세요.')

def normalize(item, market):
    value = number(item.get('accumulatedTradingValue'))
    return {'symbol': item['itemCode'], 'name': item['stockName'], 'market': market, 'kind': item.get('stockEndType', 'unknown'),
            'price': number(item.get('closePrice')), 'change': number(item.get('fluctuationsRatio')),
            'volume': number(item.get('accumulatedTradingVolume')),
            'value': value * 1_000_000 if value is not None else None,
            'currency': 'KRW', 'asOf': item.get('localTradedAt'), 'status': item.get('marketStatus'),
            'source': '네이버 금융', 'delay': '제공처 갱신 시각 기준'}

def listed(market, page, page_size=100):
    if market not in ('KOSPI', 'KOSDAQ') or page_size not in (10, 100) or not 1 <= page <= 10000 // page_size:
        raise APIError('시장 또는 페이지가 올바르지 않습니다.')
    data = get_json(f'https://m.stock.naver.com/api/stocks/marketValue/{market}?page={page}&pageSize={page_size}')
    rows = [normalize(item, market) for item in data['stocks']]
    total = data['totalCount']
    return {'stocks': rows, 'page': page, 'market': market, 'total': total,
            'totalPages': math.ceil(total / page_size), 'hasNext': page * page_size < total, 'source': '네이버 금융'}


def listed_overseas(market, page=1):
    if market not in ('NASDAQ', 'NYSE', 'AMEX') or not 1 <= page <= 1000:
        raise APIError('시장 또는 페이지가 올바르지 않습니다.')
    data = get_json(f'https://api.stock.naver.com/stock/exchange/{market}/marketValue?page={page}&pageSize=10')
    rows = []
    for item in data['stocks']:
        symbol = item['symbolCode'].replace('.', '-').replace(' ', '-').upper()
        validate_symbol(symbol, market)
        rows.append({'symbol': symbol, 'name': item['stockName'], 'market': market, 'kind': item.get('stockEndType', 'unknown'),
                     'price': number(item.get('closePrice')), 'change': number(item.get('fluctuationsRatio')),
                     'volume': number(item.get('accumulatedTradingVolume')), 'value': None,
                     'valueText': item.get('accumulatedTradingValue'),
                     'currency': item['currencyType']['code'], 'asOf': item.get('localTradedAt'),
                     'source': '네이버 금융 · 정규장', 'delay': '제공처 갱신 시각 기준'})
    total = data['totalCount']
    return {'stocks': rows, 'page': page, 'market': market, 'total': total,
            'totalPages': math.ceil(total / 10), 'hasNext': page * 10 < total, 'source': '네이버 금융'}

def chart(symbol, market, period='1d'):
    validate_symbol(symbol, market)
    intervals = {'1d': '1m', '5d': '5m', '1mo': '1d'}
    if period not in intervals:
        raise APIError('지원하지 않는 차트 기간입니다.')
    ticker = symbol + ({'KOSPI': '.KS', 'KOSDAQ': '.KQ'}.get(market, ''))
    result = get_json(f'https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker)}?range={period}&interval={intervals[period]}')['chart']['result']
    if not result:
        raise APIError('차트 데이터가 없습니다.', 502)
    data, meta = result[0], result[0]['meta']
    closes = data.get('indicators', {}).get('quote', [{}])[0].get('close', [])
    points = [{'time': t, 'price': number(p)} for t, p in zip(data.get('timestamp', []), closes) if number(p) is not None]
    return {'points': points, 'previousClose': number(meta.get('chartPreviousClose')),
            'currency': meta.get('currency'), 'asOf': meta.get('regularMarketTime'),
            'source': 'Yahoo Finance', 'delay': '제공처 지연 가능 · 정규장 기준' if market in ('NASDAQ', 'NYSE', 'AMEX') else '국내 시세 약 20분 지연', 'interval': intervals[period]}

def quote_stock(stock, fast=False):
    symbol, market = stock['symbol'], stock['market']
    validate_symbol(symbol, market)
    if market in ('KOSPI', 'KOSDAQ'):
        result = normalize(get_json(f'https://m.stock.naver.com/api/stock/{symbol}/basic', 5 if fast else 60), market)
        try:
            details = fundamentals(symbol, market, 15 if fast else 300)
            values = {item['code']: item['value'] for item in details['metrics']}
            result['volume'] = number(values.get('accumulatedTradingVolume'))
            result['valueText'] = values.get('accumulatedTradingValue')
        except (APIError, KeyError, TypeError):
            result['detailsError'] = '거래량·대금 상세 조회 실패'
        return result
    meta = get_json(f'https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=1d&interval=1m&includePrePost=false', 15 if fast else 60)['chart']['result'][0]['meta']
    exchanges = {'NASDAQ': ('NMS', 'NGM', 'NCM', 'NASDAQ'), 'NYSE': ('NYQ', 'NYSE'), 'AMEX': ('PCX', 'ASE', 'AMEX', 'BTS', 'BATS')}
    if meta.get('exchangeName') not in exchanges[market]:
        raise APIError('종목의 거래소가 요청한 시장과 일치하지 않습니다.', 400)
    price, previous = number(meta.get('regularMarketPrice')), number(meta.get('chartPreviousClose'))
    name = meta.get('longName') or meta.get('shortName') or symbol
    kind = 'etf' if meta.get('instrumentType') == 'ETF' else stock.get('kind', 'unknown')
    return {**stock, 'name': name, 'kind': kind,
            'displayName': (stock.get('displayName') or display_name(name, symbol)) if kind == 'etf' else None,
            'price': price, 'change': (price / previous - 1) * 100 if price is not None and previous else None,
            'volume': number(meta.get('regularMarketVolume')), 'value': None, 'currency': meta.get('currency'),
            'asOf': meta.get('regularMarketTime'), 'source': 'Yahoo Finance · 정규장',
            'delay': '제공처 지연 가능 · 정규장 최종 시세'}

def index(name):
    data = get_json(f'https://m.stock.naver.com/api/index/{name}/basic')
    return {'name': name, 'price': number(data.get('closePrice')), 'change': number(data.get('fluctuationsRatio')),
            'asOf': data.get('localTradedAt'), 'source': '네이버 금융'}

def fundamentals(symbol, market, ttl=300):
    validate_symbol(symbol, market)
    if market in ('NASDAQ', 'NYSE', 'AMEX'):
        raise APIError('국내 종목의 기업 지표만 지원합니다.')
    data = get_json(f'https://m.stock.naver.com/api/stock/{symbol}/integration', ttl)
    metrics = [{'code': item['code'], 'label': item['key'], 'value': item['value'], 'asOf': item.get('valueDesc')}
               for item in data.get('totalInfos', [])]
    return {'metrics': metrics, 'investors': data.get('dealTrendInfos', [])[:5], 'source': '네이버 금융',
            'notice': '기업 지표와 투자자 거래는 제공처의 별도 기준일을 따릅니다.'}
