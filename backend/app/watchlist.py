from .database import connect
from .errors import APIError
from .providers.market import validate_symbol
from .providers.etf_names import display_name
from .providers import overseas_etf

def get(user_id):
    with connect() as db:
        rows = [dict(row) for row in db.execute('SELECT symbol,market,name,kind FROM watchlist WHERE user_id=? ORDER BY name', (user_id,))]
    known_etfs = {item['symbolCode'] for item in (overseas_etf._catalog or [])}
    for row in rows:
        if row['market'] in ('NASDAQ', 'NYSE', 'AMEX'):
            if row['kind'] == 'unknown' and row['symbol'] in known_etfs:
                row['kind'] = 'etf'
            if row['kind'] == 'etf':
                row['displayName'] = display_name(row['name'], row['symbol'])
    return rows

def toggle(user_id, body):
    symbol, market, name = body.get('symbol', ''), body.get('market', ''), body.get('name', '').strip()
    validate_symbol(symbol, market)
    kind = body.get('kind', 'unknown')
    if kind not in ('stock', 'etf', 'unknown'):
        raise APIError('종목 유형을 확인하세요.')
    if not 1 <= len(name) <= 300:
        raise APIError('종목명을 확인하세요.')
    with connect() as db:
        exists = db.execute('SELECT 1 FROM watchlist WHERE user_id=? AND symbol=?', (user_id, symbol)).fetchone()
        if exists:
            db.execute('DELETE FROM watchlist WHERE user_id=? AND symbol=?', (user_id, symbol))
        else:
            if db.execute('SELECT COUNT(*) FROM watchlist WHERE user_id=?', (user_id,)).fetchone()[0] >= 30:
                raise APIError('관심종목은 최대 30개까지 등록할 수 있습니다.')
            db.execute('INSERT INTO watchlist(user_id,symbol,market,name,kind) VALUES(?,?,?,?,?)', (user_id, symbol, market, name, kind))
    return get(user_id)
