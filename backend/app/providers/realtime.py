"""Shared KIS KRX market-data connection. No orders or account data APIs."""
import json
import os
import re
import threading
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from ..errors import APIError
from .market import number

KST = timezone(timedelta(hours=9))
TR_ID = 'H0STCNT0'
MAX_SYMBOLS = 31  # 30 favorites and one open chart, shared across browser tabs.


def symbols_from_query(value):
    symbols = set(filter(None, value.split(',')))
    if len(symbols) > MAX_SYMBOLS or any(not re.fullmatch(r'[0-9A-Z]{6}', s) for s in symbols):
        raise APIError('국내 종목코드 최대 31개를 선택하세요.')
    return symbols


def parse_ticks(raw):
    parts = raw.split('|', 3)
    if len(parts) != 4 or parts[0] != '0' or parts[1] != TR_ID:
        return []
    count = int(parts[2])
    values = parts[3].split('^')
    if not 1 <= count <= 100 or len(values) % count:
        raise ValueError('Invalid tick frame')
    width = len(values) // count
    if width < 46:
        raise ValueError('Incomplete tick')
    result = []
    for offset in range(0, len(values), width):
        row = values[offset:offset + width]
        if not re.fullmatch(r'[0-9A-Z]{6}', row[0]):
            raise ValueError('Invalid symbol')
        stamp = datetime.strptime(row[33] + row[1], '%Y%m%d%H%M%S').replace(tzinfo=KST)
        price, change, volume, value = [number(row[i]) for i in (2, 5, 13, 14)]
        if price is None or price <= 0 or volume is None or volume < 0 or value is None or value < 0:
            raise ValueError('Invalid quote')
        delta = number(row[4])
        if row[3] not in ('1', '2', '3', '4', '5') or change is None or delta is None:
            raise ValueError('Invalid change')
        sign = -1 if row[3] in ('4', '5') else 1
        result.append({'symbol': row[0], 'price': price, 'change': sign * abs(change),
                       'previousClose': price - sign * abs(delta), 'volume': volume, 'value': value,
                       'asOf': stamp.isoformat(), 'time': stamp.timestamp(), 'receivedAt': time.time(),
                       'currency': 'KRW', 'source': '한국투자증권 · KRX', 'live': True,
                       'valueText': None, 'error': None, 'detailsError': None})
    return result


def subscription(key, symbol, subscribe=True):
    return json.dumps({'header': {'approval_key': key, 'custtype': 'P',
                                 'tr_type': '1' if subscribe else '2', 'content-type': 'utf-8'},
                       'body': {'input': {'tr_id': TR_ID, 'tr_key': symbol}}})


def approval():
    body = json.dumps({'grant_type': 'client_credentials', 'appkey': os.environ['KIS_APP_KEY'],
                       'secretkey': os.environ['KIS_APP_SECRET']}).encode()
    request = urllib.request.Request('https://openapi.koreainvestment.com:9443/oauth2/Approval',
                                     data=body, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=10) as response:
        data = json.loads(response.read(65536))
    key = data.get('approval_key')
    if not isinstance(key, str) or not key:
        raise ValueError('Approval failed')
    return key


class RealtimeHub:
    def __init__(self):
        self.lock = threading.RLock()
        self.clients = {}
        self.quotes = {}
        self.errors = {}
        self.accepted = set()
        self.worker = None
        self.state = 'idle'
        self.message = '관심종목 또는 차트를 선택하면 연결합니다.'
        self.stop = threading.Event()

    def availability(self):
        if not os.getenv('KIS_APP_KEY') or not os.getenv('KIS_APP_SECRET'):
            return 'unconfigured', '실시간 미연결: 루트 .env에 KIS_APP_KEY와 KIS_APP_SECRET을 설정하고 백엔드를 재시작하세요.'
        try:
            import websockets.sync.client  # Optional until real-time is configured.
        except ImportError:
            return 'unavailable', '실시간 라이브러리 미설치: backend/requirements.txt를 설치하세요.'
        return None

    def desired(self):
        with self.lock:
            return set().union(*self.clients.values()) if self.clients else set()

    def attach(self, symbols):
        with self.lock:
            if len(self.clients) >= 8 or len(self.desired() | symbols) > MAX_SYMBOLS:
                raise APIError('실시간 공유 구독 한도에 도달했습니다. 다른 탭을 닫거나 종목을 줄여주세요.', 429)
            client = object()
            self.clients[client] = symbols
            if symbols and not self.availability() and (not self.worker or not self.worker.is_alive()):
                self.worker = threading.Thread(target=self.run, daemon=True)
                self.worker.start()
            return client

    def detach(self, client):
        with self.lock:
            self.clients.pop(client, None)

    def snapshot(self, symbols):
        with self.lock:
            state, message = self.availability() or (self.state, self.message)
            return {'state': state, 'message': message, 'serverTime': time.time(),
                    'quotes': {s: self.quotes[s] for s in symbols if s in self.quotes},
                    'subscribed': sorted(symbols & self.accepted),
                    'errors': {s: self.errors[s] for s in symbols if s in self.errors}}

    def status(self, state, message):
        with self.lock:
            self.state, self.message = state, message
            if state != 'connected':
                self.accepted.clear()
                self.quotes.clear()

    def handle(self, ws, raw):
        if not isinstance(raw, str):
            return
        if raw.startswith('0|'):
            ticks = parse_ticks(raw)
            with self.lock:
                wanted = self.desired()
                for tick in ticks:
                    symbol = tick['symbol']
                    if symbol in wanted and tick['time'] >= self.quotes.get(symbol, {}).get('time', 0):
                        self.quotes[symbol] = tick
            return
        if raw.startswith('1|'):
            return  # Encrypted account notifications are never subscribed to.
        data = json.loads(raw)
        header, body = data.get('header', {}), data.get('body', {})
        if header.get('tr_id') == 'PINGPONG':
            ws.pong(raw.encode())
        elif header.get('tr_id') == TR_ID:
            symbol = header.get('tr_key')
            with self.lock:
                if symbol not in self.desired():
                    return
                if body.get('rt_cd') != '0':
                    self.errors[symbol] = '구독 거절: API 권한·종목코드·구독 한도를 확인하세요.'
                    self.accepted.discard(symbol)
                    self.quotes.pop(symbol, None)
                elif not str(body.get('msg1', '')).startswith('UNSUB'):
                    self.accepted.add(symbol)
                    self.errors.pop(symbol, None)

    def run(self):
        from websockets.sync.client import connect
        key, key_until, retry = None, 0, 5
        while not self.stop.is_set():
            if not self.desired():
                self.status('idle', '관심종목 또는 차트를 선택하면 연결합니다.')
                self.stop.wait(1)
                continue
            try:
                self.status('connecting', '한국투자증권 실시간 시세 연결 중…')
                if not key or time.monotonic() >= key_until:
                    key = approval()
                    key_until = time.monotonic() + 23 * 3600
                # Official KIS endpoint uses ws://; never send App Secret on this channel.
                with connect('ws://ops.koreainvestment.com:21000', open_timeout=10,
                             close_timeout=3, ping_interval=20, ping_timeout=20, max_size=1_000_000) as ws:
                    active = set()
                    self.status('connected', 'KRX 연결됨 · 새 체결 대기 · 화면 반영 최대 1초')
                    connected_at = time.monotonic()
                    while not self.stop.is_set():
                        wanted = self.desired()
                        if not wanted:
                            break
                        if time.monotonic() >= key_until:
                            break
                        for symbol in sorted(active - wanted):
                            ws.send(subscription(key, symbol, False))
                            active.remove(symbol)
                            with self.lock:
                                self.quotes.pop(symbol, None)
                                self.accepted.discard(symbol)
                                self.errors.pop(symbol, None)
                            self.stop.wait(0.1)
                        for symbol in sorted(wanted - active):
                            ws.send(subscription(key, symbol))
                            active.add(symbol)
                            self.stop.wait(0.1)
                        try:
                            self.handle(ws, ws.recv(timeout=0.5))
                        except TimeoutError:
                            pass
                        if time.monotonic() - connected_at > 60:
                            retry = 5
            except Exception:
                # Never send provider responses/exception strings (may contain credentials) to clients/logs.
                self.status('reconnecting', f'실시간 연결 실패 · {retry}초 후 재시도. 키·네트워크·다른 KIS 연결을 확인하세요.')
                self.stop.wait(retry)
                retry = min(retry * 2, 60)
            finally:
                with self.lock:
                    self.accepted.clear()
                    self.quotes.clear()
                    self.errors.clear()


hub = RealtimeHub()
