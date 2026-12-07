import json
import time
import threading
import urllib.request
from ..errors import APIError

_cache = {}
_lock = threading.Lock()

def get_bytes(url, ttl=60):
    with _lock:
        cached = _cache.get(url)
        if cached and cached[0] > time.monotonic() and time.monotonic() - cached[2] < ttl:
            return cached[1]
    try:
        request = urllib.request.Request(url, headers={'User-Agent': 'StockPulse/1.0'})
        with urllib.request.urlopen(request, timeout=10) as response:
            data = response.read(5_000_001)
        if len(data) > 5_000_000:
            raise ValueError('response too large')
    except (OSError, ValueError):
        raise APIError('외부 데이터 제공처에 연결할 수 없습니다. 잠시 후 다시 시도하세요.', 502) from None
    with _lock:
        if len(_cache) > 256:
            _cache.clear()
        stored = time.monotonic()
        _cache[url] = (stored + ttl, data, stored)
    return data

def get_json(url, ttl=60):
    try:
        return json.loads(get_bytes(url, ttl))
    except (ValueError, UnicodeError):
        raise APIError('데이터 제공처의 응답을 읽을 수 없습니다.', 502) from None
