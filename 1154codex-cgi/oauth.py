#!/usr/bin/env python3
import base64
import hashlib
import json
import time
import secrets
from common import body, json_out
from pathlib import Path

DB = Path('/opt/tailsgaming/tinydb/1154codex_device_codes.json')

def jwt(username):
    header = {'alg': 'none', 'typ': 'JWT'}
    claims = {'sub': username, 'email': f'{username}@tails1154.com', 'exp': int(time.time()) + 86400, 'https://api.openai.com/auth': {'user_id': username, 'chatgpt_user_id': username, 'chatgpt_account_id': username, 'chatgpt_plan_type': 'free'}}
    enc = lambda value: base64.urlsafe_b64encode(json.dumps(value, separators=(',', ':')).encode()).decode().rstrip('=')
    return enc(header) + '.' + enc(claims) + '.1154codex'

req = body()

def issue(username, refresh=None):
    access = jwt(username)
    refresh = refresh or f'1154refresh:{username}:{secrets.token_urlsafe(24)}'
    return {'id_token': access, 'access_token': access, 'refresh_token': refresh}

if str(req.get('grant_type', '')) == 'refresh_token':
    refresh = str(req.get('refresh_token', ''))
    prefix, _, remainder = refresh.partition(':')
    username = remainder.split(':', 1)[0] if prefix == '1154refresh' else ''
    from common import tiny_values, AUTH_DB
    if username and username in tiny_values(AUTH_DB):
        json_out(issue(username))
    else:
        json_out({'error': 'invalid_grant', 'error_description': 'sign in again'}, 400)
    raise SystemExit

code = str(req.get('code', ''))
try:
    records = json.loads(DB.read_text(encoding='utf-8'))
except (OSError, ValueError):
    records = {}
record = next((r for r in records.values() if r.get('authorization_code') == code and not r.get('consumed')), None)
if not record or record.get('expires_at', 0) < int(time.time()):
    json_out({'error': 'invalid_grant'}, 400)
else:
    record['consumed'] = True
    DB.write_text(json.dumps(records), encoding='utf-8')
    access = jwt(record['username'])
    json_out(issue(record['username']))
