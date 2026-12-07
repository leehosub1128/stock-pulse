"""Load only supported backend settings, never execute .env content."""
import os
from pathlib import Path


def load_env():
    path = Path(__file__).parents[2] / '.env'
    if not path.exists():
        return
    allowed = {'KIS_APP_KEY', 'KIS_APP_SECRET', 'DART_API_KEY', 'ALLOWED_ORIGINS', 'COOKIE_SECURE', 'PORT',
               'SMTP_HOST', 'SMTP_PORT', 'SMTP_SECURITY', 'SMTP_USER', 'SMTP_PASSWORD', 'SMTP_FROM'}
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        key, sep, value = line.strip().partition('=')
        if sep and key.strip() in allowed:
            os.environ.setdefault(key.strip(), value.strip().strip('\"\''))
