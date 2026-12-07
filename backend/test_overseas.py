import time
import unittest
from unittest.mock import patch
from app.providers import market
from app.errors import APIError


class OverseasTest(unittest.TestCase):
    def test_korean_search_markets_and_quote_failure(self):
        items = [
            {'code': 'AAPL', 'name': '애플', 'typeCode': 'NASDAQ', 'category': 'stock'},
            {'code': 'KO', 'name': '코카콜라', 'typeCode': 'NYSE', 'category': 'stock'},
            {'code': 'BRK.B', 'name': '버크셔 해서웨이 B', 'typeCode': 'NYSE', 'category': 'stock'},
            {'code': '005930', 'name': '삼성전자', 'typeCode': 'KOSPI', 'category': 'stock'},
        ]
        with patch.object(market, 'get_json', return_value={'items': items}) as fetch, patch.object(market, 'quote_stock', side_effect=APIError('offline')):
            result = market.search_overseas('애플')
            self.assertIn('%EC%95%A0%ED%94%8C', fetch.call_args.args[0])
            self.assertEqual([s['symbol'] for s in result['stocks']], ['AAPL', 'KO', 'BRK-B'])
            self.assertEqual(result['stocks'][1]['market'], 'NYSE')
            self.assertIsNone(result['stocks'][0]['price'])
            self.assertTrue(result['stocks'][0]['error'])
        with patch.object(market, 'get_json', return_value={'items': []}):
            self.assertEqual(market.search_overseas('없는종목')['stocks'], [])
        for query in (' ', 'x' * 81):
            with self.assertRaises(APIError):
                market.search_overseas(query)

    def test_nyse_quote_and_symbol_validation(self):
        meta = {'exchangeName': 'NYQ', 'regularMarketPrice': 110, 'chartPreviousClose': 100}
        with patch.object(market, 'get_json', return_value={'chart': {'result': [{'meta': meta}]}}):
            self.assertEqual(market.quote_stock({'symbol': 'KO', 'market': 'NYSE'})['price'], 110)
        market.validate_symbol('BRK-B', 'NYSE')
        with self.assertRaises(APIError):
            market.validate_symbol('../KO', 'NYSE')

    def test_domestic_ten_per_page_without_truncating_catalog(self):
        catalog = [{'symbol': f'{i:06}', 'name': f'기업{i:02}'} for i in range(25)]
        with patch.object(market, '_search_catalog', catalog), patch.object(market, '_search_expires', time.monotonic() + 60):
            first = market.search_stocks('기업', 1)
            second = market.search_stocks('기업', 2)
            last = market.search_stocks('기업', 3)
            self.assertEqual([len(r['stocks']) for r in (first, second, last)], [10, 10, 5])
            self.assertEqual(first['total'], 25)
            self.assertFalse(last['hasNext'])
            self.assertFalse({r['symbol'] for r in first['stocks']} & {r['symbol'] for r in second['stocks']})
        with patch.object(market, 'get_json', return_value={'stocks': [], 'totalCount': 0}) as fetch:
            market.listed('KOSDAQ', 101, page_size=10)
            self.assertIn('page=101&pageSize=10', fetch.call_args.args[0])
            market.listed('KOSDAQ', 1)
            self.assertIn('pageSize=100', fetch.call_args.args[0])

    def test_overseas_default_list_and_page_totals(self):
        item = {'symbolCode': 'BRK B', 'stockName': '버크셔 해서웨이', 'closePrice': '500.25',
                'currencyType': {'code': 'USD'}, 'accumulatedTradingValue': '10억 USD'}
        with patch.object(market, 'get_json', return_value={'stocks': [item], 'totalCount': 21}):
            data = market.listed_overseas('NYSE', 3)
            self.assertEqual(data['totalPages'], 3)
            self.assertFalse(data['hasNext'])
            self.assertEqual(data['stocks'][0]['symbol'], 'BRK-B')
            self.assertEqual(data['stocks'][0]['price'], 500.25)
            self.assertIsNone(data['stocks'][0]['value'])
            self.assertEqual(data['stocks'][0]['valueText'], '10억 USD')
        with patch.object(market, 'get_json', return_value={'stocks': [], 'totalCount': 20}):
            self.assertFalse(market.listed('KOSPI', 2, 10)['hasNext'])
        with self.assertRaises(APIError):
            market.listed_overseas('KOSPI')
