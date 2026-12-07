import math
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from .client import get_json
from .market import number, quote_stock, validate_symbol
from ..errors import APIError
from .etf_names import display_name

_lock = threading.Lock()
_catalog = None
_expires = 0
URL = 'https://stock.naver.com/api/stockSecurity/etfs/v2/foreign?sortType=marketCap&sortDirection=desc'
# Search vocabulary only; prices and fund membership always come from the provider.
ALIASES = {'인베스코': 'invesco', '뱅가드': 'vanguard', '반가드': 'vanguard',
           '아이셰어즈': 'ishares', '아이쉐어즈': 'ishares', '슈왑': 'schwab',
           '프로셰어즈': 'proshares', '프로쉐어즈': 'proshares', '디렉시온': 'direxion',
           '나스닥': 'nasdaq', '에스앤피': 's&p', '큐큐큐': 'qqq', '스파이': 'spy'}


def terms(text):
    text = text.casefold()
    for korean, english in ALIASES.items():
        text = text.replace(korean, english)
    return ''.join(text.split())


def search_text(item):
    return terms(' '.join([item['symbolCode'], item['itemName'],
                          display_name(item['itemName'], item['symbolCode']),
                          item.get('investmentStrategyDesc') or '',
                          *[theme.get('middleCategoryName', '') for theme in item.get('belongingThemes', [])]]))


def fetch_page(index, size=100, ttl=60):
    data = get_json(f'{URL}&index={index}&size={size}', ttl)
    if not isinstance(data.get('items'), list):
        raise APIError('ETF 목록을 읽을 수 없습니다.', 502)
    return data


def catalog(force=False):
    global _catalog, _expires
    snapshot = _catalog
    if not force and snapshot is not None and time.monotonic() < _expires:
        return snapshot
    with _lock:
        if force or _catalog is None or time.monotonic() >= _expires:
            ttl = 0 if force else 600
            first = fetch_page(0, ttl=ttl)
            pages = math.ceil(int(first['totalCount']) / 100)
            if pages > 100:
                raise APIError('ETF 검색 목록의 제공 범위를 초과했습니다.', 502)
            with ThreadPoolExecutor(max_workers=4) as pool:
                rest = list(pool.map(lambda index: fetch_page(index, ttl=ttl), range(1, pages)))
            rows = [item for data in [first] + rest for item in data['items']]
            if len(rows) != int(first['totalCount']):
                raise APIError('ETF 목록 갱신 중입니다. 잠시 후 다시 검색하세요.', 502)
            rows = list({item['symbolCode']: item for item in rows}.values())
            for item in rows:
                item['_searchText'] = search_text(item)
            _catalog, _expires = rows, time.monotonic() + 600
        return _catalog


def warm_catalog(stop):
    while not stop.is_set():
        delay = 540
        try:
            catalog(force=True)
        except (APIError, KeyError, TypeError, ValueError):
            # Preserve the last snapshot and its expiry; retry transient failures sooner.
            delay = 60
        stop.wait(delay)


def normalize(item):
    symbol = item['symbolCode'].replace('.', '-').replace(' ', '-').upper()
    market = item['exchangeCode']
    validate_symbol(symbol, market)
    value = number(item.get('tradingValue'))
    return {'symbol': symbol, 'name': item['itemName'], 'market': market, 'kind': 'etf',
            'displayName': display_name(item['itemName'], symbol),
            'price': number(item.get('currentPrice')), 'change': number(item.get('changeRate')),
            'volume': number(item.get('tradingVolume')), 'value': None,
            'valueText': f'{value:,.0f} {item["currencyType"]}' if value is not None else None,
            'currency': item['currencyType'], 'asOf': item.get('localTradedAt'),
            'source': '네이버 금융 ETF · 정규장', 'delay': '제공처 지연 가능'}


def etfs(query='', page=1):
    query = query.strip()
    if len(query) > 300 or not 1 <= page <= 1000:
        raise APIError('검색어 또는 페이지를 확인하세요.')
    if query:
        tokens = [terms(token) for token in query.split()]
        def matches(item):
            text = item.get('_searchText') or search_text(item)
            return all(token in text for token in tokens)
        rows = [item for item in catalog() if matches(item)]
        rows.sort(key=lambda item: (terms(query) != terms(item['symbolCode']),
                                   terms(query) != terms(display_name(item['itemName'], item['symbolCode']))))
        total = len(rows)
        page = min(page, max(1, math.ceil(total / 10)))
        # Search metadata is cached longer; hydrate only the displayed page with fresh quotes.
        def hydrate(item):
            stock = normalize(item)
            try:
                return {**quote_stock(stock, fast=True), 'name': stock['name'], 'valueText': None}
            except (APIError, KeyError, TypeError, IndexError):
                return {**stock, 'price': None, 'change': None, 'volume': None, 'valueText': None,
                        'asOf': None, 'error': '현재가 조회 실패'}
        with ThreadPoolExecutor(max_workers=4) as pool:
            stocks = list(pool.map(hydrate, rows[(page-1)*10:page*10]))
    else:
        data = fetch_page(page - 1, size=10)
        total = int(data['totalCount'])
        stocks = [normalize(item) for item in data['items']]
    return {'stocks': stocks, 'total': total, 'totalPages': math.ceil(total / 10), 'page': page,
            'hasNext': page * 10 < total, 'query': query, 'kind': 'etf', 'source': '네이버 금융 ETF'}
