import unittest
from unittest.mock import patch, Mock
from app.providers import overseas_etf as etf, market
from app.errors import APIError


class ETFTest(unittest.TestCase):
    def test_warm_worker_immediate_retry_and_shutdown(self):
        stop = Mock()
        stop.is_set.side_effect = [False, False, True]
        with patch.object(etf, 'catalog', side_effect=[APIError('offline'), []]) as prepare:
            etf.warm_catalog(stop)
            self.assertEqual(prepare.call_count, 2)
            prepare.assert_called_with(force=True)
            self.assertEqual([call.args[0] for call in stop.wait.call_args_list], [60, 540])

    def test_valid_snapshot_does_not_wait_for_background_refresh(self):
        old = [self.item()]
        lock = Mock()
        with patch.object(etf, '_catalog', old), patch.object(etf, '_expires', float('inf')), patch.object(etf, '_lock', lock), patch.object(etf, 'fetch_page') as fetch:
            self.assertIs(etf.catalog(), old)
            fetch.assert_not_called()

    def test_failed_refresh_preserves_snapshot_and_expiry(self):
        old = [self.item()]
        with patch.object(etf, '_catalog', old), patch.object(etf, '_expires', 123), patch.object(etf, 'fetch_page', side_effect=APIError('offline')) as fetch:
            with self.assertRaises(APIError):
                etf.catalog(force=True)
            fetch.assert_called_once_with(0, ttl=0)
            self.assertIs(etf._catalog, old)
            self.assertEqual(etf._expires, 123)

    def item(self, symbol='QQQ'):
        return {'symbolCode': symbol, 'itemName': 'Invesco QQQ Trust', 'exchangeCode': 'NASDAQ',
                'currencyType': 'USD', 'currentPrice': '100', 'investmentStrategyDesc': '나스닥 지수 반도체',
                'belongingThemes': [{'middleCategoryName': '나스닥100'}]}

    def test_korean_search_and_fresh_quote_failure(self):
        with patch.object(etf, 'catalog', return_value=[self.item()]), patch.object(etf, 'quote_stock', return_value={'symbol':'QQQ','price':123,'kind':'etf'}):
            for query in ('인베스코', '나스닥', '반도체', '큐큐큐', '인베스코 QQQ'):
                result = etf.etfs(query)
                self.assertEqual(result['total'], 1)
                self.assertEqual(result['stocks'][0]['price'], 123)
            self.assertEqual(etf.etfs('없는이름')['total'], 0)
        with patch.object(etf, 'catalog', return_value=[self.item()]), patch.object(etf, 'quote_stock', side_effect=APIError('offline')):
            row = etf.etfs('QQQ')['stocks'][0]
            self.assertIsNone(row['price'])
            self.assertIsNone(row['valueText'])

    def test_catalog_dedup_and_failure_not_published(self):
        with patch.object(etf, '_catalog', None), patch.object(etf, '_expires', 0), patch.object(etf, 'fetch_page', return_value={'items':[self.item(),self.item()], 'totalCount':2}):
            self.assertEqual(len(etf.catalog()), 1)
        with patch.object(etf, '_catalog', None), patch.object(etf, '_expires', 0), patch.object(etf, 'fetch_page', return_value={'items':[], 'totalCount':1}):
            with self.assertRaises(APIError):
                etf.catalog()
            self.assertIsNone(etf._catalog)

    def test_amex_quotes_and_stock_filter(self):
        with patch.object(market, 'get_json', return_value={'chart':{'result':[{'meta':{'exchangeName':'PCX','regularMarketPrice':100}}]}}):
            self.assertEqual(market.quote_stock({'symbol':'SPY','market':'AMEX'})['price'], 100)
        items = [{'code':'QQQ','name':'QQQ','typeCode':'NASDAQ','category':'stock','url':'/worldstock/etf/QQQ.O'},
                 {'code':'AAPL','name':'애플','typeCode':'NASDAQ','category':'stock','url':'/worldstock/stock/AAPL.O/total'}]
        with patch.object(market,'get_json',return_value={'items':items}), patch.object(market,'quote_stock',side_effect=lambda stock,**kwargs:stock):
            rows=market.search_overseas('test','stock')['stocks']
            self.assertEqual([s['symbol'] for s in rows],['AAPL'])

    def test_list_pagination_and_currency(self):
        item=self.item('SPY');item.update(exchangeCode='AMEX',tradingValue='1200000')
        with patch.object(etf,'fetch_page',return_value={'items':[item],'totalCount':11}) as fetch:
            result=etf.etfs(page=2)
            fetch.assert_called_with(1,size=10)
            self.assertEqual(result['totalPages'],2)
            self.assertFalse(result['hasNext'])
            self.assertEqual(result['stocks'][0]['valueText'],'1,200,000 USD')
