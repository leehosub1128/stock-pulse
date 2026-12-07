"""Broad discovery plus a local archive of real feed metadata, not article bodies."""
import hashlib
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from .news import news
from ..database import connect
from ..errors import APIError

TOPICS = {
    'market': ('국내 증시', '주식 OR 증시 OR 코스피 OR 코스닥 OR ETF OR 공매도'),
    'global': ('해외 증시', '미국증시 OR 나스닥 OR 뉴욕증시 OR 중국증시 OR 일본증시'),
    'company': ('기업·공시', '기업실적 OR 상장 OR 배당 OR 유상증자 OR 자사주 OR 인수합병 OR 공시'),
    'industry': ('산업·기술', '반도체 OR 인공지능 OR 이차전지 OR 바이오 OR 자동차 OR 조선업 OR 조선주 OR 방산'),
    'economy': ('금리·환율', '금리 OR 환율 OR 인플레이션 OR 연준 OR 한국은행 OR 국채'),
    'policy': ('정책·원자재', '관세 OR 무역 OR 수출 OR 유가 OR 원자재 OR 경제정책 OR 부동산'),
}
_lock = threading.Lock()
_last_refresh = {}


def collect(topic='all', query=''):
    key = (topic, query)
    # Ready pages must not wait behind an unrelated slow RSS search.
    cached = _last_refresh.get(key)
    if cached and time.monotonic() - cached[0] < 60:
        return cached[1]
    # Coalesce concurrent browser requests; never hold a SQLite transaction during network calls.
    with _lock:
        cached = _last_refresh.get(key)
        if cached and time.monotonic() - cached[0] < 60:
            return cached[1]
        searches = [('search', query)] if query else [(k, v[1]) for k, v in TOPICS.items() if topic in ('all', k)]
        def fetch(search):
            name, term = search
            try:
                return name, news(term)['items'], None
            except (APIError, KeyError, TypeError, ValueError):
                return name, [], f'{TOPICS.get(name, ("검색",))[0]} 수집 실패'
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(fetch, searches))
        now = datetime.now(timezone.utc).isoformat()
        failures, fetched = [], 0
        with connect() as db:
            for category, items, error in results:
                if error:
                    failures.append(error)
                for item in items:
                    normalized = re.sub(r'\s+', ' ', item['title']).strip().casefold()
                    if not normalized:
                        continue
                    identity = hashlib.sha256((normalized + '\n' + item['source'].casefold()).encode()).hexdigest()
                    db.execute('''INSERT INTO news_articles(id,title,source,link,published_at,collected_at)
                        VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING''',
                        (identity, item['title'], item['source'], item['link'], item['publishedAt'], now))
                    db.execute('INSERT OR IGNORE INTO news_topics(article_id,topic) VALUES(?,?)', (identity, category))
                    fetched += 1
        result = {'failures': failures, 'fetchedCount': fetched, 'checkedAt': now,
                  'allFailed': len(failures) == len(searches)}
        if len(_last_refresh) >= 64:
            _last_refresh.clear()
        _last_refresh[key] = (time.monotonic(), result)
        return result


def feed(topic='all', period='today', query='', page=1):
    if topic not in ('all', *TOPICS) or period not in ('today', '7d', 'all') or not 1 <= page <= 10000 or len(query) > 120:
        raise APIError('뉴스 조회 조건을 확인하세요.')
    query = query.strip()
    status = collect(topic, query)
    clauses, args = [], []
    if topic != 'all' and not query:
        clauses.append('EXISTS(SELECT 1 FROM news_topics t WHERE t.article_id=a.id AND t.topic=?)')
        args.append(topic)
    if query:
        clauses.append('(instr(lower(a.title),lower(?))>0 OR instr(lower(a.source),lower(?))>0)')
        args.extend([query, query])
    if period != 'all':
        now = datetime.now(timezone(timedelta(hours=9)))
        since = now.replace(hour=0, minute=0, second=0, microsecond=0) if period == 'today' else now - timedelta(days=7)
        clauses.append('a.published_at>=? AND a.published_at<=?')
        args.extend([since.astimezone(timezone.utc).isoformat(), now.astimezone(timezone.utc).isoformat()])
    where = ' AND '.join(clauses) or '1=1'
    with connect() as db:
        total = db.execute(f'SELECT count(*) FROM news_articles a WHERE {where}', args).fetchone()[0]
        rows = db.execute(f'''SELECT a.id,a.title,a.source,a.link,a.published_at AS publishedAt,
            a.collected_at AS collectedAt FROM news_articles a WHERE {where}
            ORDER BY a.published_at DESC,a.id LIMIT 30 OFFSET ?''', (*args, (page - 1) * 30)).fetchall()
    return {'items': [dict(r) for r in rows], 'total': total, 'page': page, 'hasNext': page * 30 < total,
            'topics': [{'id': k, 'name': v[0]} for k, v in TOPICS.items()], **status,
            'notice': 'Google News RSS 6개 주제 검색 · 같은 제목/언론사 중복 제거 · 모든 기사 수집을 보장하지 않으며 일부 비관련 기사가 포함될 수 있습니다. 과거 목록은 이 앱이 수집한 기사입니다.'}
