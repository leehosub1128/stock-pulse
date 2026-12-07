from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlencode, urlparse
import xml.etree.ElementTree as ET
import os
from .client import get_bytes, get_json
from ..errors import APIError

def news(query):
    if not query or len(query) > 120:
        raise APIError('검색어는 1~120자로 입력하세요.')
    url = 'https://news.google.com/rss/search?' + urlencode({'q': query, 'hl': 'ko', 'gl': 'KR', 'ceid': 'KR:ko'})
    try:
        root = ET.fromstring(get_bytes(url))
    except ET.ParseError:
        raise APIError('뉴스 응답을 읽을 수 없습니다.', 502) from None
    items, seen = [], set()
    for item in root.findall('./channel/item'):
        link = item.findtext('link', '')
        if urlparse(link).scheme not in ('https', 'http') or link in seen:
            continue
        try:
            published = parsedate_to_datetime(item.findtext('pubDate', '')).astimezone(timezone.utc).isoformat()
        except (TypeError, ValueError):
            published = None
        seen.add(link)
        items.append({'id': link, 'title': item.findtext('title', ''), 'source': item.findtext('source', 'Google News'),
                      'publishedAt': published, 'link': link})
    items.sort(key=lambda item: item['publishedAt'] or '', reverse=True)
    return {'items': items, 'source': 'Google News RSS', 'query': query}

def disclosures():
    key = os.getenv('DART_API_KEY')
    if not key:
        return {'configured': False, 'items': [], 'message': 'DART_API_KEY 설정 후 실제 공시가 표시됩니다.'}
    today = datetime.now(timezone(timedelta(hours=9))).date()
    params = {'crtfc_key': key, 'bgn_de': (today - timedelta(days=7)).strftime('%Y%m%d'),
              'end_de': today.strftime('%Y%m%d'), 'page_count': 30, 'sort': 'date', 'sort_mth': 'desc'}
    data = get_json('https://opendart.fss.or.kr/api/list.json?' + urlencode(params), 300)
    if data.get('status') not in ('000', '013'):
        raise APIError('DART 인증키 또는 제공처 응답을 확인하세요.', 502)
    return {'configured': True, 'items': [{'title': row['report_nm'], 'name': row['corp_name'],
              'date': row['rcept_dt'], 'link': 'https://dart.fss.or.kr/dsaf001/main.do?rcpNo=' + row['rcept_no']}
              for row in data.get('list', [])], 'source': '금융감독원 DART'}
