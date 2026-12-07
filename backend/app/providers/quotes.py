"""Bounded polling of only requested stocks, not the entire market."""
import time
from concurrent.futures import ThreadPoolExecutor
from .market import validate_symbol, quote_stock
from ..errors import APIError


def quotes(selection):
    entries = set(filter(None, selection.split(',')))
    if len(entries) > 31:
        raise APIError('빠른 조회는 최대 31종목까지 지원합니다.')
    stocks = []
    for entry in entries:
        parts = entry.split(':')
        if len(parts) != 2:
            raise APIError('종목 조회 형식이 올바르지 않습니다.')
        market, symbol = parts
        validate_symbol(symbol, market)
        stocks.append({'symbol': symbol, 'market': market})
    def fetch(stock):
        try:
            return {**quote_stock(stock, fast=True), 'checkedAt': time.time(), 'polling': True}
        except (APIError, ValueError, TypeError, KeyError, IndexError):
            return {**stock, 'price': None, 'change': None, 'volume': None, 'value': None,
                    'valueText': None, 'asOf': None, 'error': '빠른 시세 조회 실패 · 잠시 후 재시도', 'polling': True}
    with ThreadPoolExecutor(max_workers=4) as pool:
        return {'stocks': list(pool.map(fetch, stocks))}
