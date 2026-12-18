#!/usr/bin/env python3
import cgi
import fcntl
import hashlib
import hmac
import http.cookies
import json
import os
import re
import base64
from urllib.parse import parse_qs
from datetime import datetime, timezone
from pathlib import Path

AUTH_DB = Path('/opt/tailsgaming/tinydb/auth.json')
SALT_DB = Path('/opt/tailsgaming/tinydb/salt.json')
USAGE_DB = Path('/opt/tailsgaming/tinydb/1154codex_usage.json')
USAGE_LOCK = Path(str(USAGE_DB) + '.lock')
DAILY_LIMIT = int(os.environ.get('TAILS1154_CODEX_DAILY_LIMIT', '1000'))
USAGE_CONFIG_DB = Path('/opt/tailsgaming/tinydb/1154codex_usage_config.json')
RESET_CREDITS_DB = Path('/opt/tailsgaming/tinydb/1154codex_reset_credits.json')
USERNAME_RE = re.compile(r'^[A-Za-z0-9]{3,20}$')
MODEL_CATALOG = Path(__file__).with_name('models.json')
FREE_MODELS = {'StupidGPT': 'I cannot fufill this request'}
MODEL_ALIASES = {'gpt-5.6-luna': 'TailsGPT'}


def canonical_model(model):
    return MODEL_ALIASES.get(str(model), str(model))


def tiny_values(path):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return {str(d['key']): d.get('value') for d in data.get('_default', {}).values() if 'key' in d}
    except (OSError, ValueError, TypeError, KeyError):
        return {}


def token():
    auth = os.environ.get('HTTP_AUTHORIZATION', '')
    if auth.lower().startswith('bearer '):
        return auth[7:].strip()
    cookies = http.cookies.SimpleCookie(os.environ.get('HTTP_COOKIE', ''))
    return cookies['auth'].value if cookies.get('auth') else ''


def current_user():
    value = token()
    if not value:
        return None
    for username, stored in tiny_values(AUTH_DB).items():
        if isinstance(stored, str) and hmac.compare_digest(stored, value):
            return username
    # Device-code access tokens are compact JWT-shaped opaque tokens issued by
    # oauth.py.  The signature is intentionally not trusted here; the token is
    # also checked for expiry and its username must still exist in auth.json.
    try:
        payload = value.split('.')[1]
        payload += '=' * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload).decode('utf-8'))
        username = str(claims.get('sub', ''))
        if claims.get('exp', 0) >= int(datetime.now(timezone.utc).timestamp()):
            stored = tiny_values(AUTH_DB).get(username)
            if username and isinstance(stored, str):
                return username
    except (ValueError, TypeError, KeyError, IndexError, json.JSONDecodeError):
        pass
    return None


def hash_password(password, salt):
    return hashlib.sha256((password + salt).encode()).hexdigest()


def body():
    length = int(os.environ.get('CONTENT_LENGTH', '0') or 0)
    raw = os.read(0, min(length, 2_000_000)) if length else b''
    if 'application/json' in os.environ.get('CONTENT_TYPE', ''):
        try:
            return json.loads(raw.decode())
        except (UnicodeDecodeError, ValueError):
            return {}
    try:
        return {key: values[-1] for key, values in parse_qs(raw.decode('utf-8'), keep_blank_values=True).items()}
    except UnicodeDecodeError:
        return {}


def json_out(data, status=200, headers=None):
    reason = {200: 'OK', 400: 'Bad Request', 401: 'Unauthorized', 405: 'Method Not Allowed', 429: 'Too Many Requests', 502: 'Bad Gateway'}.get(status, 'OK')
    print(f'Status: {status} {reason}')
    print('Content-Type: application/json; charset=utf-8')
    print('Cache-Control: no-store')
    for key, value in (headers or {}).items():
        print(f'{key}: {value}')
    print()
    print(json.dumps(data, ensure_ascii=False))


def catalog_models():
    try:
        data = json.loads(MODEL_CATALOG.read_text(encoding='utf-8'))
        return {
            str(model.get('slug')): model
            for model in data.get('models', [])
            if isinstance(model, dict) and model.get('slug')
        }
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def page(title, content, status=None, headers=None):
    if status:
        print(f'Status: {status}')
    print('Content-Type: text/html; charset=utf-8')
    print('Cache-Control: no-store')
    for key, value in (headers or {}).items():
        print(f'{key}: {value}')
    print()
    print(f'''<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>body{{font:16px system-ui;background:#08110e;color:#ecfff6;display:grid;place-items:center;min-height:100vh}}main{{width:min(520px,92vw);padding:30px;border:1px solid #294438;border-radius:18px;background:#111d18}}a,button{{background:#67e8aa;color:#07110d;border:0;border-radius:8px;padding:10px 14px;text-decoration:none;font-weight:700}}a.secondary{{background:transparent;color:#67e8aa;padding-left:0}}input,textarea{{box-sizing:border-box;width:100%;padding:11px;margin:6px 0 14px;background:#09130f;color:white;border:1px solid #345346;border-radius:8px}}</style><main>{content}</main>''')


def usage_config():
    try:
        raw = json.loads(USAGE_CONFIG_DB.read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        raw = {}
    mode = raw.get('mode') if isinstance(raw, dict) else None
    limit = raw.get('limit') if isinstance(raw, dict) else None
    if mode not in ('requests', 'tokens'):
        mode = 'requests'
    try:
        limit = max(1, int(limit))
    except (TypeError, ValueError):
        limit = max(1, DAILY_LIMIT)
    return {'mode': mode, 'limit': limit}


def set_usage_config(mode, limit):
    if mode not in ('requests', 'tokens'):
        raise ValueError('mode must be requests or tokens')
    limit = max(1, int(limit))
    USAGE_CONFIG_DB.parent.mkdir(parents=True, exist_ok=True)
    with USAGE_LOCK.open('a+') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        tmp = Path(str(USAGE_CONFIG_DB) + '.tmp')
        tmp.write_text(json.dumps({'mode': mode, 'limit': limit}), encoding='utf-8')
        os.replace(tmp, USAGE_CONFIG_DB)
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
    return {'mode': mode, 'limit': limit}


def reset_all_usage():
    USAGE_DB.parent.mkdir(parents=True, exist_ok=True)
    with USAGE_LOCK.open('a+') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        tmp = Path(str(USAGE_DB) + '.tmp')
        tmp.write_text('{}', encoding='utf-8')
        os.replace(tmp, USAGE_DB)
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def reset_user_usage(user):
    """Clear the current usage window for one authenticated account."""
    user = str(user or '').strip()
    if not user:
        return
    prefix = user + '|'
    USAGE_DB.parent.mkdir(parents=True, exist_ok=True)
    with USAGE_LOCK.open('a+') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            try:
                data = json.loads(USAGE_DB.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                data = {}
            kept = {key: value for key, value in data.items() if not str(key).startswith(prefix)}
            tmp = Path(str(USAGE_DB) + '.tmp')
            tmp.write_text(json.dumps(kept), encoding='utf-8')
            os.replace(tmp, USAGE_DB)
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def _reset_credit_data():
    try:
        raw = json.loads(RESET_CREDITS_DB.read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        raw = {}
    return raw if isinstance(raw, dict) else {}


def grant_reset_credit(user=None):
    """Grant one redeemable reset credit to a user, or to every user with '*'."""
    key = '*' if user in (None, '', '*') else str(user).strip()
    with USAGE_LOCK.open('a+') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            data = _reset_credit_data()
            data[key] = max(0, int(data.get(key, 0))) + 1
            RESET_CREDITS_DB.parent.mkdir(parents=True, exist_ok=True)
            tmp = Path(str(RESET_CREDITS_DB) + '.tmp')
            tmp.write_text(json.dumps(data), encoding='utf-8')
            os.replace(tmp, RESET_CREDITS_DB)
            return data[key]
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def available_reset_credits(user):
    data = _reset_credit_data()
    try:
        return max(0, int(data.get('*', 0))) + max(0, int(data.get(str(user), 0)))
    except (TypeError, ValueError):
        return 0


def consume_reset_credit(user):
    """Redeem a user-specific credit first, then a global credit."""
    user = str(user or '').strip()
    with USAGE_LOCK.open('a+') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            data = _reset_credit_data()
            key = user if int(data.get(user, 0) or 0) > 0 else '*'
            if int(data.get(key, 0) or 0) <= 0:
                return False
            data[key] = int(data[key]) - 1
            tmp = Path(str(RESET_CREDITS_DB) + '.tmp')
            tmp.write_text(json.dumps(data), encoding='utf-8')
            os.replace(tmp, RESET_CREDITS_DB)
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
    reset_user_usage(user)
    return True


def usage(user, consume=0):
    today = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    key = f'{user}|{today}'
    config = usage_config()
    limit = config['limit']
    USAGE_DB.parent.mkdir(parents=True, exist_ok=True)
    with USAGE_LOCK.open('a+') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            try:
                data = json.loads(USAGE_DB.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                data = {}
            used = int(data.get(key, 0))
            try:
                charge = max(0, int(consume))
            except (TypeError, ValueError):
                charge = 1 if consume else 0
            if config['mode'] == 'requests':
                charge = 1 if charge else 0
            if charge and used < limit:
                used = min(limit, used + charge)
                tmp = Path(str(USAGE_DB) + '.tmp')
                tmp.write_text(json.dumps({**data, key: used}), encoding='utf-8')
                os.replace(tmp, USAGE_DB)
            percent = min(100, int(used * 100 / limit)) if limit else 100
            return {'used': used, 'limit': limit, 'mode': config['mode'],
                    'used_percent': percent, 'remaining_percent': 100 - percent,
                    'remaining': max(0, limit - used), 'allowed': used < limit}
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
