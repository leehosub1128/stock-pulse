"""Offline regression checks; test accounts only exist in a temporary database."""
import http.client
import json
import os
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.parse import quote
from datetime import datetime, timezone, timedelta
from app import auth, database, email_verification
from app.errors import APIError
from app.http import Handler
from app.providers import market, news
from app.providers import news_feed

class AppTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {'STOCK_DB': self.temp.name + '/test.sqlite3'})
        self.env.start()
        database.initialize()
        self.registrations = {}
        news_feed._last_refresh.clear()
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()
        self.env.stop(); self.temp.cleanup()

    def request(self, path, body=None, cookie='', origin='http://127.0.0.1:5174'):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=10)
        headers = {'Cookie': cookie, 'Origin': origin, 'X-Requested-With': 'StockPulse', 'Content-Type': 'application/json'}
        connection.request('GET' if body is None else 'POST', '/api' + path, json.dumps(body) if body is not None else None, headers)
        response = connection.getresponse()
        result = response.status, json.loads(response.read()), response.getheader('Set-Cookie', '')
        connection.close()
        return result

    def registration(self, username='testuser'):
        if username not in self.registrations:
            body = {'username': username, 'name': '테스트 사용자', 'password': 'TestPassword123!', 'passwordConfirm': 'TestPassword123!', 'email': username + '@example.com', 'phone': '010-1234-5678'}
            with patch('app.mailer.settings'), patch('app.mailer.send_email'), patch('app.email_verification.secrets.randbelow', return_value=123456):
                result = email_verification.request({**body, 'purpose': 'register'})
            self.registrations[username] = {**body, 'challengeId': result['challengeId'], 'code': '123456'}
        return dict(self.registrations[username])

    def test_email_recovery_http_routes(self):
        body = self.registration()
        status, _, cookie = self.request('/auth/register', body)
        self.assertEqual(status, 201)
        with database.connect() as db:
            db.execute('UPDATE email_challenges SET created_at=created_at-61')
        with patch('app.mailer.settings'), patch('app.mailer.send_email') as sender, patch('app.email_verification.secrets.randbelow', return_value=234567):
            self.assertEqual(self.request('/auth/email-code', {**body, 'purpose': 'reset'}, origin='https://untrusted.example')[0], 403)
            sender.assert_not_called()
            status, result, _ = self.request('/auth/email-code', {**body, 'purpose': 'reset'})
            self.assertEqual(status, 200)
            self.assertNotIn('234567', str(result))
            reset = {**body, 'challengeId': result['challengeId'], 'code': '234567', 'password': 'ChangedPassword123!', 'passwordConfirm': 'ChangedPassword123!'}
            status, _, cleared_cookie = self.request('/auth/reset-password', reset, cookie)
            self.assertEqual(status, 200)
            self.assertIn('Max-Age=0', cleared_cookie)
            self.assertIsNone(self.request('/auth/me', cookie=cookie)[1]['user'])
            self.assertEqual(self.request('/auth/login', reset)[0], 200)
            with database.connect() as db:
                db.execute('UPDATE email_challenges SET created_at=created_at-61')
            self.assertEqual(self.request('/auth/find-id', {key: body[key] for key in ('name', 'phone', 'email')})[0], 200)
            self.assertIn(body['username'], sender.call_args.args[2])

    def test_auth_and_private_watchlist(self):
        body = self.registration()
        self.assertEqual(self.request('/auth/register', {**body, 'name': ' '})[0], 400)
        self.assertEqual(self.request('/auth/register', {**body, 'passwordConfirm': 'wrong'})[0], 400)
        status, data, cookie = self.request('/auth/register', body)
        self.assertEqual(status, 201)
        self.assertEqual(data['user']['name'], '테스트 사용자')
        self.assertNotIn('password_hash', data['user'])
        self.assertIn('HttpOnly', cookie); self.assertIn('SameSite=Strict', cookie)
        with database.connect() as db:
            self.assertNotEqual(db.execute('SELECT password_hash FROM users').fetchone()[0], body['password'])
        self.assertEqual(self.request('/auth/register', body)[0], 400)  # Used verification cannot be replayed.
        self.assertEqual(self.request('/auth/login', {'username': 'testuser', 'password': 'wrong'})[0], 401)
        self.assertEqual(self.request('/auth/login', {'username': 'TESTUSER', 'password': body['password']})[0], 200)
        self.assertEqual(self.request('/auth/me', cookie=cookie)[1]['user']['username'], 'testuser')
        stock = {'symbol': '005930', 'name': '삼성전자', 'market': 'KOSPI'}
        self.assertEqual(self.request('/watchlist', stock)[0], 401)
        self.assertEqual(self.request('/watchlist', stock, cookie, 'https://untrusted.example')[0], 403)
        self.assertEqual(len(self.request('/watchlist', stock, cookie)[1]['items']), 1)
        second_cookie = self.request('/auth/register', self.registration('seconduser'))[2]
        self.assertEqual(self.request('/watchlist', cookie=second_cookie)[1]['items'], [])
        self.assertEqual(len(self.request('/watchlist', cookie=cookie)[1]['items']), 1)
        self.assertEqual(self.request('/watchlist', stock, cookie)[1]['items'], [])
        with database.connect() as db:
            db.execute('UPDATE sessions SET expires_at=0 WHERE user_id=?', (data['user']['id'],))
        self.assertEqual(self.request('/watchlist', cookie=cookie)[0], 401)
        cookie = self.request('/auth/login', {'username': 'testuser', 'password': body['password']})[2]
        self.assertEqual(self.request('/auth/logout', {}, cookie)[0], 200)
        self.assertIsNone(self.request('/auth/me', cookie=cookie)[1]['user'])
        self.assertEqual(self.request('/watchlist', cookie=cookie)[0], 401)

    def test_validation_and_throttle(self):
        self.assertEqual(self.request('/realtime/stream?symbols=../../')[0], 400)
        self.assertEqual(self.request('/realtime/stream?symbols=005930', origin='https://untrusted.example')[0], 403)
        with patch.dict(os.environ, {'KIS_APP_KEY': '', 'KIS_APP_SECRET': ''}):
            self.assertEqual(self.request('/realtime/status')[1]['state'], 'unconfigured')
        self.assertEqual(self.request('/auth/register', {'username': []})[0], 400)
        self.assertEqual(self.request('/listed?page=abc')[0], 400)
        self.assertEqual(self.request('/chart?symbol=../../etc&market=KOSPI')[0], 400)
        body = {'username': 'missing', 'password': 'wrong'}
        for _ in range(15):
            self.assertEqual(self.request('/auth/login', body)[0], 401)
        self.assertEqual(self.request('/auth/login', body)[0], 429)

    def test_etf_watchlist_retains_identity_without_quote_provider(self):
        cookie = self.request('/auth/register', self.registration())[2]
        stock = {'symbol':'BKLN', 'market':'AMEX', 'name':'Invesco Senior Loan ETF', 'kind':'etf'}
        result = self.request('/watchlist', stock, cookie)
        self.assertEqual(result[0],200)
        with patch('app.providers.market.get_json',side_effect=APIError('offline')):
            row = self.request('/watchlist',cookie=cookie)[1]['items'][0]
            self.assertEqual(row['displayName'],'인베스코 선순위 대출 ETF')
            self.assertEqual(row['name'],stock['name'])
            self.assertEqual(row['symbol'],'BKLN')
            self.assertEqual(row['kind'],'etf')
        database.initialize()
        self.assertEqual(self.request('/watchlist',cookie=cookie)[1]['items'][0]['name'],stock['name'])
        with patch.object(market,'quote_stock') as quote, patch.object(market,'index',return_value={}):
            self.request('/market?indicesOnly=1',cookie=cookie)
            quote.assert_not_called()
        self.assertEqual(self.request('/watchlist',stock,cookie)[1]['items'],[])

    def test_no_fabricated_data_on_failure(self):
        with patch('app.providers.market.get_json', side_effect=APIError('offline', 502)):
            self.assertEqual(self.request('/listed')[0], 502)
            result = self.request('/market')[1]
            self.assertTrue(all(item['price'] is None for item in result['indices']))
            self.assertEqual(result['stocks'], [])
        with patch('app.providers.news.get_bytes', side_effect=APIError('offline', 502)):
            self.assertEqual(self.request('/news')[0], 502)
        with patch.dict(os.environ, {'DART_API_KEY': ''}):
            self.assertFalse(self.request('/disclosures')[1]['configured'])

    def test_name_migration_preserves_account(self):
        user = auth.register(self.registration())
        with database.connect() as db:
            db.execute('ALTER TABLE users DROP COLUMN name')
        database.initialize()
        database.initialize()
        with database.connect() as db:
            saved = db.execute('SELECT * FROM users WHERE id=?', (user['id'],)).fetchone()
        self.assertEqual(saved['username'], 'testuser')
        self.assertIsNone(saved['name'])
        self.assertEqual(self.request('/auth/login', {'username': 'testuser', 'password': self.registration()['password']})[0], 200)

    def test_provider_parsing(self):
        market.validate_symbol('0126Z0', 'KOSPI')
        self.assertIsNone(market.number('N/A'))
        self.assertIsNone(market.number(None))
        self.assertIsNone(market.number('nan'))
        self.assertEqual(market.number('12,345'), 12345)
        rss = b'<rss><channel><item><title>Test</title><link>https://example.com/news</link><pubDate>Wed, 14 Oct 2026 01:00:00 GMT</pubDate><source>Publisher</source></item><item><title>Unsafe</title><link>javascript:alert(1)</link></item></channel></rss>'
        with patch('app.providers.news.get_bytes', return_value=rss):
            parsed = news.news('test')
        self.assertEqual(len(parsed['items']), 1)
        self.assertEqual(parsed['items'][0]['publishedAt'], '2026-10-14T01:00:00+00:00')
        self.assertEqual(parsed['items'][0]['source'], 'Publisher')

    def test_community_permissions_and_privacy(self):
        self.assertEqual(self.request('/community/post/create', {'title': 'test', 'body': 'body'})[0], 401)
        owner = self.request('/auth/register', self.registration())[2]
        other = self.request('/auth/register', self.registration('seconduser'))[2]
        self.assertEqual(self.request('/community/post/create', {'title': ' ', 'body': 'body'}, owner)[0], 400)
        status, created, _ = self.request('/community/post/create', {'title': '<script>test</script>', 'body': '본문\n' * 1000}, owner)
        self.assertEqual(status, 201)
        post_id = str(created['id'])
        comment_id = str(self.request('/community/comment/create', {'postId': post_id, 'body': '댓글'}, other)[1]['id'])
        detail = self.request('/community/post?id=' + post_id)[1]
        self.assertEqual(detail['post']['author'], 'testuser')
        self.assertEqual(len(detail['comments']), 1)
        self.assertNotIn('email', json.dumps(detail))
        self.assertNotIn('phone', json.dumps(detail))
        self.assertNotIn('테스트 사용자', json.dumps(detail, ensure_ascii=False))
        self.assertEqual(self.request('/community/post/delete', {'id': post_id}, other)[0], 403)
        self.assertEqual(self.request('/community/comment/delete', {'id': comment_id}, owner)[0], 403)
        self.assertEqual(self.request('/community/comment/delete', {'id': comment_id}, other)[0], 200)
        self.assertEqual(self.request('/community/posts')[1]['items'][0]['commentCount'], 0)
        self.assertEqual(self.request('/community/post/delete', {'id': post_id}, owner)[0], 200)
        self.assertEqual(self.request('/community/posts')[1]['items'], [])
        self.assertEqual(self.request('/community/post?id=' + post_id)[0], 404)
        self.assertEqual(self.request('/community/comment/create', {'postId': post_id, 'body': 'x'}, other)[0], 404)
        with database.connect() as db:
            self.assertIsNotNone(db.execute('SELECT deleted_at FROM posts WHERE id=?', (post_id,)).fetchone()[0])

    def test_community_edit_permissions_validation_and_persistence(self):
        owner = self.request('/auth/register', self.registration())[2]
        other = self.request('/auth/register', self.registration('seconduser'))[2]
        pid = str(self.request('/community/post/create', {'title': '원본', 'body': '본문'}, owner)[1]['id'])
        cid = str(self.request('/community/comment/create', {'postId': pid, 'body': '댓글'}, owner)[1]['id'])
        post = {'id': pid, 'title': '수정 제목', 'body': '새 본문\n한글'}
        comment = {'id': cid, 'body': '수정 댓글\n두 번째 줄'}
        for route, payload in [('/community/post/edit', post), ('/community/comment/edit', comment)]:
            self.assertEqual(self.request(route, payload)[0], 401)
            self.assertEqual(self.request(route, payload, other)[0], 403)
            self.assertEqual(self.request(route, {**payload, 'body': ' '}, owner)[0], 400)
            self.assertEqual(self.request(route, {**payload, 'body': 'x' * 4001}, owner)[0], 400)
            self.assertEqual(self.request(route, payload, owner, 'https://untrusted.example')[0], 403)
            self.assertEqual(self.request(route, payload, owner)[0], 200)
        detail = self.request('/community/post?id=' + pid)[1]
        self.assertEqual(detail['post']['title'], post['title'])
        self.assertEqual(detail['post']['body'], post['body'])
        self.assertEqual(detail['comments'][0]['body'], comment['body'])
        self.assertEqual(len(self.request('/community/posts?query=' + quote('수정'))[1]['items']), 1)
        self.assertEqual(self.request('/community/post/edit', {**post, 'title': ' '}, owner)[0], 400)
        self.request('/community/post/delete', {'id': pid}, owner)
        self.assertEqual(self.request('/community/post/edit', post, owner)[0], 403)
        self.assertEqual(self.request('/community/comment/edit', comment, owner)[0], 403)

    def test_revision_history_permissions_order_and_noop(self):
        owner = self.request('/auth/register', self.registration())[2]
        other = self.request('/auth/register', self.registration('seconduser'))[2]
        pid = str(self.request('/community/post/create', {'title': '원제목', 'body': '원본문'}, owner)[1]['id'])
        cid = str(self.request('/community/comment/create', {'postId': pid, 'body': '원댓글'}, owner)[1]['id'])
        for kind, item_id, original in [('post', pid, '원본문'), ('comment', cid, '원댓글')]:
            route = f'/community/{kind}'
            history = route + '/history?id=' + item_id
            self.assertEqual(self.request(history)[0], 401)
            self.assertEqual(self.request(history, cookie=other)[0], 403)
            self.assertEqual(self.request(history, cookie=owner)[1]['items'], [])
            for i in range(22):
                body = {'id': item_id, 'title': f'제목{i}', 'body': f'본문{i}'}
                self.assertEqual(self.request(route + '/edit', body, owner)[0], 200)
            self.request(route + '/edit', body, owner)
            first = self.request(history, cookie=owner)[1]
            self.assertEqual(first['current']['body'], '본문21')
            self.assertEqual(first['items'][0]['body'], '본문20')
            self.assertEqual(len(first['items']), 20)
            self.assertTrue(first['hasNext'])
            self.assertTrue(first['items'][0]['replacedAt'])
            second = self.request(history + '&page=2', cookie=owner)[1]
            self.assertEqual(len(second['items']), 2)
            self.assertEqual(second['items'][-1]['body'], original)
            self.assertFalse(second['hasNext'])
            self.assertEqual(self.request(route + '/edit', {**body, 'body': ' '}, owner)[0], 400)
            self.assertEqual(self.request(history + '&page=2', cookie=owner)[1], second)
        database.initialize()
        detail = self.request('/community/post?id=' + pid)[1]
        self.assertTrue(detail['post']['updatedAt'])
        self.assertTrue(detail['comments'][0]['updatedAt'])
        self.assertTrue(self.request('/community/posts')[1]['items'][0]['updatedAt'])
        self.request('/community/comment/delete', {'id': cid}, owner)
        self.assertEqual(self.request('/community/comment/history?id=' + cid, cookie=owner)[0], 403)
        self.request('/community/post/delete', {'id': pid}, owner)
        self.assertEqual(self.request('/community/post/history?id=' + pid, cookie=owner)[0], 403)

    def test_history_migration_keeps_existing_posts(self):
        cookie = self.request('/auth/register', self.registration())[2]
        pid = str(self.request('/community/post/create', {'title': '기존 글', 'body': '기존 본문'}, cookie)[1]['id'])
        with database.connect() as db:
            db.execute('ALTER TABLE posts DROP COLUMN updated_at')
            db.execute('ALTER TABLE comments DROP COLUMN updated_at')
        database.initialize()
        database.initialize()
        detail = self.request('/community/post?id=' + pid)[1]['post']
        self.assertEqual(detail['body'], '기존 본문')
        self.assertIsNone(detail['updatedAt'])
        self.request('/community/post/edit', {'id': pid, 'title': '새 제목', 'body': '새 본문'}, cookie)
        self.assertEqual(self.request('/community/post/history?id=' + pid, cookie=cookie)[1]['items'][0]['body'], '기존 본문')

    def test_restore_preserves_history_and_enforces_ownership(self):
        owner = self.request('/auth/register', self.registration())[2]
        other = self.request('/auth/register', self.registration('seconduser'))[2]
        pid = str(self.request('/community/post/create', {'title': '원제목', 'body': '원본문'}, owner)[1]['id'])
        cid = str(self.request('/community/comment/create', {'postId': pid, 'body': '원댓글'}, owner)[1]['id'])
        for kind, item_id, original in [('post', pid, '원본문'), ('comment', cid, '원댓글')]:
            route = '/community/' + kind
            history = route + '/history?id=' + item_id
            self.request(route + '/edit', {'id': item_id, 'title': '수정제목', 'body': '수정내용'}, owner)
            before = self.request(history, cookie=owner)[1]
            payload = {'id': item_id, 'revisionId': str(before['items'][0]['id']), 'expectedSavedAt': before['current']['savedAt']}
            self.assertEqual(self.request(route + '/restore', payload)[0], 401)
            self.assertEqual(self.request(route + '/restore', payload, other)[0], 403)
            self.assertEqual(self.request(route + '/restore', {**payload, 'revisionId': '999999'}, owner)[0], 404)
            self.assertEqual(self.request(route + '/restore', {**payload, 'expectedSavedAt': 'old'}, owner)[0], 409)
            result = self.request(route + '/restore', payload, owner)
            self.assertEqual(result[0], 200)
            self.assertTrue(result[1]['changed'])
            after = self.request(history, cookie=owner)[1]
            self.assertEqual(after['current']['body'], original)
            if kind == 'post':
                self.assertEqual(after['current']['title'], '원제목')
            self.assertEqual(after['items'][0]['body'], '수정내용')
            self.assertEqual(after['items'][0]['restoredFrom'], int(payload['revisionId']))
            self.assertEqual(len(after['items']), 2)
            self.assertEqual(self.request(route + '/restore', payload, owner)[0], 409)
            payload['expectedSavedAt'] = after['current']['savedAt']
            self.assertFalse(self.request(route + '/restore', payload, owner)[1]['changed'])
            self.assertEqual(len(self.request(history, cookie=owner)[1]['items']), 2)
        # A revision belonging to a different object must never be accepted.
        post_history = self.request('/community/post/history?id=' + pid, cookie=owner)[1]
        comment_history = self.request('/community/comment/history?id=' + cid, cookie=owner)[1]
        wrong = {'id': cid, 'revisionId': str(post_history['items'][0]['id']), 'expectedSavedAt': comment_history['current']['savedAt']}
        self.assertEqual(self.request('/community/comment/restore', wrong, owner)[0], 404)
        self.request('/community/post/delete', {'id': pid}, owner)
        self.assertEqual(self.request('/community/post/restore', {'id': pid, 'revisionId': '1'}, owner)[0], 403)
        self.assertEqual(self.request('/community/comment/restore', wrong, owner)[0], 403)

    def test_community_throttle_and_pagination(self):
        cookie = self.request('/auth/register', self.registration())[2]
        for i in range(5):
            self.assertEqual(self.request('/community/post/create', {'title': str(i), 'body': 'body'}, cookie)[0], 201)
        self.assertEqual(self.request('/community/post/create', {'title': 'too many', 'body': 'body'}, cookie)[0], 429)
        self.assertEqual(self.request('/community/posts?page=0')[0], 400)
        self.assertEqual(len(self.request('/community/posts?query=2')[1]['items']), 1)
        self.assertEqual(self.request('/community/posts?page=2')[1]['items'], [])

    def test_news_archive_dedup_today_and_failure(self):
        now = datetime.now(timezone.utc)
        articles = [{'title': '실적 뉴스', 'source': '언론사', 'link': 'https://example.com/1', 'publishedAt': (now-timedelta(seconds=1)).isoformat()},
                    {'title': '이전 뉴스', 'source': '언론사', 'link': 'https://example.com/2', 'publishedAt': (now-timedelta(days=2)).isoformat()}]
        with patch('app.providers.news_feed.news', return_value={'items': articles}) as fetch:
            today = self.request('/news/feed')[1]
            self.assertEqual(today['total'], 1)
            self.assertEqual(fetch.call_count, 6)
            all_news = self.request('/news/feed?period=all')[1]
            self.assertEqual(all_news['total'], 2)
            self.assertEqual(fetch.call_count, 6)
            self.assertEqual(self.request('/news/feed?period=all&page=2')[1]['items'], [])
        news_feed._last_refresh.clear()
        with patch('app.providers.news_feed.news', side_effect=APIError('offline', 502)):
            result = self.request('/news/feed?period=all')[1]
            self.assertTrue(result['allFailed'])
            self.assertEqual(result['total'], 2)
            self.assertEqual(len(result['failures']), 6)
        self.assertEqual(self.request('/news/feed?topic=invalid')[0], 400)
        self.assertEqual(self.request('/news/feed?page=0')[0], 400)

    def test_cached_news_does_not_wait_for_another_search(self):
        cached = {'checkedAt': 'cached', 'failures': [], 'allFailed': False}
        news_feed._last_refresh[('all', '')] = (time.monotonic(), cached)
        finished = threading.Event()
        results = []
        def read_cached():
            results.append(news_feed.collect())
            finished.set()
        with news_feed._lock:
            reader = threading.Thread(target=read_cached)
            reader.start()
            ready = finished.wait(1)
        reader.join(2)
        self.assertTrue(ready, 'Cached news waited for unrelated collection')
        self.assertEqual(results, [cached])

if __name__ == '__main__':
    unittest.main()
