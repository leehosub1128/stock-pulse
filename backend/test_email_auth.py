"""Real verification logic with isolated DB and intercepted outgoing email."""
import os
import re
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from app import auth, database, email_verification as verification, mailer
from app.errors import APIError


class EmailAuthTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, {'STOCK_DB': temp.name + '/test.sqlite3'})
        env.start(); self.addCleanup(env.stop)
        database.initialize()
        settings = patch('app.mailer.settings')
        settings.start(); self.addCleanup(settings.stop)
        self.settings_patch = settings
        sender = patch('app.mailer.send_email')
        self.sender_patch = sender
        self.sender = sender.start(); self.addCleanup(sender.stop)
        self.body = dict(name='홍길동', username='testuser', phone='010-1234-5678', email='person@example.com', password='Testing12345!', passwordConfirm='Testing12345!')

    def code(self, purpose='register', body=None):
        fields = body or self.body
        result = verification.request({**fields, 'purpose': purpose})
        code = re.search(r'인증번호: (\d{6})', self.sender.call_args.args[2])[1]
        self.assertNotIn(code, str(result))
        return {**fields, 'challengeId': result['challengeId'], 'code': code}

    def cooldown(self):
        with database.connect() as db:
            db.execute('UPDATE email_challenges SET created_at=created_at-61')

    def test_registration_requires_code_and_is_single_use(self):
        with self.assertRaises(APIError): auth.register(self.body)
        verified = self.code()
        user = auth.register(verified)
        self.assertEqual(user['email'], self.body['email'])
        with self.assertRaises(APIError): auth.register(verified)
        with database.connect() as db:
            row = db.execute('SELECT * FROM email_challenges').fetchone()
            self.assertNotEqual(row['code_hash'], verified['code'])

    def test_wrong_guesses_expiration_binding_and_purpose(self):
        verified = self.code()
        wrong = '000000' if verified['code'] != '000000' else '111111'
        for _ in range(5):
            with self.assertRaises(APIError): auth.register({**verified, 'code': wrong})
        with self.assertRaises(APIError): auth.register(verified)
        self.cooldown()
        verified = self.code()
        with self.assertRaises(APIError): auth.register({**verified, 'email': 'other@example.com'})
        with self.assertRaises(APIError): auth.reset_password(verified)
        with database.connect() as db: db.execute('UPDATE email_challenges SET expires_at=0')
        with self.assertRaises(APIError): auth.register(verified)

    def test_resend_invalidates_previous_and_limits_requests(self):
        previous = self.code()
        with self.assertRaises(APIError) as error: self.code()
        self.assertEqual(error.exception.status, 429)
        self.cooldown()
        current = self.code()
        with self.assertRaises(APIError): auth.register(previous)
        auth.register(current)

    def test_reset_checks_identity_revokes_sessions_and_prevents_replay(self):
        user = auth.register(self.code())
        tokens = [auth.new_session(user['id']), auth.new_session(user['id'])]
        self.cooldown()
        reset = self.code('reset')
        for field in ('name', 'phone', 'username', 'email'):
            invalid = {'name': '다른이름', 'phone': '01099999999', 'username': 'otheruser', 'email': 'other@example.com'}
            with self.assertRaises(APIError): auth.reset_password({**reset, field: invalid[field]})
        reset.update(password='ChangedPassword123!', passwordConfirm='ChangedPassword123!')
        auth.reset_password(reset)
        for token in tokens: self.assertIsNone(auth.session_user(token))
        with self.assertRaises(APIError): auth.login(self.body)
        self.assertEqual(auth.login(reset)['id'], user['id'])
        with self.assertRaises(APIError): auth.reset_password(reset)

    def test_find_id_only_sends_for_matching_information(self):
        auth.register(self.code())
        self.cooldown(); self.sender.reset_mock()
        result = verification.request({**self.body, 'purpose': 'find-id', 'name': '다른사람'})
        self.sender.assert_not_called()
        self.cooldown()
        found = verification.request({**self.body, 'purpose': 'find-id'})
        self.assertEqual(result['message'], found['message'])
        self.assertNotIn('username', found)
        self.assertIn('testuser', self.sender.call_args.args[2])

    def test_failed_delivery_cannot_authorize_registration(self):
        self.sender.side_effect = APIError('mail unavailable', 503)
        with patch('app.email_verification.secrets.randbelow', return_value=123456):
            with self.assertRaises(APIError): self.code()
        with database.connect() as db:
            row = db.execute('SELECT * FROM email_challenges').fetchone()
        with self.assertRaises(APIError): auth.register({**self.body, 'challengeId': row['id'], 'code': '123456'})

    def test_missing_mail_settings_fails_clearly(self):
        self.settings_patch.stop()
        with patch.dict(os.environ, {'SMTP_HOST': '', 'SMTP_USER': '', 'SMTP_PASSWORD': '', 'SMTP_FROM': ''}):
            with self.assertRaises(APIError) as error: verification.request({**self.body, 'purpose': 'register'})
        self.assertEqual(error.exception.status, 503)

    def test_simultaneous_registration_consumes_code_once(self):
        verified = self.code()
        def attempt(_):
            try: auth.register(verified); return True
            except APIError: return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(attempt, range(2))), 1)

    def test_smtp_requires_tls_and_authentication(self):
        # Exercise the real mail transport while intercepting the network client.
        self.sender_patch.stop()
        with patch('app.mailer.settings', return_value=('smtp.example.com', 'sender', 'secret', 'sender@example.com', 587, 'starttls')), patch('app.mailer.smtplib.SMTP') as client:
            mailer.send_email('person@example.com', 'test', 'message')
            smtp = client.return_value.__enter__.return_value
            smtp.starttls.assert_called_once()
            smtp.login.assert_called_once_with('sender', 'secret')
            smtp.send_message.assert_called_once()


if __name__ == '__main__':
    unittest.main()
