"""Authenticated SMTP only; never print credentials, messages or verification codes."""
import os
import smtplib
import ssl
from email.message import EmailMessage
from .errors import APIError


def settings():
    values = [os.getenv(key, '').strip() for key in ('SMTP_HOST', 'SMTP_USER', 'SMTP_PASSWORD', 'SMTP_FROM')]
    security = os.getenv('SMTP_SECURITY', 'starttls').lower()
    try:
        port = int(os.getenv('SMTP_PORT', '587'))
    except ValueError:
        port = 0
    if not all(values) or security not in ('ssl', 'starttls') or not 1 <= port <= 65535:
        raise APIError('이메일 발송 설정이 준비되지 않았습니다. 관리자에게 문의하세요.', 503)
    return (*values, port, security)


def send_email(recipient, subject, text):
    host, user, password, sender, port, security = settings()
    message = EmailMessage()
    message['From'], message['To'], message['Subject'] = sender, recipient, subject
    message.set_content(text)
    try:
        client = smtplib.SMTP_SSL if security == 'ssl' else smtplib.SMTP
        kwargs = {'context': ssl.create_default_context()} if security == 'ssl' else {}
        with client(host, port, timeout=10, **kwargs) as smtp:
            if security == 'starttls':
                smtp.starttls(context=ssl.create_default_context())
            smtp.login(user, password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        raise APIError('이메일을 발송하지 못했습니다. 잠시 후 다시 시도하세요.', 503) from None
