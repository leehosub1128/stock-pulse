import hashlib
import hmac
import re
import secrets
import sqlite3
import time
from .database import connect
from .errors import APIError
from . import email_verification

SESSION_SECONDS = 86400

def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
    return salt + ':' + digest

def public_user(row):
    return {key: row[key] for key in ('id', 'username', 'name', 'email', 'phone')}

def validate_registration(body):
    username = body.get('username', '').strip()
    password = body.get('password', '')
    email = body.get('email', '').strip().lower()
    phone = re.sub(r'[\s()-]', '', body.get('phone', ''))
    name = body.get('name', '').strip()
    if not 1 <= len(name) <= 50 or any(ord(char) < 32 for char in name):
        raise APIError('이름은 1~50자로 입력하세요.')
    if not re.fullmatch(r'[A-Za-z0-9_]{4,24}', username):
        raise APIError('아이디는 영문·숫자·밑줄 4~24자입니다.')
    if not 10 <= len(password) <= 128 or not re.search(r'[A-Za-z]', password) or not re.search(r'[0-9]', password):
        raise APIError('비밀번호는 영문과 숫자를 포함한 10~128자로 입력하세요.')
    if password != body.get('passwordConfirm'):
        raise APIError('비밀번호 확인이 일치하지 않습니다.')
    if len(email) > 254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        raise APIError('이메일 형식을 확인하세요.')
    if not re.fullmatch(r'\+?[0-9]{9,15}', phone):
        raise APIError('전화번호는 숫자 9~15자로 입력하세요.')
    return username, password, email, phone, name

def register(body):
    username, password, email, phone, name = validate_registration(body)
    hashed = password_hash(password)
    try:
        with connect() as db:
            email_verification.consume(db, body, 'register')
            cursor = db.execute('INSERT INTO users(username,password_hash,email,phone,name) VALUES(?,?,?,?,?)', (username, hashed, email, phone, name))
            return public_user(db.execute('SELECT * FROM users WHERE id=?', (cursor.lastrowid,)).fetchone())
    except sqlite3.IntegrityError:
        raise APIError('이미 사용 중인 아이디 또는 이메일입니다.', 409) from None

def reset_password(body):
    _, password, _, _, _ = validate_registration(body)
    hashed = password_hash(password)
    with connect() as db:
        user_id = email_verification.consume(db, body, 'reset')
        user = email_verification.matching_user(db, body, 'reset')
        if not user or user['id'] != user_id:
            raise APIError('인증 정보를 확인하세요.')
        db.execute('UPDATE users SET password_hash=? WHERE id=?', (hashed, user_id))
        db.execute('DELETE FROM sessions WHERE user_id=?', (user_id,))
        db.execute('UPDATE email_challenges SET used=1 WHERE user_id=?', (user_id,))
    return {'message': '비밀번호가 변경되었습니다. 새 비밀번호로 로그인하세요.'}


def throttle(address):
    now = time.time()
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('DELETE FROM auth_attempts WHERE attempted_at < ?', (now - 600,))
        if db.execute('SELECT COUNT(*) FROM auth_attempts WHERE address=?', (address,)).fetchone()[0] >= 15:
            raise APIError('요청이 너무 많습니다. 10분 후 다시 시도하세요.', 429)
        db.execute('INSERT INTO auth_attempts VALUES(?,?)', (address, now))

def login(body):
    username, password = body.get('username', '').strip(), body.get('password', '')
    if len(username) > 24 or not 1 <= len(password) <= 128:
        raise APIError('아이디 또는 비밀번호를 확인하세요.', 401)
    with connect() as db:
        user = db.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
    # Hash even for unknown accounts to avoid fast account-existence checks.
    stored = user['password_hash'] if user else '00' * 16 + ':' + '00' * 64
    if not hmac.compare_digest(password_hash(password, stored.split(':')[0]), stored):
        raise APIError('아이디 또는 비밀번호를 확인하세요.', 401)
    return public_user(user)

def new_session(user_id):
    token = secrets.token_urlsafe(32)
    with connect() as db:
        db.execute('DELETE FROM sessions WHERE expires_at < ?', (time.time(),))
        db.execute('INSERT INTO sessions VALUES(?,?,?)', (hashlib.sha256(token.encode()).hexdigest(), user_id, time.time() + SESSION_SECONDS))
    return token

def session_user(token):
    with connect() as db:
        row = db.execute('SELECT users.* FROM sessions JOIN users ON users.id=sessions.user_id WHERE token_hash=? AND expires_at>?', (hashlib.sha256(token.encode()).hexdigest(), time.time())).fetchone()
    return public_user(row) if row else None

def logout(token):
    with connect() as db:
        db.execute('DELETE FROM sessions WHERE token_hash=?', (hashlib.sha256(token.encode()).hexdigest(),))
