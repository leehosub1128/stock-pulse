import unittest
import time
from unittest.mock import patch, Mock
from app.providers import market
from app.errors import APIError


class SearchTest(unittest.TestCase):
    def setUp(self):
        market._search_catalog = None
        market._search_expires = 0

    def test_all_pages_and_both_markets(self):
        def listed(name, page):
            return {'stocks': [{'symbol': f'{page:06}', 'name': '삼성 전자', 'market': name}] if name == 'KOSPI' and page == 2 else
                              ([{'symbol': '999999', 'name': '코스닥기업', 'market': name}] if name == 'KOSDAQ' else []),
                    'hasNext': name == 'KOSPI' and page == 1}
        with patch.object(market, 'listed', side_effect=listed) as fetch:
            self.assertEqual(market.search_stocks('삼성전자')['stocks'][0]['symbol'], '000002')
            self.assertEqual(market.search_stocks('999999')['stocks'][0]['market'], 'KOSDAQ')
            self.assertEqual(market.search_stocks('없는종목')['total'], 0)
            self.assertEqual(fetch.call_count, 3)

    def test_failure_not_empty_results(self):
        with patch.object(market, 'listed', side_effect=APIError('offline', 502)):
            with self.assertRaises(APIError):
                market.search_stocks('삼성')
        self.assertIsNone(market._search_catalog)
        for query in (' ', 'x'*81):
            with self.assertRaises(APIError):
                market.search_stocks(query)

    def test_type_filter_before_pagination(self):
        rows = [{'symbol': f'{i:06}', 'name': f'삼성{i}', 'market': 'KOSPI',
                 'kind': 'stock' if i % 2 else 'etf'} for i in range(30)]
        rows.append({'symbol': '999999', 'name': 'ETF라는 이름의 주식', 'market': 'KOSDAQ', 'kind': 'stock'})
        with patch.object(market, '_search_catalog', rows), patch.object(market, '_search_expires', time.monotonic()+60):
            result = market.search_stocks('', 2, 'etf', 'KOSPI')
            self.assertEqual(result['total'], 15)
            self.assertEqual(len(result['stocks']), 5)
            self.assertTrue(all(s['kind'] == 'etf' for s in result['stocks']))
            self.assertEqual(market.search_stocks('ETF', 1, 'stock')['total'], 1)
            self.assertEqual(market.search_stocks('삼성', 999, 'etf')['page'], 2)
            with self.assertRaises(APIError):
                market.search_stocks('삼성', kind='bad')

    def test_warm_failure_preserves_snapshot_without_extending_expiry(self):
        previous = [{'symbol': '005930'}]
        with patch.object(market, '_search_catalog', previous), patch.object(market, '_search_expires', 1), patch.object(market, 'listed', side_effect=APIError('offline')):
            with self.assertRaises(APIError):
                market.prepare_catalog(force=True)
            self.assertIs(market._search_catalog, previous)
            self.assertEqual(market._search_expires, 1)

    def test_warm_worker_starts_immediately_and_retries(self):
        stop = Mock()
        stop.is_set.side_effect = [False, False, True]
        with patch.object(market, 'prepare_catalog', side_effect=[APIError('offline'), []]) as prepare:
            market.warm_catalog(stop)
            self.assertEqual(prepare.call_count, 2)
            prepare.assert_called_with(force=True)
            self.assertEqual(stop.wait.call_count, 2)
