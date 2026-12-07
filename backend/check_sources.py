"""Explicit live source smoke test. No database writes or fake fallbacks."""
from app.providers import market, news

def main():
    checks = {
        'KOSPI list': lambda: len(market.listed('KOSPI', 1)['stocks']),
        'KOSDAQ list': lambda: len(market.listed('KOSDAQ', 1)['stocks']),
        'KOSPI index': lambda: market.index('KOSPI'),
        'KOSDAQ index': lambda: market.index('KOSDAQ'),
        'stock quote': lambda: market.quote_stock({'symbol': '005930', 'market': 'KOSPI'}),
        'Yahoo chart': lambda: len(market.chart('005930', 'KOSPI')['points']),
        'news RSS': lambda: len(news.news('코스피 OR 코스닥')['items']),
        'DART': lambda: news.disclosures()['configured'],
    }
    failures = 0
    for name, operation in checks.items():
        try:
            print(name, operation(), flush=True)
        except Exception as error:
            failures += 1
            print(name, type(error).__name__, str(error), flush=True)
    return failures

if __name__ == '__main__':
    raise SystemExit(main())
