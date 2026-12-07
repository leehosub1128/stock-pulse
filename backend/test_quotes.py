import unittest
from unittest.mock import patch, MagicMock
from app.providers import market, client
from app.providers.quotes import quotes
from app.errors import APIError


class QuoteTest(unittest.TestCase):
    def test_selection_and_failure(self):
        with patch('app.providers.quotes.quote_stock', return_value={'symbol': '005930', 'price': 100}) as fetch:
            result = quotes('KOSPI:005930,KOSPI:005930')
            self.assertEqual(len(result['stocks']), 1)
            self.assertTrue(result['stocks'][0]['polling'])
            self.assertTrue(fetch.call_args.kwargs['fast'])
        for selection in ('KOSPI:../', 'bad', ','.join(f'KOSPI:{i:06}' for i in range(32))):
            with self.assertRaises(APIError):
                quotes(selection)
        with patch('app.providers.quotes.quote_stock', side_effect=APIError('offline')):
            self.assertIsNone(quotes('NASDAQ:AAPL')['stocks'][0]['price'])

    def test_fast_ttl_and_us_metadata(self):
        meta = {'exchangeName': 'NMS', 'longName': 'Apple Inc.', 'regularMarketPrice': 120,
                'chartPreviousClose': 100, 'regularMarketTime': 123, 'currency': 'USD'}
        with patch.object(market, 'get_json', return_value={'chart': {'result': [{'meta': meta}]}}) as fetch:
            result = market.quote_stock({'symbol': 'AAPL', 'market': 'NASDAQ'}, fast=True)
            self.assertEqual(result['name'], 'Apple Inc.')
            self.assertEqual(result['currency'], 'USD')
            self.assertEqual(fetch.call_args.args[1], 15)
            meta['exchangeName'] = 'NYQ'
            with self.assertRaises(APIError):
                market.quote_stock({'symbol': 'IBM', 'market': 'NASDAQ'})
        with patch.object(market, 'get_json', return_value={'itemCode': '005930', 'stockName': '삼성전자', 'closePrice': '100'} ) as fetch, patch.object(market, 'fundamentals', return_value={'metrics': []}):
            market.quote_stock({'symbol': '005930', 'market': 'KOSPI'}, fast=True)
            self.assertEqual(fetch.call_args.args[1], 5)

    def test_short_ttl_does_not_reuse_long_cache(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'new'
        with patch.dict(client._cache, {'https://example.com': (160, b'old', 100)}, clear=True), patch.object(client.time, 'monotonic', return_value=110), patch.object(client.urllib.request, 'urlopen', return_value=response):
            self.assertEqual(client.get_bytes('https://example.com', 5), b'new')
