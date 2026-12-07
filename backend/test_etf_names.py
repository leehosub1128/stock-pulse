import unittest
from unittest.mock import patch
from app.providers.etf_names import display_name
from app.providers import overseas_etf as etf


class ETFNamesTest(unittest.TestCase):
    def test_phrase_order_and_qualifiers(self):
        examples = [
            ('Invesco S&P 500 Equal Weight ETF', '인베스코 S&P 500 동일가중 ETF'),
            ('Vanguard Short-Term Corporate Bond ETF', '뱅가드 단기 회사채 ETF'),
            ('Direxion Daily Semiconductor Bull 3X ETF', '디렉시온 일일 반도체 상승 3X ETF'),
            ('Invesco Senior Loan ETF', '인베스코 선순위 대출 ETF'),
            ('Invesco Optimum Yld Dvsfd Cmd Str No K-1 ETF', '인베스코 최적 수익률 분산 원자재 전략 K-1 서류 없음 ETF'),
            ('Global X Nasdaq 100 Covered Call ETF', '글로벌 X 나스닥 100 커버드콜 ETF'),
        ]
        for original, expected in examples:
            self.assertEqual(display_name(original, 'TEST'), expected)
        self.assertEqual(display_name('Unknownbrand ABC', 'ABC'), 'ABC 상장지수펀드')
        self.assertIn('3X', display_name('Daily Bear 3X ETF', 'TEST'))

    def test_full_display_name_and_partial_name_search(self):
        names = ['Invesco Senior Loan ETF', 'Global X Nasdaq 100 Covered Call ETF',
                 'Vanguard Short-Term Corporate Bond ETF', 'Unknownbrand ABC']
        items = [{'symbolCode':f'ETF{index}', 'itemName':name, 'exchangeCode':'NASDAQ',
                  'currencyType':'USD'} for index,name in enumerate(names)]
        # Valid provider symbols, unrelated to display text.
        for item, symbol in zip(items, ['BKLN','QYLD','VCSH','ABC']):
            item['symbolCode'] = symbol
            item['_searchText'] = etf.search_text(item)
        with patch.object(etf,'catalog',return_value=items), patch.object(etf,'quote_stock',side_effect=lambda stock,**kwargs:{**stock,'price':100}):
            for item in items:
                label=display_name(item['itemName'],item['symbolCode'])
                result=etf.etfs(label)
                self.assertEqual(result['stocks'][0]['symbol'],item['symbolCode'])
                self.assertEqual(result['stocks'][0]['displayName'],label)
                self.assertEqual(result['stocks'][0]['name'],item['itemName'])
            for text, symbol in [('선순위 대출','BKLN'),('커버드콜','QYLD'),('단기 회사채','VCSH')]:
                self.assertEqual(etf.etfs(text)['stocks'][0]['symbol'],symbol)
