import json
import mimetypes
import re
from pathlib import Path
import os
import time
from concurrent.futures import ThreadPoolExecutor
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from . import auth, watchlist, community, email_verification
from .errors import APIError
from .providers import market, news
from .providers.overseas_etf import etfs
from .providers.news_feed import feed
from .providers.quotes import quotes
from .providers.realtime import hub, symbols_from_query

ORIGINS = set(os.getenv('ALLOWED_ORIGINS', 'http://127.0.0.1:5174,http://localhost:5174').split(','))

if os.getenv('RENDER_EXTERNAL_URL'):
    ORIGINS.add(os.environ['RENDER_EXTERNAL_URL'].rstrip('/'))

class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(20)

    def log_message(self, *_):
        pass

    def token(self):
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get('Cookie', ''))
        except Exception:
            return ''
        return cookies['session'].value if 'session' in cookies else ''

    def user(self):
        user = auth.session_user(self.token())
        if not user:
            raise APIError('로그인이 필요합니다.', 401)
        return user

    def cookie(self, token):
        secure = '; Secure' if os.getenv('COOKIE_SECURE') == '1' else ''
        return f'session={token}; Path=/api; HttpOnly; SameSite=Strict; Max-Age={auth.SESSION_SECONDS if token else 0}{secure}'

    def send_json(self, data, status=200, cookie=None):
        body = json.dumps(data, ensure_ascii=False, allow_nan=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if cookie is not None:
            self.send_header('Set-Cookie', cookie)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        dist = os.getenv('STOCK_WEB_DIST')
        if dist and (path in ('/', '/index.html') or re.fullmatch(r'/assets/[a-zA-Z0-9_.-]+', path)):
            file = Path(dist) / ('index.html' if path in ('/', '/index.html') else path.lstrip('/'))
            if not file.is_file():
                return self.send_error(404)
            body = file.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-cache' if file.name == 'index.html' else 'public, max-age=31536000, immutable')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(body)
            return
        self.dispatch(False)

    def do_POST(self):
        self.dispatch(True)

    def stream(self, symbols):
        origin = self.headers.get('Origin')
        referer = urlparse(self.headers.get('Referer', ''))
        source = origin or (f'{referer.scheme}://{referer.netloc}' if referer.netloc else '')
        if source not in ORIGINS:
            raise APIError('허용되지 않은 실시간 요청입니다.', 403)
        client = hub.attach(symbols)
        try:
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
            self.send_header('Cache-Control', 'no-cache, no-store')
            self.send_header('X-Accel-Buffering', 'no')
            self.send_header('Connection', 'close')
            self.end_headers()
            self.close_connection = True
            while True:
                data = hub.snapshot(symbols)
                self.wfile.write(('data: ' + json.dumps(data, ensure_ascii=False, allow_nan=False) + '\n\n').encode())
                self.wfile.flush()
                time.sleep(1)
        except (OSError, TimeoutError):
            pass
        finally:
            hub.detach(client)

    def dispatch(self, writing):
        try:
            path = urlparse(self.path).path
            params = parse_qs(urlparse(self.path).query)
            param = lambda key, default='': params.get(key, [default])[0]
            if writing:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 32768:
                    raise APIError('요청 크기가 올바르지 않습니다.', 413)
                raw = self.rfile.read(length)
                if self.headers.get('Origin') not in ORIGINS or self.headers.get('X-Requested-With') != 'StockPulse':
                    raise APIError('허용되지 않은 요청입니다.', 403)
                if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                    raise APIError('JSON 요청이 필요합니다.', 415)
                body = json.loads(raw)
                if not isinstance(body, dict) or any(not isinstance(v, str) for v in body.values()):
                    raise APIError('입력값 형식을 확인하세요.')
                if path in ('/api/auth/email-code', '/api/auth/find-id', '/api/auth/reset-password'):
                    auth.throttle(self.client_address[0])
                    if path.endswith('reset-password'):
                        return self.send_json(auth.reset_password(body), cookie=self.cookie(''))
                    if path.endswith('find-id'):
                        body = {**body, 'purpose': 'find-id'}
                    elif body.get('purpose') not in ('register', 'reset'):
                        raise APIError('인증 목적을 확인하세요.')
                    return self.send_json(email_verification.request(body))
                if path in ('/api/auth/register', '/api/auth/login'):
                    auth.throttle(self.client_address[0])
                    user = auth.register(body) if path.endswith('register') else auth.login(body)
                    auth.logout(self.token())
                    return self.send_json({'user': user}, 201 if path.endswith('register') else 200, self.cookie(auth.new_session(user['id'])))
                if path == '/api/auth/logout':
                    auth.logout(self.token())
                    return self.send_json({'ok': True}, cookie=self.cookie(''))
                if path == '/api/watchlist':
                    return self.send_json({'items': watchlist.toggle(self.user()['id'], body)})
                if path in ('/api/community/post/create', '/api/community/comment/create'):
                    return self.send_json(community.create(self.user()['id'], body, '/comment/' in path), 201)
                if path in ('/api/community/post/delete', '/api/community/comment/delete'):
                    return self.send_json(community.remove(self.user()['id'], body.get('id', '0'), '/comment/' in path))
                if path in ('/api/community/post/edit', '/api/community/comment/edit'):
                    return self.send_json(community.edit(self.user()['id'], body, '/comment/' in path))
                if path in ('/api/community/post/restore', '/api/community/comment/restore'):
                    return self.send_json(community.restore(self.user()['id'], body, '/comment/' in path))
            else:
                if path in ('/api/community/post/history', '/api/community/comment/history'):
                    return self.send_json(community.history(self.user()['id'], param('id'), '/comment/' in path, param('page', '1')))
                if path == '/api/community/posts':
                    return self.send_json(community.posts(param('query'), param('page', '1')))
                if path == '/api/community/post':
                    return self.send_json(community.post(param('id'), param('page', '1')))
                if path == '/api/news/feed':
                    return self.send_json(feed(param('topic', 'all'), param('period', 'today'), param('query'), int(param('page', '1'))))
                if path == '/api/realtime/status':
                    return self.send_json(hub.snapshot(set()))
                if path == '/api/realtime/stream':
                    return self.stream(symbols_from_query(param('symbols')))
                if path == '/api/health':
                    return self.send_json({'ok': True})
                if path == '/api/quotes':
                    return self.send_json(quotes(param('symbols')))
                if path == '/api/overseas':
                    query = param('query', param('symbol')).strip()
                    kind = param('kind', 'stock')
                    if kind not in ('all', 'stock', 'etf'):
                        raise APIError('종목 유형을 확인하세요.')
                    if kind == 'etf':
                        return self.send_json(etfs(query, int(param('page', '1'))))
                    return self.send_json(market.search_overseas(query, kind) if query else market.listed_overseas(param('market', 'NASDAQ'), int(param('page', '1'))))
                if path == '/api/auth/me':
                    return self.send_json({'user': auth.session_user(self.token())})
                if path == '/api/listed':
                    return self.send_json(market.search_stocks('', int(param('page', '1')), param('kind', 'all'), param('market', 'KOSPI')) if param('kind', 'all') != 'all' else market.listed(param('market', 'KOSPI'), int(param('page', '1')), page_size=10))
                if path == '/api/stocks/search':
                    return self.send_json(market.search_stocks(param('query'), int(param('page', '1')), param('kind', 'all')))
                if path == '/api/chart':
                    return self.send_json(market.chart(param('symbol'), param('market', 'KOSPI'), param('period', '1d')))
                if path == '/api/fundamentals':
                    return self.send_json(market.fundamentals(param('symbol'), param('market', 'KOSPI')))
                if path == '/api/news':
                    return self.send_json(news.news(param('query', '코스피 OR 코스닥 OR 증시')))
                if path == '/api/disclosures':
                    return self.send_json(news.disclosures())
                if path == '/api/watchlist':
                    return self.send_json({'items': watchlist.get(self.user()['id'])})
                if path == '/api/market':
                    user = auth.session_user(self.token())
                    entries = watchlist.get(user['id']) if user and param('indicesOnly') != '1' else []
                    def fetch_stock(stock):
                        try:
                            return market.quote_stock(stock)
                        except (APIError, KeyError, TypeError, ValueError):
                            return {**stock, 'price': None, 'error': '시세 조회 실패'}
                    def fetch_index(name):
                        try:
                            return market.index(name)
                        except (APIError, KeyError, TypeError, ValueError):
                            return {'name': name, 'price': None, 'error': '지수 조회 실패'}
                    with ThreadPoolExecutor(max_workers=4) as pool:
                        indices = list(pool.map(fetch_index, ['KOSPI', 'KOSDAQ']))
                        stocks = list(pool.map(fetch_stock, entries))
                    return self.send_json({'indices': indices, 'stocks': stocks})
            raise APIError('요청한 API가 없습니다.', 404)
        except APIError as error:
            self.send_json({'error': str(error)}, error.status)
        except (ValueError, UnicodeError):
            self.send_json({'error': '요청값을 확인하세요.'}, 400)
        except (KeyError, TypeError, IndexError):
            self.send_json({'error': '외부 응답 형식이 변경되었거나 데이터가 없습니다.'}, 502)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception:
            self.send_json({'error': '서버 오류가 발생했습니다.'}, 500)
