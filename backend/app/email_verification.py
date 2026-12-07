import hashlib
import hmac
import json
import re
import secrets
import time
from .database import connect
from .errors import APIError
from . import mailer

NOTICE = '입력한 정보가 일치하면 이메일을 발송합니다. 스팸함도 확인해 주세요.'


def identity(body, purpose):
    email = body.get('email', '').strip().lower()
    if len(email) > 254 or not re.fullmatch(r'[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+', email):
        raise APIError('이메일 형식을 확인하세요.')
    fields = [email]
    if purpose != 'register':
        name = body.get('name', '').strip()
        phone = re.sub(r'[\s()-]', '', body.get('phone', ''))
        username = body.get('username', '').strip().lower()
        if not 1 <= len(name) <= 50 or not re.fullmatch(r'\+?[0-9]{9,15}', phone):
            raise APIError('이름과 전화번호를 확인하세요.')
        fields += [name, phone]
        if purpose == 'reset':
            if not re.fullmatch(r'[a-z0-9_]{4,24}', username):
                raise APIError('아이디를 확인하세요.')
            fields.append(username)
    return email, hashlib.sha256(json.dumps(fields, ensure_ascii=False).encode()).hexdigest()


def matching_user(db, body, purpose):
    email, _ = identity(body, purpose)
    row = db.execute('SELECT * FROM users WHERE email=? AND name=? AND phone=?',
                     (email, body.get('name', '').strip(), re.sub(r'[\s()-]', '', body.get('phone', '')))).fetchone()
    if row and (purpose != 'reset' or row['username'].lower() == body.get('username', '').strip().lower()):
        return row


def request(body):
    purpose = body.get('purpose', '')
    if purpose not in ('register', 'reset', 'find-id'):
        raise APIError('인증 목적을 확인하세요.')
    email, binding = identity(body, purpose)
    mailer.settings()
    now = time.time()
    challenge = secrets.token_urlsafe(32)
    code = f'{secrets.randbelow(1000000):06d}'
    digest = hashlib.sha256((challenge + code).encode()).hexdigest()
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('DELETE FROM email_challenges WHERE created_at < ?', (now - 86400,))
        recent = db.execute('SELECT created_at FROM email_challenges WHERE email=? ORDER BY created_at DESC LIMIT 1', (email,)).fetchone()
        count = db.execute('SELECT COUNT(*) FROM email_challenges WHERE email=? AND created_at>?', (email, now - 3600)).fetchone()[0]
        if (recent and now - recent[0] < 60) or count >= 5:
            raise APIError('인증 메일은 60초 간격, 시간당 5회까지 요청할 수 있습니다.', 429)
        user = matching_user(db, body, purpose) if purpose != 'register' else None
        eligible = bool(user) if purpose != 'register' else not db.execute('SELECT 1 FROM users WHERE email=?', (email,)).fetchone()
        db.execute('UPDATE email_challenges SET used=1 WHERE email=? AND purpose=?', (email, purpose))
        db.execute('INSERT INTO email_challenges VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                   (challenge, email, purpose, binding, digest, user['id'] if user else None, now, now + 600, 0, 0, 0))
    try:
        if eligible:
            text = f'가입한 아이디: {user["username"]}' if purpose == 'find-id' else f'인증번호: {code}\n10분 이내에 입력하세요. 다른 사람에게 인증번호를 알려주지 마세요.'
            label = {'register': '회원가입 인증', 'reset': '비밀번호 재설정 인증', 'find-id': '아이디 찾기'}[purpose]
            mailer.send_email(email, f'[Stock Pulse] {label}', text)
            with connect() as db:
                db.execute('UPDATE email_challenges SET delivered=1 WHERE id=?', (challenge,))
    except APIError:
        with connect() as db:
            db.execute('UPDATE email_challenges SET used=1 WHERE id=?', (challenge,))
        raise
    return {'message': NOTICE, 'challengeId': challenge, 'expiresIn': 600, 'retryAfter': 60}


def consume(db, body, purpose):
    """Call before account writes, in the same transaction as registration/reset."""
    _, binding = identity(body, purpose)
    db.execute('BEGIN IMMEDIATE')
    row = db.execute('SELECT * FROM email_challenges WHERE id=?', (body.get('challengeId', ''),)).fetchone()
    valid = row and row['purpose'] == purpose and row['binding'] == binding and row['delivered'] and not row['used'] and row['expires_at'] > time.time() and row['attempts'] < 5
    if valid:
        db.execute('UPDATE email_challenges SET attempts=attempts+1 WHERE id=?', (row['id'],))
        digest = hashlib.sha256((row['id'] + body.get('code', '')).encode()).hexdigest()
        valid = hmac.compare_digest(row['code_hash'], digest)
    if not valid:
        # Persist failed guesses even though the caller raises and rolls back.
        db.commit()
        raise APIError('인증번호가 올바르지 않거나 만료되었습니다. 정보를 확인하거나 다시 요청하세요.')
    db.execute('UPDATE email_challenges SET used=1 WHERE id=?', (row['id'],))
    return row['user_id']
